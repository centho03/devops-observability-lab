#!/usr/bin/env bash
# Fill / until only 18% is free, which triggers the "below 20%" alert.
# Run on a lab VM with sudo, but not on monitor (Elasticsearch needs the space).
# Cleanup: sudo rm /large_file.img
set -euo pipefail

file=/large_file.img
read -r size avail < <(df -B1 --output=size,avail / | tail -n 1)
fill=$(( avail - size * 18 / 100 ))

if (( fill <= 0 )); then
  echo "Already below 18% free, nothing to do."
  exit 0
fi

fallocate -l "$fill" "$file"
df -h /
echo "Created $file. Remove it after the test: sudo rm $file"
