FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive

# Dépôt officiel Kamailio pour Debian Bookworm
RUN apt-get update && apt-get install -y --no-install-recommends \
        curl \
        ca-certificates \
        gnupg \
    && curl -fsSL https://deb.kamailio.org/kamailiodebkey.gpg \
       | gpg --dearmor -o /usr/share/keyrings/kamailio-archive-keyring.gpg \
    && echo "deb [signed-by=/usr/share/keyrings/kamailio-archive-keyring.gpg] \
       https://deb.kamailio.org/kamailio58 bookworm main" \
       > /etc/apt/sources.list.d/kamailio.list \
    && apt-get update && apt-get install -y --no-install-recommends \
        kamailio \
        kamailio-postgres-modules \
        kamailio-websocket-modules \
        kamailio-tls-modules \
        kamailio-extra-modules \
    && rm -rf /var/lib/apt/lists/*

COPY kamailio.cfg /etc/kamailio/kamailio.cfg
# Convertir CRLF -> LF (fichier edite sur Windows) + valider la config
RUN sed -i 's/\r$//' /etc/kamailio/kamailio.cfg && kamailio -c -f /etc/kamailio/kamailio.cfg 2>&1 | grep -v DEBUG; exit 0

EXPOSE 5080/tcp 5080/udp 5088/tcp

CMD ["kamailio", "-DD", "-E", "-f", "/etc/kamailio/kamailio.cfg"]
