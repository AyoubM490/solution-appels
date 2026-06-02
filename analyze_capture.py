#!/usr/bin/env python3
"""Analyse la capture tcpdump et les logs FS pour comprendre l'échec ICE."""
import sys
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

print("=== Stats capture ===")
print(run("ls -la /tmp/audio_full.pcap"))
print(run("tcpdump -r /tmp/audio_full.pcap 2>&1 | wc -l"))

print("\n=== TOP 30 packets ===")
print(run("tcpdump -r /tmp/audio_full.pcap -nn -tttt 2>&1 | head -30"))

print("\n=== Source IPs of incoming packets ===")
print(run("tcpdump -r /tmp/audio_full.pcap -nn 2>&1 | awk '{print $3}' | cut -d. -f1-4 | sort | uniq -c | sort -rn | head -10"))

print("\n=== Dest IPs (vers serveur) ===")
print(run("tcpdump -r /tmp/audio_full.pcap -nn 2>&1 | grep -E '187.127.86.27' | head -10"))

print("\n=== STUN packets specifically (binding requests) ===")
print(run("tcpdump -r /tmp/audio_full.pcap -nn 2>&1 | head -50"))

print("\n=== Kamailio logs récents ===")
print(run("docker logs calls-kamailio --since 5m 2>&1 | grep -E 'INVITE|REGISTER|ACK|BYE|leg' | tail -25"))

print("\n=== FS-1 logs récents - tout sur l'appel ===")
print(run("docker logs freeswitch-1 --since 5m 2>&1 | grep -iE 'INVITE|hangup|answer|select.*media|m=audio|ICE|STUN|dtls|fingerprint|chan|state|ring' | tail -40"))

print("\n=== FS-2 logs récents ===")
print(run("docker logs freeswitch-2 --since 5m 2>&1 | grep -iE 'INVITE|hangup|answer|ICE|STUN|dtls' | tail -20"))

ssh.close()
