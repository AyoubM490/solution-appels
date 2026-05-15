#!/usr/bin/env python3
"""Active early media + paramètres media bridge essentiels dans le dialplan."""
import sys, time
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

DP = "/opt/solution-appels/freeswitch/conf/dialplan/default.xml"

print("=== Dialplan actuel ===")
print(run(f"cat {DP}"))

ssh.close()
