#!/usr/bin/env python3
"""Analyse pcap et logs."""
import sys
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

print("=== Stats pcap ===")
print(run("ls -la /tmp/all.pcap"))
print(run("tcpdump -r /tmp/all.pcap 2>&1 | wc -l"))

print("\n=== Sample des premiers paquets ===")
print(run("tcpdump -r /tmp/all.pcap -nn 2>&1 | head -30"))

print("\n=== Pairs unique src.port > dst.port ===")
# format: timestamp ifname dir IP src.port > dst.port: UDP ...
print(run("tcpdump -r /tmp/all.pcap -nn 2>&1 | grep -oE '[0-9]+\\.[0-9]+\\.[0-9]+\\.[0-9]+\\.[0-9]+ > [0-9]+\\.[0-9]+\\.[0-9]+\\.[0-9]+\\.[0-9]+' | sort | uniq -c | sort -rn | head -20"))

print("\n=== Kamailio recent INVITE ===")
print(run("docker logs calls-kamailio --since 5m 2>&1 | grep -E 'INVITE|ACK|BYE' | tail -20"))

print("\n=== FS-1 logs - tout récent ===")
print(run("docker logs freeswitch-1 --tail 80 2>&1 | grep -vE 'periodic'"))

print("\n=== FS-2 logs - tout récent ===")
print(run("docker logs freeswitch-2 --tail 80 2>&1 | grep -vE 'periodic'"))

ssh.close()
