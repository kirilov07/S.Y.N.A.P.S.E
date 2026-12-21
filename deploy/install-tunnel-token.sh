#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 ]]; then
  echo "Usage: $0 '<tunnel-token>'"
  exit 1
fi

TOKEN="$1"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ENV_FILE="$HOME/.cloudflared/tunnel.env"

mkdir -p "$HOME/.cloudflared"
printf 'TUNNEL_TOKEN=%s\n' "$TOKEN" > "$ENV_FILE"
chmod 600 "$ENV_FILE"

install -m 644 "$ROOT/deploy/systemd/cloudflared.service" "$HOME/.config/systemd/user/cloudflared.service"
systemctl --user daemon-reload
systemctl --user enable cloudflared.service
systemctl --user restart cloudflared.service

sleep 3
systemctl --user status cloudflared.service --no-pager || true
