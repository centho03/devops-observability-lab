# Lessons learned

Problems met while building the lab, what caused them, and how they were fixed.

## Automation

### Ansible stopped with a "recursion loop" error

- **Problem:** a playbook run failed before doing anything.
- **Cause:** a playbook imported itself, so Ansible kept loading it in a loop.
- **Fix:** moved the import into the main playbook, `site.yml`, which now imports every part of the lab once, in order.
- **Lesson:** keep one entry point that imports the parts. Parts should not import each other.

### Ansible failed over SSH on the CI machine

- **Problem:** the pipeline's `Agents` stage failed when Jenkins ran Ansible on `cicd`.
- **Cause:** the environment Jenkins ran in had a locale Ansible does not support.
- **Fix:** set `LC_ALL=C.UTF-8` for that stage in the `Jenkinsfile`.
- **Lesson:** a command that works in my own shell can fail under a service account with a different environment.

### A fresh rebuild failed on the log retention step

- **Problem:** after destroying and rebuilding the whole lab, the run stopped at the step that applies the 14-day policy to existing log indices.
- **Cause:** on a brand-new lab no log index exists yet, so Elasticsearch answered 404 (not found).
- **Fix:** treat 404 as success for that step. An index template already applies the policy to every new index.
- **Lesson:** test the automation from nothing, not only on a lab that already exists.

### `vagrant ssh` stopped working

- **Problem:** after the SSH hardening ran, `vagrant ssh` was refused.
- **Cause:** SSH now allows only the `devops` user, and Vagrant logs in as `vagrant`.
- **Fix:** log in as `devops` with the lab key. For tests that cut a VM's network, a recovery timer is set first, so the VM brings its own network back.
- **Lesson:** a security change can lock out the tools that built the machine. Plan how to get back in before cutting access.

## Monitoring

### Grafana dashboards did not load

- **Problem:** Grafana started, but the provisioned dashboards were missing.
- **Cause:** the folder with the dashboard files was not mounted into the Grafana container.
- **Fix:** added the volume in Docker Compose.
- **Lesson:** a provisioning file can point at a path that exists on the host but not inside the container.

### The memory alert test never reached 90%

- **Problem:** the suggested test (`stress-ng --vm-bytes 80%`) only brought memory use to about 68%.
- **Cause:** a percentage size did not keep enough memory in use to cross 90%.
- **Fix:** measure the available memory first, allocate a fixed size just below it, and add `--vm-keep` so the memory stays in use.
- **Lesson:** check what a test actually produces on the dashboard, not what it is supposed to produce.

### False `ERROR` alerts in Discord

- **Problem:** Discord received `ERROR` alerts when nothing was wrong.
- **Cause:** Ansible's own command lines and harmless network messages contained the word `ERROR`.
- **Fix:** excluded those two patterns in Logstash.
- **Lesson:** a new alert needs a few days of tuning against real traffic before it can be trusted. See [alerting.md](alerting.md).

## Security

### Critical findings in the frontend build image

- **Problem:** Trivy failed the pipeline on critical vulnerabilities.
- **Cause:** the Node 20 build image had critical findings in OpenSSL, tar and npm's dependencies, and Node 20 had reached end of life.
- **Fix:** moved to a current Node 24 image, which scans with no critical findings. `.trivyignore` is empty: no critical finding is accepted.
- **Lesson:** pinning versions makes builds repeatable, but pinned versions must still be updated.

## What I would do next

- Run a second monitoring VM, or send metrics to remote storage, so monitoring has no single point of failure.
- Turn on Elasticsearch security and encrypt log traffic between the VMs.
- Add time-based escalation with an on-call tool.
- Give the load balancer more memory. It ran out once during a configuration run.
