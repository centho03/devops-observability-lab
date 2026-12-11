# Alerting

What is alerted on, why each threshold was chosen, and how noise is kept down.

Alerts come from two places:

- **Grafana alert rules** on Prometheus metrics, evaluated every 30 seconds.
- **Logstash pattern alerts** on log lines, sent as soon as a line matches.

Both send to Discord. All rules are files in git: `monitoring/grafana/provisioning/alerting/` and `monitoring/logstash/pipeline/logstash.conf`.

## Metric alerts

| Alert | Fires when | Waits | Severity | Why this threshold |
|---|---|---|---|---|
| CPU above 80% | Average CPU use of a VM over 1 minute is above 80% | 5 min | warning | Builds and deploys cause short spikes. Five minutes separates a spike from a real problem. |
| Memory above 90% | Memory not available is above 90% | 5 min | warning | Linux uses free memory as cache, so "available" memory is measured, not "free". |
| Disk space below 20% | Free space on `/` is below 20% | 1 min | critical | A full disk breaks services quickly, so this one should be fast. |
| Container restarts | A container started more than 3 times in 15 minutes | none | warning | One restart can be normal. Repeated restarts mean a crash loop. |
| Container memory | A container uses more than 80% of its memory limit | 1 min | warning | Above its limit, the kernel kills the container. This warns before that. |
| VM unreachable | Prometheus cannot scrape a VM's Node Exporter | 1 min | critical | The VM, its network or its agent is down. |
| Elasticsearch health | The cluster is yellow or red, or no health data arrives | 1 min | critical | Yellow means a replica is missing, so a second failure would lose logs. |

### Advanced rules

**Disk predicted full (trend)**

```promql
predict_linear(node_filesystem_avail_bytes{mountpoint="/"}[10m], 4 * 3600) < 0
```

Fits a straight line through the free space of the last 10 minutes and projects it 4 hours ahead. If the projection reaches zero, it warns before the disk is actually full. In testing it fired while the disk was still over 80% free. It waits 2 minutes, so a single large download does not trigger it.

**CPU high and memory low (combined)**

```promql
(100 - avg by(instance)(rate(node_cpu_seconds_total{mode="idle"}[1m])) * 100 > 80)
  and on(instance)
(node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes * 100 < 15)
```

Fires only when both conditions are true on the **same** VM. `and on(instance)` matches the two results by VM name. A VM that is busy *and* short of memory is more urgent than either problem alone. It waits 2 minutes.

## Log alerts

Logstash checks every log line for three patterns:

| Pattern | Matches | Example cause |
|---|---|---|
| Failed password | `Failed password` | Someone guessing SSH passwords |
| Out of memory | `OOM`, `Out of memory`, `oom-kill` | The kernel killing a process |
| ERROR | the word `ERROR` | An application error |

A matching line is tagged `log_alert`, so it can also be found in Kibana with `tags : "log_alert"`. A short message with the VM name and the start of the line is posted to Discord. If Discord cannot be reached, the alert is dropped but the log is still stored.

## Routing and throttling

| Setting | Warning | Critical |
|---|---|---|
| Discord channel | main alerts channel | separate critical channel |
| Wait to group alerts that start together | 30 s | 10 s |
| Wait before reporting a change in a group | 2 min | 2 min |
| Repeat while still firing | every 4 h | every 1 h |

Alerts are grouped by alert name and VM, so one problem on one VM is one message.

Logstash has its own throttle: at most one message per VM and pattern every 5 minutes.

## Avoiding alert fatigue

Alert fatigue is when so many alerts arrive that people stop reading them. Measures used here:

1. **Waiting times (`for`).** A condition must stay true before it fires.
2. **Averages, not single samples.** CPU is averaged over a minute.
3. **Grouping and repeat limits**, as above.
4. **Severity.** Only conditions that need action soon are critical.
5. **Excluding known noise.** Two harmless sources matched the `ERROR` pattern and are now excluded:
   - Ansible logging its own command lines, which can contain the word.
   - `networkd-dispatcher` reporting container network interfaces that had already gone away.

   Trade-off: a real error that looked exactly like this noise would not notify, but it would still be stored and searchable in Kibana.
6. **Monitoring does not alert on itself.** Logs from the monitoring containers are excluded from pattern alerts, so they cannot flood the channel or loop.

One cause can still fire several alerts. For example, the memory test also fired the CPU alert, because the stress tool uses CPU too.

## Testing

Every alert was triggered on purpose to check it end to end. The commands and clean-up steps are in the README, under **Testing the alerts**.
