#!/usr/bin/env python3
"""Capture détaillée packets UDP RTP entrants ET sortants + DTLS/STUN."""
import sys, time
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

print("=== Lancement tcpdump 50s sur ports RTP (in/out, with src/dst) ===")
# capture on the public interface (eth0) all UDP on the RTP port range
run("rm -f /tmp/udp_capture.txt; timeout 50 tcpdump -i eth0 -n 'udp portrange 20101-20200' -ttt -c 500 > /tmp/udp_capture.txt 2>&1 &")
time.sleep(1)

print("\n*** APPELLE ET DECROCHE MAINTENANT — Parle 10s, puis attends ***")
print("Attente 48s...")
time.sleep(48)

print("\n=== UDP packets captured (incoming) ===")
print(run("grep -E '187.127.86.27.20[01][0-9][0-9]:' /tmp/udp_capture.txt | head -30"))

print("\n=== Source IPs of received packets ===")
print(run("awk '{print $4}' /tmp/udp_capture.txt 2>&1 | sort -u | head -20"))

print("\n=== TOTAL packets captured ===")
print(run("wc -l /tmp/udp_capture.txt"))

print("\n=== FS-1 logs ICE/RTP last 70s ===")
print(run("docker logs freeswitch-1 --since 70s 2>&1 | grep -iE 'ICE|STUN|DTLS|SRTP|RTP setup|setting|chosen|read fail|writing|reading|select.*media|m=audio|nominated|consent|cert verify|SSL|TLS handshake|fingerprint' | tail -40"))

print("\n=== FS-2 logs ICE/RTP last 70s ===")
print(run("docker logs freeswitch-2 --since 70s 2>&1 | grep -iE 'ICE|STUN|DTLS|SRTP|RTP setup|setting|chosen|read fail|writing|reading|select.*media|m=audio|nominated|consent|cert verify|SSL|TLS handshake|fingerprint' | tail -40"))

ssh.close()
