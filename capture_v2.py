#!/usr/bin/env python3
"""Capture v2 — tous les ports UDP haute plage, sur toutes interfaces, et logs FS verbose."""
import sys, time
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

# Activer le debug RTP+STUN dans FS-1 et FS-2 le temps du test
print("=== Activation debug RTP dans FS ===")
print(run("docker exec freeswitch-1 fs_cli -x 'fsctl loglevel debug' 2>&1"))
print(run("docker exec freeswitch-1 fs_cli -x 'sofia loglevel siptrace 1' 2>&1"))
print(run("docker exec freeswitch-2 fs_cli -x 'fsctl loglevel debug' 2>&1"))

# tcpdump avec capture de paquets sur ALL interfaces
print("\n=== Lancement tcpdump sur ALL interfaces, UDP ports > 10000 ===")
run("rm -f /tmp/cap2.pcap /tmp/cap2.txt")
run("(timeout 50 tcpdump -i any -n -w /tmp/cap2.pcap 'udp and (portrange 20000-20300 or portrange 30000-65535)' > /tmp/cap2.txt 2>&1) &")
time.sleep(1)

# Aussi capture en mode lisible
run("(timeout 50 tcpdump -i any -n 'udp portrange 20000-20300' -ttt > /tmp/cap2_rtp.txt 2>&1) &")
time.sleep(1)

print("\n*** APPELLE + DECROCHE + PARLE 10s ***")
print("Fenetre 47s — vas-y maintenant.")
time.sleep(47)

print("\n=== Stats capture ===")
print(run("tcpdump -r /tmp/cap2.pcap 2>&1 | wc -l"))
print(run("ls -la /tmp/cap2*"))

print("\n=== RTP-range packets ===")
print(run("cat /tmp/cap2_rtp.txt | grep -E '^00:00:' | head -20"))

print("\n=== Channels actifs sur FS-1 ===")
print(run("docker exec freeswitch-1 fs_cli -x 'show channels' 2>&1 | head -10"))

print("\n=== Kamailio logs last 70s ===")
print(run("docker logs calls-kamailio --since 70s 2>&1 | grep -E 'INVITE|REGISTER|200|ACK|BYE|error' | tail -30"))

print("\n=== FS-1 logs filtrés (last 70s) ===")
print(run("docker logs freeswitch-1 --since 70s 2>&1 | grep -iE 'INVITE|hangup|answer|media|rtp|ice|stun|dtls|select|setup|fingerprint|SRTP|connect|m=audio|ssrc|chan_state' | tail -60"))

# Désactiver debug
run("docker exec freeswitch-1 fs_cli -x 'fsctl loglevel notice' 2>&1")
run("docker exec freeswitch-2 fs_cli -x 'fsctl loglevel notice' 2>&1")

ssh.close()
