#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 077
docker compose version
docker info >/dev/null
if [ ! -e .env ]; then
  app=$(openssl rand -hex 20)
  viewer=$(openssl rand -hex 20)
  (set -C; printf 'HOMETAB_PASSWORD=%s\nVIEWER_PASSWORD=%s\n' "$app" "$viewer" >.env)
fi
grep -q '^VIEWER_PASSWORD=' .env || { echo 'Use a fresh folder without the old .env'; exit 1; }
docker compose config --quiet
docker compose up -d --build
docker compose exec -T gateway python check.py
echo 'Use the private password after the equals sign. Do not share it.'
grep '^HOMETAB_PASSWORD=' .env
echo 'Open http://127.0.0.1:8787'
