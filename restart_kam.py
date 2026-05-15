#!/usr/bin/env python3
"""Restart Kamailio to clear in-memory usrloc cache (db_mode=0)."""
import sys
sys.stdout.reconfigure(encoding='utf-8')
import paramiko, time

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

print("=== Restart Kamailio ===")
print(run("docker restart calls-kamailio 2>&1 | tail -5"))
time.sleep(5)
print("\n=== State ===")
print(run("docker ps --filter name=calls-kamailio --format 'table {{.Names}}\\t{{.Status}}'"))
print("\n=== Last logs ===")
print(run("docker logs calls-kamailio --tail 15 2>&1"))
ssh.close()
print("\nCache usrloc vidé. Demande aux utilisateurs de Ctrl+Shift+R puis réessaie un appel.")
