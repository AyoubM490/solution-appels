#!/usr/bin/env python3
"""Démarre tcpdump 3 min en background — l'utilisateur fait l'appel quand prêt."""
import sys
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

# Kill any existing tcpdump
run("pkill -9 tcpdump 2>/dev/null; sleep 1")
run("rm -f /tmp/audio_full.pcap /tmp/audio_full.txt")

# Démarrer tcpdump 3 min : tous les ports UDP haute plage sur ALL interfaces
print("Lancement tcpdump 180s sur ALL interfaces (UDP haute plage + STUN)...")
run("nohup timeout 180 tcpdump -i any -n -w /tmp/audio_full.pcap 'udp and (portrange 20000-20300 or portrange 30000-65535)' > /tmp/tcpdump.log 2>&1 &")
print("OK - tcpdump tourne 3 minutes. Fais l'appel maintenant et accepte sur B.")
print("(Tu pourras parler 10s puis raccrocher; l'analyse se fera ensuite.)")

ssh.close()
