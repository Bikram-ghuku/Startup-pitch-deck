#!/usr/bin/env bash
# On the server: ~/slide-gen/deploy.sh. The deploy key can run only this, as "deploy <commit>".
# Starts that commit's image and goes back to the previous one if it does not become healthy.
set -euo pipefail
cd "$(dirname "$0")"
tag=${SSH_ORIGINAL_COMMAND:-deploy ${1:-}}
tag=${tag#deploy }
[[ $tag =~ ^[0-9a-f]{40}$ ]] || { echo "Usage: deploy <commit>"; exit 2; }
exec 9> .lock && flock 9
old=$(cat .tag 2>/dev/null || true)
start() { TAG=$1 docker compose up -d --wait --wait-timeout 180; }
TAG=$tag docker compose pull -q
if start "$tag"; then
  echo "$tag" > .tag
  if [[ -n $old && $old != "$tag" ]]; then docker image rm "ghcr.io/bikram-ghuku/startup-pitch-deck:$old" || true; fi
  echo "Running $tag"
else
  TAG=$tag docker compose logs --tail 40
  if [[ -n $old ]]; then echo "Going back to $old"; start "$old"; fi
  exit 1
fi
