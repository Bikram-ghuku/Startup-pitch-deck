#!/usr/bin/env bash
# Runs an image behind nginx with the server's own location file and checks the pages: deploy/check.sh <image>
set -euo pipefail
cd "$(dirname "$0")"
net=slide-gen-check-$$
trap 'docker rm -f $net-app $net-nginx >/dev/null 2>&1; docker network rm $net >/dev/null 2>&1' EXIT
docker network create $net >/dev/null
docker run -d --name $net-app --network $net --network-alias slide-gen "$1" >/dev/null
docker run -d --name $net-nginx --network $net -p 127.0.0.1::80 nginx:1.29-alpine \
  sh -c "echo '$(printf 'server { listen 80; absolute_redirect off; %s }' "$(cat slide-gen.location)" | base64 -w0)' | base64 -d > /etc/nginx/conf.d/default.conf && exec nginx -g 'daemon off;'" >/dev/null
for _ in $(seq 60); do
  [[ $(docker inspect -f '{{.State.Health.Status}}' $net-app) == healthy ]] && break
  sleep 1
done
url=http://$(docker port $net-nginx 80)/slide-gen
get() { curl -fsSL --retry 5 --retry-all-errors --retry-delay 1 "$url$1"; }
get "" | grep -q "<title>Startup Pitch Deck"
get /static/app.js | grep -q "api/runs"
get /sample | grep -q 'class="slide'
[[ $(get "/api/runs?ids=") == "[]" ]]
# Without a key it must say so, and the data folder must be writable
docker exec $net-app sh -c 'touch output/x && rm output/x && test ! -e .env'
curl -sS -X POST -H 'content-type: application/json' -d '{"idea":"A machine that sells umbrellas outside stations"}' "$url/api/runs" | grep -q GROQ_API_KEY
for old in /pitch-deck /pitch-deck/ /setu/pitch-deck /setu/slide-gen; do
  [[ $(curl -s -o /dev/null -w '%{redirect_url}' "${url%/slide-gen}$old") == "$url/" ]]
done
# While the app restarts, visitors see a page that says so
docker stop -t 1 $net-app >/dev/null
[[ $(curl -s -o /dev/null -w '%{http_code}' "$url/") == 503 ]]
echo "The image works under /slide-gen/"
