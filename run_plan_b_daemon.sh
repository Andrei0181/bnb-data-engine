#!/bin/bash
pkill -f "paid_v32_gateway.py" 2>/dev/null || true
pkill -f "cloudflared tunnel" 2>/dev/null || true
/Users/andreyberestof/.crunch_venv/bin/python3 /Users/andreyberestof/bnb-data-engine/swarm_bot/paid_v32_gateway.py > /tmp/swarm_local.log 2>&1 &
sleep 2
exec /opt/homebrew/bin/cloudflared tunnel --no-autoupdate --url http://127.0.0.1:8088 > /tmp/cf_tunnel.log 2>&1
