#!/usr/bin/env python3
"""Capture bidirectionnelle avec bon filtre."""
import sys
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

run("pkill -9 tcpdump 2>/dev/null; sleep 1")
run("rm -f /tmp/live2.pcap")

# Filter capture both directions on the RTP/ICE port range (SRC or DST)
print("=== tcpdump 240s avec filtre bidirectionnel ===")
run("nohup timeout 240 tcpdump -i any -n -w /tmp/live2.pcap '(udp src portrange 20000-20300) or (udp dst portrange 20000-20300)' > /dev/null 2>&1 &")
print("OK, fais ton test maintenant (4 min).")

ssh.close()
