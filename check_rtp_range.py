#!/usr/bin/env python3
"""Vérifie la vraie plage RTP de FS et pourquoi 20020 est utilisé."""
import sys
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

print("=== Vars FS-1 ===")
print(run("docker exec freeswitch-1 grep -E 'rtp_start_port|rtp_end_port|external_rtp_ip|external_sip_ip|local_ip|domain|ext_ip' /etc/freeswitch/vars.xml 2>&1"))

print("\n=== Vars FS-2 ===")
print(run("docker exec freeswitch-2 grep -E 'rtp_start_port|rtp_end_port' /etc/freeswitch/vars.xml 2>&1"))

print("\n=== FS-1 RTP ports actifs (qui écoutent) ===")
print(run("docker exec freeswitch-1 ss -ulnp 2>&1 | grep -E '200[0-9][0-9]|2010[0-9]|201[0-9][0-9]' | head -30"))

print("\n=== FS-1 docker-compose ports mapping ===")
print(run("docker port freeswitch-1 2>&1"))

print("\n=== FS-2 docker-compose ports mapping ===")
print(run("docker port freeswitch-2 2>&1"))

print("\n=== iptables DNAT pour port 20020 ? ===")
print(run("iptables -t nat -L -n 2>&1 | grep -E '20020|20019|20030|20050'"))

print("\n=== FS internal.xml ports config ===")
print(run("docker exec freeswitch-1 grep -E 'rtp|port' /etc/freeswitch/sip_profiles/internal.xml 2>&1 | head -20"))

print("\n=== Dernier SDP réel envoyé par FS - chercher m=audio ===")
print(run("docker logs freeswitch-1 --since 10m 2>&1 | grep 'm=audio' | tail -10"))
print("---FS-2---")
print(run("docker logs freeswitch-2 --since 10m 2>&1 | grep 'm=audio' | tail -10"))

ssh.close()
