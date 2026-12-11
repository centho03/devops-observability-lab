#!/bin/bash
# Smoke test after a deploy: through the load balancer, every answer must come
# from the new version, and both web servers must answer.
# Usage: tests/smoke.sh <commit SHA>
set -eu
expected="${1:?commit required}"
short="${expected:0:12}"
python3 - "$short" <<'PY'
import json, sys, time, urllib.error, urllib.request
want = sys.argv[1]
seen = set()

# Retries briefly, because containers may still be starting.
def read_metrics():
    last = None
    for attempt in range(5):
        try:
            with urllib.request.urlopen("http://192.168.56.10/metrics", timeout=10) as reply:
                return json.load(reply)
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code not in (502, 503, 504) or attempt == 4:
                raise
        except urllib.error.URLError as exc:
            last = exc
            if attempt == 4:
                raise
        time.sleep(2)
    raise last

for _ in range(10):
    body = read_metrics()
    if body.get("version") != want:
        sys.exit(f"version {body.get('version')} != {want}")
    seen.add(body.get("responding_web_server"))
if seen != {"web1", "web2"}:
    sys.exit(f"saw {seen}")
print("smoke ok", sorted(seen))
PY