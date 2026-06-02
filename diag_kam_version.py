#!/usr/bin/env python3
import sys
sys.stdout.reconfigure(encoding='utf-8')
import paramiko
HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

print("=== Kamailio version ===")
print(run("docker exec calls-kamailio kamailio -V 2>&1 | head -5"))

print("\n=== test /etc/hosts in kamailio container ===")
print(run("docker exec calls-kamailio cat /etc/hosts"))

print("\n=== test resolve host.docker.internal in kamailio ===")
print(run("docker exec calls-kamailio getent hosts host.docker.internal 2>&1 || echo 'NOT RESOLVABLE'"))

ssh.close()
