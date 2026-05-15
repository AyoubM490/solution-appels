#!/usr/bin/env python3
"""Active debug ICE/RTP/DTLS sur les 2 FS et tail logs pendant un appel."""
import sys, time
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

# Activate debug
print("=== Activation debug ===")
print(run("docker exec freeswitch-1 fs_cli -x 'fsctl loglevel debug' 2>&1 | head -2"))
print(run("docker exec freeswitch-2 fs_cli -x 'fsctl loglevel debug' 2>&1 | head -2"))

# Reset logs window
run("docker logs --tail=0 freeswitch-1 2>&1")
run("docker logs --tail=0 freeswitch-2 2>&1")

# Start tcpdump 90s on ALL interfaces, no port filter — capture STUN packets fully
print("\n=== Lancement tcpdump 100s ===")
run("pkill -9 tcpdump 2>/dev/null; sleep 1")
run("rm -f /tmp/all.pcap")
run("(timeout 100 tcpdump -i any -n -w /tmp/all.pcap 'udp and (dst portrange 20000-20300 or src portrange 20000-20300)') &")

print("*** Fais l'appel + decroche + parle. Fenetre 90s. ***")
time.sleep(90)

# Check what we captured
print("\n=== Paquets captures (par paire src->dst) ===")
print(run("tcpdump -r /tmp/all.pcap -nn 2>&1 | awk '{print $3, $4, $5}' | sort | uniq -c | sort -rn | head -25"))

print("\n=== FS-1 logs ICE/DTLS / Send/Recv ===")
print(run("docker logs freeswitch-1 --since 100s 2>&1 | grep -iE 'ICE|STUN|DTLS|SRTP|fingerprint|setup|certificate|chosen|nominated|read.*0 bytes|read.*fail|send.*fail|opaque|recv|wrote|exchange' | tail -50"))

print("\n=== FS-2 logs ICE/DTLS / Send/Recv ===")
print(run("docker logs freeswitch-2 --since 100s 2>&1 | grep -iE 'ICE|STUN|DTLS|SRTP|fingerprint|setup|certificate|chosen|nominated|read.*0 bytes|read.*fail|send.*fail|opaque|recv|wrote|exchange' | tail -50"))

# Restore log level
run("docker exec freeswitch-1 fs_cli -x 'fsctl loglevel notice' 2>&1")
run("docker exec freeswitch-2 fs_cli -x 'fsctl loglevel notice' 2>&1")

ssh.close()
