#!/usr/bin/env python3
"""Capture détaillée d'un appel: signaling + RTP."""
import sys, time
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

print("Capture en cours. Lance l'appel + decroche + parle. Wait 60s.\n")
time.sleep(60)

print("\n=== FS-2 - signaling + media ===")
print(run("docker logs freeswitch-2 --since 90s 2>&1 | grep -iE 'INVITE|200 OK|ANSWER|ACK|HANGUP|cause|ICE|RTP setup|m=audio|c=IN|a=candidate|sendrecv|stun|DTLS|audio_thread|missed|writing|reading|SRTP|packet_received' | tail -50"))

print("\n=== FS-2 channels ===")
print(run("docker exec freeswitch-2 fs_cli -x 'show channels' 2>&1 | head -10"))

print("\n=== UDP packets on RTP port range (last 5s capture) ===")
print(run("timeout 3 tcpdump -i any -n 'udp portrange 20101-20200' -c 20 2>&1 | head -25"))

ssh.close()
