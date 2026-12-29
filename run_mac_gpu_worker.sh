#!/bin/bash
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
export GPU_WORKER_ID="mac_mini_node_01"
if ! pgrep -x "ollama" >/dev/null; then
  nohup /opt/homebrew/bin/ollama serve >/tmp/ollama_mac.log 2>&1 &
  sleep 3
fi
/opt/homebrew/bin/ollama pull qwen2.5:7b >/tmp/ollama_pull.log 2>&1
exec /usr/bin/python3 "$HOME/bnb-data-engine/swarm_bot/gpu_worker_client.py"
