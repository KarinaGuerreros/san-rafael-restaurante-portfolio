#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
ip=${1:-127.0.0.1}
python3 -c 'import ipaddress,sys; a=ipaddress.IPv4Address(sys.argv[1]); assert any(a in ipaddress.ip_network(n) for n in ["10.0.0.0/8","172.16.0.0/12","192.168.0.0/16","127.0.0.1/32"])' "$ip"
mkdir -p .local/{tls,sessions,carta}
mkdir -p backend/storage/app/private/carta
if [[ ! -e .env ]]; then
    set -C
    cat >.env <<VARS
LAN_IP=$ip
LOCAL_UID=$(id -u)
LOCAL_GID=$(id -g)
APP_KEY=base64:$(openssl rand -base64 32)
DB_PASSWORD=$(openssl rand -hex 32)
MYSQL_ROOT_PASSWORD=$(openssl rand -hex 32)
REVERB_APP_ID=$(openssl rand -hex 8)
REVERB_APP_KEY=$(openssl rand -hex 16)
REVERB_APP_SECRET=$(openssl rand -hex 32)
VARS
    set +C
fi
grep -Fxq "LAN_IP=$ip" .env || { echo 'Revisa LAN_IP en .env'; exit 1; }
chmod 600 .env
if [[ ! -e .local/tls/server.key ]]; then
    openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -days 180 \
        -subj /CN=sanrafael.home.arpa -addext "subjectAltName=DNS:sanrafael.home.arpa,IP:$ip" \
        -addext 'basicConstraints=critical,CA:FALSE' -addext 'extendedKeyUsage=serverAuth' \
        -keyout .local/tls/server.key -out .local/tls/server.crt
fi
openssl x509 -in .local/tls/server.crt -checkip "$ip" -noout | grep 'does match'
