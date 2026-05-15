#!/usr/bin/env python3
"""Analyse post-fix - voir si SDES disparait, et où ça bloque."""
import sys, time
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

# Capture tcpdump tournant ? Vérifier
print("=== tcpdump tournant ? ===")
print(run("ps aux | grep tcpdump | grep -v grep | head -3"))

# Stats pcap si existe
print("\n=== pcap stats ===")
print(run("ls -la /tmp/live2.pcap 2>&1"))
print(run("tcpdump -r /tmp/live2.pcap 2>&1 | wc -l"))

# Lancer une nouvelle capture 60s
print("\n=== Nouvelle capture 60s ===")
run("pkill -9 tcpdump 2>/dev/null; sleep 1")
run("rm -f /tmp/post.pcap")
run("nohup timeout 60 tcpdump -i any -n -w /tmp/post.pcap '(udp src portrange 20000-20300) or (udp dst portrange 20000-20300)' > /dev/null 2>&1 &")
print("Capture 60s lancée. Fais un appel COURT maintenant.")

# Reset log level
run("docker exec freeswitch-1 fs_cli -x 'fsctl loglevel debug' > /dev/null 2>&1")
run("docker exec freeswitch-2 fs_cli -x 'fsctl loglevel debug' > /dev/null 2>&1")

print("\nAttente 55s...")
time.sleep(55)

# Stats
print("\n=== Paires capture ===")
print(run(r"""tcpdump -r /tmp/post.pcap -nn 2>&1 | grep -oE '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+ > [0-9]+\.[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' | sort | uniq -c | sort -rn | head -10"""))

print("\n=== Premier 30 paquets ===")
print(run("tcpdump -r /tmp/post.pcap -nn 2>&1 | head -30"))

# Logs - SDP envoyé par FS et reçu
print("\n=== FS-1 SDP envoyé (Local SDP) ===")
print(run(r"docker logs freeswitch-1 --since 2m 2>&1 | sed -n '/Local SDP:/,/^$/p' | head -40"))

print("\n=== FS-1 Remote SDP reçu ===")
print(run(r"docker logs freeswitch-1 --since 2m 2>&1 | sed -n '/Remote SDP:/,/^$/p' | head -40"))

print("\n=== FS-1 STUN/ICE messages ===")
print(run("docker logs freeswitch-1 --since 2m 2>&1 | grep -iE 'STUN|ICE.*chos|set.*ice|ANSWER|fingerprint|setup|connect|read.*0 bytes|abandon' | tail -30"))

print("\n=== FS-2 logs ===")
print(run("docker logs freeswitch-2 --since 2m 2>&1 | grep -iE 'INVITE|hangup|ANSWER|STUN|ICE|setup|fingerprint|m=audio' | tail -20"))

ssh.close()
