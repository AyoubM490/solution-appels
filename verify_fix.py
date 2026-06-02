#!/usr/bin/env python3
"""Vérifie que l'alias est bien stocké dans usrloc et observe un appel."""
import sys
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST = "187.127.86.27"
USER = "root"
PASS = "q6I?xU(xzWk(Q;nx"

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, 22, USER, PASS, timeout=30)

def run(cmd):
    _, o, e = ssh.exec_command(cmd, get_pty=False)
    return (o.read() + e.read()).decode('utf-8', 'replace').strip()

print("=== Contacts enregistrés (usrloc) ===")
print(run("docker exec calls-kamailio kamctl ul show 2>&1 | head -40"))

print("\n=== Logs Kamailio - 50 dernières lignes ===")
print(run("docker logs calls-kamailio --tail 50 2>&1"))

print("\n=== Logs FreeSWITCH-1 - INVITE récents ===")
print(run("docker logs freeswitch-1 --since 5m 2>&1 | grep -iE 'INVITE|HANGUP_CAUSE|recv|NO_USER_RESPONSE' | tail -20"))

print("\n=== Logs FreeSWITCH-2 - INVITE récents ===")
print(run("docker logs freeswitch-2 --since 5m 2>&1 | grep -iE 'INVITE|HANGUP_CAUSE|recv|NO_USER_RESPONSE' | tail -20"))

ssh.close()
