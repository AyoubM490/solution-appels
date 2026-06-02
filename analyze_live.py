#!/usr/bin/env python3
"""Analyse complète: pcap + logs FS-1 et FS-2 + SDP envoyés/reçus."""
import sys
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

print("=== Stats pcap ===")
print(run("ls -la /tmp/live.pcap"))
print(run("tcpdump -r /tmp/live.pcap 2>&1 | wc -l"))

print("\n=== Premiers 30 paquets ===")
print(run("tcpdump -r /tmp/live.pcap -nn 2>&1 | head -30"))

print("\n=== Paires src/dst uniques ===")
print(run("tcpdump -r /tmp/live.pcap -nn 2>&1 | awk '/IP/ {match($0, /[0-9]+\\.[0-9]+\\.[0-9]+\\.[0-9]+\\.[0-9]+ > [0-9]+\\.[0-9]+\\.[0-9]+\\.[0-9]+\\.[0-9]+/); print substr($0,RSTART,RLENGTH)}' | sort | uniq -c | sort -rn | head -30"))

print("\n=== FS-1 - dernier appel complet (offer/answer SDP + ICE) ===")
print(run("docker logs freeswitch-1 --since 5m 2>&1 | grep -E 'm=audio|a=candidate|a=ice-|a=setup|a=fingerprint|ICE chose|chose candidate|STUN|select.*pair|NO candidate|connect.*media|read.*0 bytes|sending.*INVITE|received.*OK|received.*200|negotiated' | tail -50"))

print("\n=== FS-2 - dernier appel complet ===")
print(run("docker logs freeswitch-2 --since 5m 2>&1 | grep -E 'm=audio|a=candidate|a=ice-|a=setup|a=fingerprint|ICE chose|chose candidate|STUN|select.*pair|NO candidate|connect.*media|read.*0 bytes|sending.*INVITE|received.*OK|received.*200|negotiated' | tail -50"))

print("\n=== Kamailio messages SIP du dernier appel ===")
print(run("docker logs calls-kamailio --since 5m 2>&1 | tail -40"))

# Restore log levels
run("docker exec freeswitch-1 fs_cli -x 'fsctl loglevel notice' 2>&1 > /dev/null")
run("docker exec freeswitch-2 fs_cli -x 'fsctl loglevel notice' 2>&1 > /dev/null")

ssh.close()
