#!/usr/bin/env bash
set -euo pipefail # end script after first error
cd /opt/stun-sla
ARGS=()
while read -r ip; do
  [ -n "$ip" ] && ARGS+=(--agent-bootstrap "${ip}:9092")
done < agents_private_ips.txt
nohup ./venv/bin/python central.py --central-bootstrap "127.0.0.1:9092" "${ARGS[@]}" --log-file "logs/central.jsonl" > logs/central.out 2>&1 &
echo $! > logs/central.pid
