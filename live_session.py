#!/usr/bin/env python3
"""Session live 5 min - tcpdump tourne en bg, et on tail les logs en direct."""
import sys, time
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

# Kill previous tcpdumps
run("pkill -9 tcpdump 2>/dev/null; sleep 1")
run("rm -f /tmp/live.pcap")

# Start long tcpdump
print("=== Lancement tcpdump 300s (5 min) ===")
run("nohup timeout 300 tcpdump -i any -n -w /tmp/live.pcap 'udp and dst portrange 20000-20300' > /dev/null 2>&1 &")

# Reset log levels to debug
run("docker exec freeswitch-1 fs_cli -x 'fsctl loglevel debug' 2>&1 > /dev/null")
run("docker exec freeswitch-2 fs_cli -x 'fsctl loglevel debug' 2>&1 > /dev/null")

print("OK tcpdump tourne 5 min en background. Fais ton test d'appel maintenant.")
print("Quand tu as fini (au pire 4 min), execute analyze_live.py")
ssh.close()
