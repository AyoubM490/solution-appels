#!/usr/bin/env python3
"""Voir si FS génère maintenant des STUN sortants après le patch."""
import sys, time
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

# Reset SNAT counters
print("=== Reset compteurs iptables ===")
run("iptables -t nat -Z POSTROUTING 2>&1")
print(run("iptables -t nat -L POSTROUTING -n -v 2>&1 | grep 'spts:201' | head -3"))

# Lance tcpdump 90s
run("pkill -9 tcpdump 2>/dev/null; sleep 1")
run("rm -f /tmp/stun.pcap")
run("nohup timeout 90 tcpdump -i any -n -w /tmp/stun.pcap '(udp src portrange 20000-20300) or (udp dst portrange 20000-20300)' > /dev/null 2>&1 &")
print("\ntcpdump 90s lance + compteurs iptables RESET.")
print("*** Fais ton test maintenant et attends 30s ***")
time.sleep(80)

# Stats SNAT
print("\n=== SNAT counters apres test ===")
print(run("iptables -t nat -L POSTROUTING -n -v 2>&1 | grep 'spts:201' | head -3"))
print(run("iptables -t nat -L POSTROUTING -n -v 2>&1 | grep 'spts:200' | head -3"))

print("\n=== Paires capture ===")
print(run(r"""tcpdump -r /tmp/stun.pcap -nn 2>&1 | grep -oE '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+ > [0-9]+\.[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' | sort | uniq -c | sort -rn | head -10"""))

print("\n=== Total packets ===")
print(run("tcpdump -r /tmp/stun.pcap 2>&1 | wc -l"))

ssh.close()
