#!/usr/bin/env python3
import sys
sys.stdout.reconfigure(encoding='utf-8')
import paramiko
HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

print("=== Modules disponibles (outbound, websocket, etc.) ===")
print(run("docker exec calls-kamailio ls /usr/lib/x86_64-linux-gnu/kamailio/modules/ | grep -iE 'outbound|websocket|nathelper|registrar|path'"))

print("\n=== Liste de TOUS les .so disponibles ===")
print(run("docker exec calls-kamailio ls /usr/lib/x86_64-linux-gnu/kamailio/modules/ | head -100"))

ssh.close()
