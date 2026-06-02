#!/usr/bin/env python3
import sys
sys.stdout.reconfigure(encoding='utf-8')
import paramiko
HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

print("=== Kamailio - logs récents (200 lignes) ===")
print(run("docker logs calls-kamailio --tail 200 2>&1 | grep -v 'WebSocket closed\\|WS path added\\|module not\\|outbound module\\|probe_max\\|SO_\\|TCP_USER_TIMEOUT\\|ip6\\|tcp_init\\|main(\\|core/udp\\|sctp_core\\|fix_hostname'"))

print("\n\n=== FreeSWITCH-1 - logs récents ===")
print(run("docker logs freeswitch-1 --since 5m 2>&1 | grep -iE 'INVITE|HANGUP|Ring|recv|NO_USER|originate|CHANNEL_|sending|cause|478' | tail -40"))

print("\n=== FreeSWITCH-2 - logs récents ===")
print(run("docker logs freeswitch-2 --since 5m 2>&1 | grep -iE 'INVITE|HANGUP|Ring|recv|NO_USER|originate|CHANNEL_|sending|cause|478' | tail -40"))

ssh.close()
