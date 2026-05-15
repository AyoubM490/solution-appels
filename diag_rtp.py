#!/usr/bin/env python3
import sys
sys.stdout.reconfigure(encoding='utf-8')
import paramiko
HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

print("=== FS-2 dernier appel (ICE, RTP, SDP, ANSWER) ===")
print(run("docker logs freeswitch-2 --since 3m 2>&1 | grep -iE 'ICE|RTP|SDP|ANSWER|m=audio|c=IN|a=candidate|a=rtcp|sendrecv|bind|cause|hangup|stun|ms[\\s_]?ndi|writing.*bytes' | tail -40"))

print("\n=== FS-2 - ports en écoute ===")
print(run("docker exec freeswitch-2 ss -ulnp 2>&1 | grep -E '20[01][0-9][0-9]' | head -10"))

print("\n=== Profil sofia internal (RTP config) ===")
print(run("docker exec freeswitch-2 fs_cli -x 'sofia status profile internal' 2>&1 | grep -iE 'RTP-IP|Ext-RTP|RTP-PORTS|Auto-NAT'"))

print("\n=== STUN config ===")
print(run("docker exec freeswitch-2 grep -E 'rtp|stun|ext_' /etc/freeswitch/autoload_configs/sofia.conf.xml 2>&1 | head -20"))

ssh.close()
