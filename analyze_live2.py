#!/usr/bin/env python3
"""Analyse capture bidirectionnelle."""
import sys
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

print("=== Stats pcap ===")
print(run("ls -la /tmp/live2.pcap"))
print(run("tcpdump -r /tmp/live2.pcap 2>&1 | wc -l"))

print("\n=== Paires src.port > dst.port avec compteur ===")
print(run(r"""tcpdump -r /tmp/live2.pcap -nn 2>&1 | grep -oE '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+ > [0-9]+\.[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' | sort | uniq -c | sort -rn | head -25"""))

print("\n=== 30 premiers paquets ===")
print(run("tcpdump -r /tmp/live2.pcap -nn 2>&1 | head -30"))

print("\n=== Reponses FS vers browser (depuis 172.18.0.x ou 187.127.86.27 sur port 20XXX) ===")
print(run(r"""tcpdump -r /tmp/live2.pcap -nn 2>&1 | grep -E '(172\.18\.0\.[23]|187\.127\.86\.27)\.200[0-9][0-9]' | grep -E '> [0-9]+\.[0-9]+\.[0-9]+\.[0-9]+\.(5[0-9]{3}|[6-9][0-9]{3,4})' | head -20"""))

print("\n=== Sortie de FS (port src dans range 20000-20300) ===")
print(run("tcpdump -r /tmp/live2.pcap -nn 2>&1 | awk '/IP/' | grep -E '172\\.18\\.|187\\.127\\.86\\.27' | grep -E '> 41\\.|> 192\\.168\\.|> 1[0-9]\\.|> 172\\.' | head -10"))

print("\n=== FS-1 logs last 5min ===")
print(run("docker logs freeswitch-1 --since 5m 2>&1 | grep -iE 'ICE|STUN|DTLS|SRTP|fingerprint|setup|SDP|recv_msg|hangup|chose|nominated|ANSWER|consent|read.*0 bytes|SSL' | tail -50"))

print("\n=== Sessions actives ===")
print(run("docker exec freeswitch-1 fs_cli -x 'show channels' 2>&1 | head -5"))

ssh.close()
