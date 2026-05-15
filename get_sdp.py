#!/usr/bin/env python3
"""Lis les logs FS pour trouver le dernier SDP envoyé."""
import sys
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

# Active sofia siptrace de manière persistante
print("=== Active siptrace+ debug ===")
print(run("docker exec freeswitch-1 fs_cli -x 'sofia global siptrace on' 2>&1"))
print(run("docker exec freeswitch-2 fs_cli -x 'sofia global siptrace on' 2>&1"))

print("\n=== Tous les logs FS-1 récents (10 min) ===")
print(run("docker logs freeswitch-1 --since 15m 2>&1 | tail -200"))

ssh.close()
