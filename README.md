# DevOps Observability Lab

Monitoring and logging for a six-VM lab, set up by one command.

## Overview

The lab builds on an earlier five-VM automation project (a load balancer, two web servers, an application server and a CI machine) and adds a sixth VM, `monitor`.

| VM | Address | Role | Memory (MB) |
|---|---|---|---|
| loadbalancer | 192.168.56.10 | nginx, the only entry point to the site | 512 |
| web1 | 192.168.56.11 | frontend container | 768 |
| web2 | 192.168.56.12 | frontend container | 768 |
| appserver | 192.168.56.13 | FastAPI backend container | 1024 |
| cicd | 192.168.56.15 | Jenkins, image registry, lab Git remote | 3072 |
| monitor | 192.168.56.16 | Prometheus, Grafana, Elasticsearch, Logstash, Kibana | 5120 |

```
Metrics (pulled every 15 s)
  node_exporter, cAdvisor, app /prometheus, es-exporter --> Prometheus --> Grafana --> alerts --> Discord

Logs (pushed)
  Filebeat on all 6 VMs --> Logstash --> Elasticsearch (2 nodes) --> Kibana
                               |
                               +--> pattern alerts --> Discord
```

### Design choices

| Choice | Reason |
|---|---|
| Monitoring stack in Docker Compose | Pinned versions, one command to start, a memory limit per service |
| `node_exporter` and Filebeat as system services | They work on every VM, including `loadbalancer`, which has no Docker |
| cAdvisor on Docker hosts only | It measures containers |
| Two Elasticsearch nodes (`es01` manages and stores, `es02` stores) | Losing `es02` turns the cluster yellow without an outage |
| App writes JSON to stdout, Filebeat ships it | The app needs no Logstash connection |
| Grafana and Kibana configuration stored as files | A rebuild restores dashboards and alerts without clicking |

## Documentation

| Document | Contents |
|---|---|
| [Architecture](docs/architecture.md) | The six VMs, how metrics, logs and deployments flow, and the design decisions behind them |
| [Alerting](docs/alerting.md) | Every alert and its threshold, the advanced PromQL rules, routing, and how alert noise is kept down |
| [Lessons learned](docs/lessons-learned.md) | Problems met while building the lab, their causes and fixes |
| [Security scan notes](security-notes.md) | What the pipeline scans and which findings fail the build |

## Requirements

- Linux host with VirtualBox, Vagrant, Python 3, git, OpenSSH and OpenSSL
- At least 14 GB of RAM (the VMs are assigned about 11 GB)
- At least 20 GB of free disk; more is safer
- Internet access
- No existing VirtualBox VMs using the lab names

## Setup

```bash
git clone https://github.com/centho03/devops-observability-lab.git
cd devops-observability-lab
./alchemy doctor   # checks tools, memory, disk and VM names
./alchemy up       # creates and configures everything
```

The first run downloads the VM image, packages and container images. `./alchemy up` also starts powered-off VMs.

### Discord notifications (optional)

Without a webhook the stack still runs, but notifications go nowhere. To enable them, add this line to `secrets.yml` (created by the first `up`, ignored by Git), then run `./alchemy up` again:

```yaml
discord_webhook_url: "<your webhook URL>"
# optional: a second channel for critical alerts
discord_critical_webhook_url: "<second webhook URL>"
```

If the second line is missing, critical alerts use the first webhook. Treat each URL as a password: anyone who has it can post to the channel.

### Other commands

| Command | What it does |
|---|---|
| `vagrant halt` | Powers the VMs off and keeps their data |
| `./alchemy destroy` | Deletes all VMs, including stored logs and metrics |
| `./alchemy jenkins` | Opens a tunnel to Jenkins at `http://127.0.0.1:18080` |
| `./alchemy rollback` | Redeploys the previous app release |

## Usage

| Service | Address | Login |
|---|---|---|
| Website | `http://192.168.56.10/` | none |
| Grafana | `http://192.168.56.16:3000` | `admin`, password `grafana_admin_password` in `secrets.yml` |
| Prometheus | `http://192.168.56.16:9090` | none |
| Kibana | `http://192.168.56.16:5601` | none |
| Jenkins | through `./alchemy jenkins` | `jenkins_admin_password` in `secrets.yml` |

Log in to a VM with `ssh -i keys/devops_lab devops@<address>`. The sudo password is `devops_password` in `secrets.yml`.

### Dashboards

- **Grafana (folder `Lab`):** VM Performance, Docker Containers, Application Performance
- **Kibana:** System Logs, Application Logs, Docker Logs (data view `lab-logs-*`)

### Application metrics and logs

The backend exposes Prometheus metrics at `/prometheus` (`/metrics` still returns JSON for the frontend):

- `http_requests_total` (method, path, status)
- `http_request_duration_seconds` (histogram)
- `alchemy_metrics_served_total` (custom: JSON metrics pages served, per web server)

Each request is also logged as one JSON line on stdout.

### Retention

- Metrics: 15 days (Prometheus)
- Logs: 14 days (Elasticsearch lifecycle policy `lab-logs-14d`, one index per day)

## Alerts

Grafana rules are in `monitoring/grafana/provisioning/alerting/`, evaluated every 30 seconds.

| Alert | Condition | For | Severity |
|---|---|---|---|
| CPU above 80% | CPU use per VM | 5m | warning |
| Disk space below 20% | free space on `/` | 1m | critical |
| Memory above 90% | memory not available | 5m | warning |
| Container restarts | more than 3 restarts in 15 minutes | 0s | warning |
| Container memory | above 80% of its limit | 1m | warning |
| VM unreachable | Prometheus cannot scrape `node_exporter` | 1m | critical |
| Elasticsearch health | cluster yellow or red | 1m | critical |
| Disk predicted full (trend) | `predict_linear` over 10 minutes reaches zero within 4 hours | 2m | warning |
| CPU high and memory low (combined) | CPU above 80% and under 15% memory available on the same VM | 2m | warning |

### Notification routing

| Severity | Channel | Group wait | Repeat while firing |
|---|---|---|---|
| warning (default) | `discord_webhook_url` | 30s | 4h |
| critical | `discord_critical_webhook_url` | 10s | 1h |

Escalation is by severity only. Escalating an unacknowledged alert after a delay is not implemented.

Logstash also notifies on `Failed password`, `ERROR` and out-of-memory log lines, at most once per VM and pattern every 5 minutes. Known harmless noise is excluded in `monitoring/logstash/pipeline/logstash.conf`.

### Testing the advanced alerts

- **Trend** (on a VM other than `monitor`), about 8 minutes. The disk stays mostly free, and the alert may take about 10 minutes to resolve:

```bash
mkdir -p /var/tmp/trend-test
for i in $(seq 48); do fallocate -l 100M /var/tmp/trend-test/part$i; sleep 10; done
rm -rf /var/tmp/trend-test   # also run this if you stop the loop early
```

- **Combined** (on `web2`): `stress-ng --cpu 1 --vm 1 --vm-bytes <available minus 70>M --vm-keep --timeout 270s`. It ends before the 5-minute single CPU and memory alerts can fire.

### Testing the alerts

Run one test at a time and clean up afterwards. Commands run on a VM unless noted.

| Test | Command | Cleanup |
|---|---|---|
| CPU | `stress-ng --cpu 8 --timeout 420s` | stops by itself |
| Disk (not on `monitor`) | copy `tests/fill-disk.sh` to the VM, then `sudo bash fill-disk.sh` | `sudo rm /large_file.img` |
| Memory | `free -m`, then `stress-ng --vm 1 --vm-bytes <available minus 40>M --vm-keep --timeout 540s` | stops by itself |
| Container restarts (Docker host) | `sudo docker run -d --restart=always --name test_container ubuntu /bin/bash -c "sleep 10; exit 1"` | `sudo docker rm -f test_container` |
| Container memory (use `cicd`) | copy `tests/stress/Dockerfile` into a folder, `sudo docker build -t stress <folder>`, then `sudo docker run -d -m 512m --name memory_test stress --vm 1 --vm-bytes 450M --vm-keep --timeout 360s` | `sudo docker rm -f memory_test` |
| VM unreachable | see below | automatic |
| Elasticsearch yellow (on `monitor`) | `sudo docker stop monitoring-es02-1` | `sudo docker start monitoring-es02-1` |
| Log pattern | `logger "Failed password for invalid user test"` | none |

**VM unreachable.** `vagrant ssh` does not work after hardening (only `devops` may log in), so schedule the recovery before cutting the network. `enp0s8` is the lab network card.

```bash
sudo systemd-run --on-active=250 sh -c "ip link set enp0s8 up; netplan apply"
sudo ip link set enp0s8 down   # the SSH session freezes, which is expected
```

## CI/CD

A push to the `lab` remote (`git push lab HEAD:main`) starts the Jenkins pipeline:

`Checkout -> Quality -> Security -> Build -> Agents -> Deploy -> Smoke -> Load`

The `Agents` stage runs `ansible/agents.yml` from the pushed commit on all six VMs. Hosts are listed in `ansible/agents-inventory.ini`; settings that differ between machines come from inventory groups (`docker_hosts`, `loadbalancers`) and `ansible/group_vars/`.

To add a machine, add it to the VM definitions (`Vagrantfile`, `scripts/write-inventory.py`) and to `ansible/agents-inventory.ini`, in the right groups. The `alchemy` script, `ansible/site.yml` (`/etc/hosts` entries) and the firewall rules in `ansible/app.yml` also list machines or ports explicitly.

## Project layout

| Path | Contents |
|---|---|
| `alchemy` | The wrapper command |
| `Vagrantfile` | VM definitions |
| `ansible/` | Playbooks, the `agents` role, group variables |
| `monitoring/` | Compose file, Prometheus, Grafana, Logstash and Kibana configuration |
| `backend/`, `frontend/` | The application |
| `tests/` | Smoke, load and alert test helpers |
| `docs/` | Architecture, alerting and lessons learned |

## Security notes

- Secrets are in `secrets.yml` and `keys/`, both ignored by Git.
- Agent ports 9100 and 8081 accept connections only from `monitor`.
- Elasticsearch has security turned off and is published only on `127.0.0.1` of `monitor`.
- Grafana, Prometheus, Kibana and the Logstash input are bound to the host-only network. Prometheus and Kibana have no login.
- Logs, including `auth.log`, travel unencrypted on the lab network.
- Anyone who can push to the `lab` remote can run commands with sudo on all VMs through the pipeline.

These are acceptable for a local lab, not for production, which would need TLS, authentication, code review and narrower accounts.

## Additional features

- Discord notifications for Grafana alerts and Logstash log patterns, with grouping, repeat intervals, a separate route for critical alerts and log alert throttling
- Pipeline checks: Ruff, ESLint, pytest, Bandit, npm audit, Trivy, smoke test and k6 load test
- Automatic rollback when a build fails after deployment, and mail on success or failure
- Private image registry with images tagged by commit
- Firewall rules that also cover published Docker ports on the app machines
- Automatic security updates and a 1 GB swap file on `monitor` as a safety net
