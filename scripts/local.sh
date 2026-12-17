#!/usr/bin/env bash
# Control de la instalación existente desde la terminal de AlmaLinux.
set -euo pipefail
cd "$(dirname "$0")/.."
compose() {
    docker compose -p san-rafael-restaurante "$@"
}
case ${1:-estado} in
    iniciar) compose start --wait --wait-timeout 120 ;;
    detener) compose stop ;;
    reiniciar)
        compose restart
        compose start --wait --wait-timeout 120
        ;;
    estado) compose ps -a ;;
    errores) compose logs --no-color --tail 100 ;;
    verificar)
        compose exec -T nginx nginx -t
        python3 -B scripts/database/run.py verify
        python3 -B scripts/check.py
        ;;
    abrir)
        profile="$PWD/.local/firefox-san-rafael"
        sha256sum --check --status "$profile/servidor.sha256" || {
            echo 'Comprueba el certificado y el perfil local antes de abrir Firefox.' >&2
            exit 1
        }
        ip=$(sed -n 's/^LAN_IP=//p' .env)
        [[ $ip =~ ^[0-9]+(\.[0-9]+){3}$ ]] || exit 1
        exec firefox --no-remote --profile "$profile" "https://$ip/"
        ;;
    *) echo 'Uso: scripts/local.sh {estado|iniciar|detener|reiniciar|errores|verificar|abrir}' >&2; exit 2 ;;
esac
