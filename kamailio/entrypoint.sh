#!/bin/sh
set -e

REALM=${KAMAILIO_SIP_DOMAIN:-host.docker.internal}
sed "s|##SIP_DOMAIN##|${REALM}|g" /etc/kamailio/kamailio.cfg.template > /etc/kamailio/kamailio.cfg

exec kamailio -DD -E -f /etc/kamailio/kamailio.cfg
