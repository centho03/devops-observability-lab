# Architecture

How the lab is built, how data moves through it, and why it was designed this way.

## The lab

Six VirtualBox VMs on a private host-only network, created and configured by one command (`./alchemy up`).

```
                         laptop (browser)
                               |
                               v
                     loadbalancer 192.168.56.10   nginx, round robin
                        /                  \
                       v                    v
              web1 192.168.56.11     web2 192.168.56.12      frontend containers (React, nginx)
                        \                  /
                         v                v
                     appserver 192.168.56.13                  backend container (FastAPI)

        cicd 192.168.56.15      Jenkins, private image registry, lab Git remote
        monitor 192.168.56.16   Prometheus, Grafana, Elasticsearch x2, Logstash, Kibana
```

| VM | Role | Runs |
|---|---|---|
| loadbalancer | Only public entry point | nginx on the host (no Docker) |
| web1, web2 | Serve the frontend | `web` container |
| appserver | Serves the API | `api` container on port 8080 |
| cicd | Builds and deploys | Jenkins, Docker registry on port 5000 |
| monitor | Observability | Docker Compose stack |

Every VM also runs the monitoring agents: Node Exporter and Filebeat on all six, and cAdvisor on the five that run Docker.

## Data flows

### Metrics (pull)

```
node_exporter (all VMs, :9100) ---\
cAdvisor (Docker hosts, :8081) ----+--> Prometheus --> Grafana --> dashboards
app /prometheus (appserver) ------/     (every 15s)      |
es-exporter (cluster health) ----/                       +--> alert rules --> Discord
```

Prometheus scrapes every target every 15 seconds and keeps the data for 15 days. Grafana reads from Prometheus and shows three dashboards: VM Performance, Docker Containers and Application Performance.

### Logs (push)

```
Filebeat (all VMs) --> Logstash :5044 --> Elasticsearch (es01, es02) --> Kibana
                           |
                           +--> pattern alerts --> Discord
```

Filebeat ships system logs (syslog, auth, kernel), container logs on Docker hosts, and nginx logs on the load balancer. Logstash parses them and Elasticsearch stores one index per day for 14 days. Kibana shows three dashboards: System Logs, Application Logs and Docker Logs.

### Deployments

```
git push lab --> post-receive hook --> Jenkins on cicd
   Checkout -> Quality -> Security -> Build -> Agents -> Deploy -> Smoke -> Load
```

Images are tagged with the commit SHA and pushed to the private registry on `cicd`. The `Agents` stage updates the monitoring agents on all six VMs before the new app version is deployed. If a deploy fails after going live, the pipeline rolls back to the previous image.

## How the automation is put together

`./alchemy up` runs these steps in order:

1. Installs a pinned Ansible version into a local virtual environment.
2. Checks the laptop: tools, memory, disk, and that no other VMs use the lab names.
3. Creates the SSH key and random passwords on the first run. Both stay out of git.
4. Creates or starts the six VMs with Vagrant.
5. Runs `ansible/site.yml`, which imports each part of the lab in order: base setup and users, the application, the scanners, Jenkins, the monitoring agents, the monitoring stack, and finally the SSH lockdown.

Running the command again is safe. Ansible compares each machine with the files and only changes what differs.

## Design decisions

| Decision | Reason | Trade-off |
|---|---|---|
| Prometheus **pulls** metrics | One central list of targets. A failed scrape shows at once that a target is down (`up == 0`). Any target can be checked by hand with `curl`. | Very short jobs can finish between scrapes. |
| Filebeat **pushes** logs | Logs are events, written as they happen. Filebeat remembers its position, so nothing is lost if Logstash restarts. | Logstash must be reachable from every VM. |
| Monitoring stack in Docker Compose | Pinned versions, one command to start, and a memory limit per service so one tool cannot starve the others. | All of it runs on one VM. |
| Node Exporter and Filebeat as system services | They work on every VM, including the load balancer, which has no Docker. | They are managed by Ansible, not by Compose. |
| cAdvisor only on Docker hosts | It measures containers, so there is nothing for it to do elsewhere. | |
| Two Elasticsearch nodes | Each index has a primary on one node and a replica on the other. Losing `es02` turns the cluster yellow, not down. | Twice the memory for logs. |
| The app logs JSON to stdout | Every value is its own field in Elasticsearch, so logs can be filtered by status or duration. The app needs no connection to Logstash. | Non-JSON lines (such as server start-up messages) are tagged as parse failures. |
| Metric labels use the route template, not the raw URL | Random URLs cannot create an unlimited number of time series. | The raw URL is only in the logs. |
| Grafana dashboards, data source and alerts, and Kibana dashboards, stored as files | A rebuild restores everything without clicking, and changes are reviewed in git. | Editing in the browser is turned off for provisioned items. |
| Retention: 15 days for metrics, 14 days for logs | Enough history to see trends, within the monitor VM's disk. | Longer history needs remote storage (Thanos or Mimir for metrics, snapshots for logs). |

## Security

- **SSH:** key login only, for the `devops` user only. Password login and root login are disabled.
- **Firewall:** each VM denies incoming traffic by default. Agent ports 9100 and 8081 accept connections only from `monitor`. Published container ports are also restricted in the `DOCKER-USER` chain, so Docker cannot bypass the firewall.
- **Secrets:** passwords, the SSH key and webhook URLs live in `secrets.yml` and `keys/`, which are ignored by git.
- **Pipeline scans:** Ruff, pytest, ESLint, Bandit, npm audit and Trivy run on every push. A critical finding fails the build.
- **Updates:** security updates are installed automatically.

## Known limitations

- The monitor VM is a single point of failure for monitoring.
- Elasticsearch security is turned off. It is published only on `127.0.0.1` of `monitor`.
- Logs travel unencrypted on the lab network.
- Escalation is by severity only. Paging another person when an alert is not acknowledged would need an on-call tool such as PagerDuty.
- The load balancer has 512 MB of RAM. It ran out of memory once during a configuration run.
