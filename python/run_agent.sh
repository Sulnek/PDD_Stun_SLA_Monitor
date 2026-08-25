#!/usr/bin/env bash
set -euo pipefail # end script after first error
NODE_NAME="${1:-$(hostname)}"
cd /opt/stun-sla
nohup ./venv/bin/python agent.py --node "$NODE_NAME" --bootstrap "127.0.0.1:9092" --log-file "logs/agent_${NODE_NAME}.jsonl" > "logs/agent_${NODE_NAME}.out" 2>&1 &
echo $! > "logs/agent_${NODE_NAME}.pid"
