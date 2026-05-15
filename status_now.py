#!/usr/bin/env python3
"""Voir derniers events sur le système."""
import sys
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

print("=== Derniers events Kamailio (10min) ===")
print(run("docker logs calls-kamailio --since 10m 2>&1 | grep -E 'INVITE|ACK|BYE|REGISTER' | tail -20"))

print("\n=== Derniers events FS-1 (5min) ===")
print(run("docker logs freeswitch-1 --since 5m 2>&1 | grep -iE 'INVITE|hangup|ring|answer|new channel' | tail -20"))

print("\n=== Derniers events FS-2 (5min) ===")
print(run("docker logs freeswitch-2 --since 5m 2>&1 | grep -iE 'INVITE|hangup|ring|answer|new channel' | tail -20"))

print("\n=== Verif rtp-secure-media est bien optional ===")
print(run("docker exec freeswitch-1 grep 'rtp-secure-media' /etc/freeswitch/sip_profiles/internal.xml"))
print(run("docker exec freeswitch-2 grep 'rtp-secure-media' /etc/freeswitch/sip_profiles/internal.xml"))

print("\n=== Profile internal status FS-1 ===")
print(run("docker exec freeswitch-1 fs_cli -x 'sofia status profile internal' 2>&1 | head -25"))

ssh.close()
