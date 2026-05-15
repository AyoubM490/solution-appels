#!/usr/bin/env python3
"""Diagnostic complet état actuel - re-test appel"""
import sys, time
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

print("=== Conteneurs ===")
print(run("cd /opt/solution-appels && docker compose ps --format 'table {{.Name}}\\t{{.Status}}'"))

print("\n=== Kamailio logs - 2 dernières minutes ===")
print(run("docker logs calls-kamailio --since 2m 2>&1 | grep '<script>\\|ERROR\\|WARNING' | grep -vE 'fix_hostname|outbound module|tm.*Module not init|sl.*could not bind' | tail -40"))

print("\n=== FS-1 logs - 2 dernières minutes ===")
print(run("docker logs freeswitch-1 --since 2m 2>&1 | grep -iE 'INVITE|HANGUP|Ring|recv|NO_USER|originate|cause|sending|received' | tail -25"))

print("\n=== FS-2 logs - 2 dernières minutes ===")
print(run("docker logs freeswitch-2 --since 2m 2>&1 | grep -iE 'INVITE|HANGUP|Ring|recv|NO_USER|originate|cause|sending|received' | tail -25"))

ssh.close()
