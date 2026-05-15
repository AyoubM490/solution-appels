#!/bin/sh
set -e

mkdir -p /etc/nginx/ssl

if [ ! -f /etc/nginx/ssl/nginx.crt ]; then
    CN=${SERVER_IP:-localhost}
    # Detect if CN is an IP address or hostname
    if echo "$CN" | grep -qE '^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$'; then
        SAN="IP:${CN}"
    else
        SAN="DNS:${CN}"
    fi
    openssl req -x509 -nodes -days 3650 -newkey rsa:2048 \
        -keyout /etc/nginx/ssl/nginx.key \
        -out  /etc/nginx/ssl/nginx.crt \
        -subj "/CN=${CN}" \
        -addext "subjectAltName=${SAN}" \
        2>/dev/null
    echo "Certificat SSL genere pour CN=${CN} SAN=${SAN}"
fi

exec nginx -g "daemon off;"
