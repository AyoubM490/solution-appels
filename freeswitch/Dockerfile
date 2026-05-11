FROM safarov/freeswitch:latest

COPY conf/vars.xml /usr/share/freeswitch/conf/vanilla/vars.xml
COPY conf/sip_profiles/internal.xml /usr/share/freeswitch/conf/vanilla/sip_profiles/internal.xml
COPY conf/directory/default.xml /usr/share/freeswitch/conf/vanilla/directory/default.xml
COPY conf/dialplan/default.xml /usr/share/freeswitch/conf/vanilla/dialplan/default.xml
COPY conf/autoload_configs/modules.conf.xml /usr/share/freeswitch/conf/vanilla/autoload_configs/modules.conf.xml
COPY conf/autoload_configs/event_socket.conf.xml /usr/share/freeswitch/conf/vanilla/autoload_configs/event_socket.conf.xml
COPY conf/autoload_configs/acl.conf.xml      /usr/share/freeswitch/conf/vanilla/autoload_configs/acl.conf.xml
COPY conf/autoload_configs/xml_curl.conf.xml /usr/share/freeswitch/conf/vanilla/autoload_configs/xml_curl.conf.xml

RUN mkdir -p /var/lib/freeswitch/recordings && chmod 777 /var/lib/freeswitch/recordings

COPY entrypoint.sh /entrypoint.sh
RUN sed -i 's/\r$//' /entrypoint.sh && chmod +x /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]
