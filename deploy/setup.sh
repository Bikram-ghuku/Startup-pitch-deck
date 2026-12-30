#!/usr/bin/env bash
# One-time setup, run on your own machine from a clone with a .env and a logged-in gh:
#   deploy/setup.sh opc@<server-ip> [ssh options, such as -i ~/.ssh/my-key]
# Copies the deploy files to the server, serves /slide-gen/ through its nginx, and gives GitHub Actions
# a new key that can only run deploy.sh. Safe to run again: it replaces the key.
set -euo pipefail
cd "$(dirname "$0")/.."
host=${1:?Usage: deploy/setup.sh user@server [ssh options]}; shift
repo=$(gh repo view --json nameWithOwner -q .nameWithOwner)
key_line=$(grep -m1 '^GROQ_API_KEY=.' .env) || { echo "Put GROQ_API_KEY=... in .env first"; exit 1; }
known=$(ssh-keygen -F "${host#*@}" | grep -v '^#') || { echo "Connect once with ssh first, to check and save the server's host key"; exit 1; }
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
ssh-keygen -q -t ed25519 -N '' -C slide-gen-deploy -f "$tmp/key"

ssh "$@" "$host" 'mkdir -p ~/slide-gen'
tar -c -C deploy compose.yml deploy.sh slide-gen.location | ssh "$@" "$host" 'tar -x --no-same-owner -C ~/slide-gen && chmod 755 ~/slide-gen/deploy.sh'
printf '%s\n' "$key_line" | ssh "$@" "$host" 'umask 077; cat > ~/slide-gen/.env; chmod 600 ~/slide-gen/.env'
# Only this app's line in authorized_keys is replaced
ssh "$@" "$host" 'set -e; read -r pub; cd ~/.ssh; cp -p authorized_keys authorized_keys.bak
  { grep -v " slide-gen-deploy$" authorized_keys.bak || true; echo "restrict,command=\"$HOME/slide-gen/deploy.sh\" $pub"; } > authorized_keys' < "$tmp/key.pub"
# A mistake here must not take the other sites down: nginx checks the file before it is used
ssh "$@" "$host" 'set -e; site=~/setu/sites/slide-gen.location; cat ~/slide-gen/slide-gen.location > "$site"; rm ~/slide-gen/slide-gen.location  # not mv: SELinux labels
  docker exec deploy-nginx-1 nginx -t || { rm "$site"; echo "nginx refused the new file, so it was removed"; exit 1; }
  docker exec deploy-nginx-1 nginx -s reload'

gh secret set DEPLOY_KEY -R "$repo" < "$tmp/key"
printf '%s\n' "$known" | gh secret set DEPLOY_KNOWN_HOSTS -R "$repo"
gh variable set DEPLOY_HOST -R "$repo" --body "$host"
last=$(gh run list -R "$repo" -w deploy.yml -L 1 --json databaseId -q '.[0].databaseId')
if [[ -n $last ]]; then gh run rerun "$last" -R "$repo" && echo "Deploying. Follow it with: gh run watch $last -R $repo"; else echo "Ready. The next push deploys."; fi
