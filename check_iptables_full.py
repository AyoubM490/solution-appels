#!/usr/bin/env python3
"""Vérifie iptables complet (toutes chains) et conntrack pour UDP."""
import sys
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

print("=== Toutes les chains iptables filter ===")
print(run("iptables -L -n -v 2>&1 | head -100"))

print("\n=== iptables nat POSTROUTING ===")
print(run("iptables -t nat -L POSTROUTING -n -v 2>&1"))

print("\n=== Test : envoyer UDP depuis le conteneur FS-2 vers IP externe (8.8.8.8:53) ===")
print(run("docker exec freeswitch-2 sh -c 'echo TEST | nc -u -w 1 8.8.8.8 53; echo exit_code=$?' 2>&1"))

print("\n=== Test : envoyer UDP depuis le conteneur FS-2 vers 41.92.106.112:20000 ===")
print(run("docker exec freeswitch-2 sh -c 'echo TEST | nc -u -w 1 41.92.106.112 20000; echo exit_code=$?' 2>&1"))

print("\n=== conntrack UDP entries ===")
print(run("conntrack -L -p udp 2>&1 | grep -E '20[01][0-9][0-9]|41.92.106' | head -20"))

print("\n=== Forward stats UDP (drops) ===")
print(run("iptables -L FORWARD -n -v 2>&1 | head -30"))

print("\n=== DOCKER-USER chain ===")
print(run("iptables -L DOCKER-USER -n -v 2>&1"))

print("\n=== DOCKER-FORWARD chain ===")
print(run("iptables -L DOCKER-FORWARD -n -v 2>&1"))

print("\n=== DOCKER chain (filter) ===")
print(run("iptables -L DOCKER -n -v 2>&1 | head -30"))

ssh.close()
