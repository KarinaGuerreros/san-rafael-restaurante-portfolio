#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
scripts/init.sh "${1:-127.0.0.1}"
docker compose config -q
cmp docs/ux-ui/assets/image_6654a5eb.jpg frontend/public/logo-san-rafael.jpg
docker compose build php nginx
# Composer necesita red de descarga solo durante la preparación.
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/backend:/var/www/backend:z" \
    san-rafael-restaurante-php:dev composer install --no-interaction --no-progress
docker compose up -d --no-build --wait
