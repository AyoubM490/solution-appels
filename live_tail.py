#!/usr/bin/env python3
"""Capture en temps réel pendant 60s: kamailio + FS."""
import sys, time
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)

print("Démarrage capture... Lance un appel MAINTENANT.\n")

# Truncate logs then wait 60s and dump
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

# Get baseline timestamps to filter later
since = run("date -u +%s")
print(f"Timestamp baseline: {since}")

print("Attente 45s...")
time.sleep(45)

print("\n=== KAMAILIO logs récents (since 1min) ===")
print(run("docker logs calls-kamailio --since 1m 2>&1 | grep '<script>\\|ERROR\\|WARNING' | grep -vE 'fix_hostname|outbound|sctp|tm.*Module|sl.*could not bind|nathelper' | tail -40"))

print("\n=== FS-1 logs récents ===")
print(run("docker logs freeswitch-1 --since 1m 2>&1 | grep -iE 'INVITE|HANGUP|Ring|recv|NO_USER|originate|CHANNEL_|cause' | tail -25"))

print("\n=== FS-2 logs récents ===")
print(run("docker logs freeswitch-2 --since 1m 2>&1 | grep -iE 'INVITE|HANGUP|Ring|recv|NO_USER|originate|CHANNEL_|cause' | tail -25"))

ssh.close()
