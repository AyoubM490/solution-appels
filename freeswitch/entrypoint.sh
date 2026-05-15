#!/bin/sh
set -e

VANILLA_DIR="/usr/share/freeswitch/conf/vanilla"
FS_CONF="/etc/freeswitch"

# Initialiser la config depuis le répertoire vanilla si elle n'existe pas encore
if [ ! -f "${FS_CONF}/freeswitch.xml" ]; then
    mkdir -p "${FS_CONF}"
    cp -r "${VANILLA_DIR}/." "${FS_CONF}/"
fi

# Injecter les variables d'environnement dans vars.xml
RTP_START=${RTP_START_PORT:-16384}
RTP_END=${RTP_END_PORT:-16884}
DOMAIN=${SIP_DOMAIN:-host.docker.internal}

sed -i "s|data=\"rtp_start_port=.*\"|data=\"rtp_start_port=${RTP_START}\"|g" "${FS_CONF}/vars.xml"
sed -i "s|data=\"rtp_end_port=.*\"|data=\"rtp_end_port=${RTP_END}\"|g"       "${FS_CONF}/vars.xml"
sed -i "s|data=\"domain=.*\"|data=\"domain=${DOMAIN}\"|g"                    "${FS_CONF}/vars.xml"
EXT_IP=${EXT_IP:-127.0.0.1}
sed -i "s|data=\"ext_ip=.*\"|data=\"ext_ip=${EXT_IP}\"|g"                    "${FS_CONF}/vars.xml"

# Patch switch.conf.xml with actual RTP port range (the SIP profile params don't apply here)
SWITCH_CONF="${FS_CONF}/autoload_configs/switch.conf.xml"
if [ -f "$SWITCH_CONF" ]; then
    sed -i "s|.*<param name=\"rtp-start-port\".*|    <param name=\"rtp-start-port\" value=\"${RTP_START}\"/>|" "$SWITCH_CONF"
    sed -i "s|.*<param name=\"rtp-end-port\".*|    <param name=\"rtp-end-port\" value=\"${RTP_END}\"/>|"       "$SWITCH_CONF"
fi

exec freeswitch "$@"
