#!/usr/bin/env python3
"""Vérifie l'accessibilité UDP externe + état firewall."""
import sys, socket
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

print("=== 1. iptables FILTER chain rules (INPUT/FORWARD) ===")
print(run("iptables -L INPUT -n 2>&1 | head -25"))
print("---")
print(run("iptables -L FORWARD -n 2>&1 | head -25"))

print("\n=== 2. UFW/firewalld status ===")
print(run("ufw status 2>&1 || echo 'no ufw'"))
print(run("systemctl status firewalld --no-pager 2>&1 | head -5 || echo 'no firewalld'"))

print("\n=== 3. Docker daemon.json (userland-proxy) ===")
print(run("cat /etc/docker/daemon.json 2>&1"))

print("\n=== 4. dockerd userland-proxy actif ? ===")
print(run("docker info 2>&1 | grep -iE 'userland|iptables'"))

print("\n=== 5. ip route / ext IP ===")
print(run("ip addr show 2>&1 | grep -E 'inet ' | head -5"))
print(run("curl -s -m 3 ifconfig.me 2>&1"))

print("\n=== 6. Listen sur 1 port RTP de test ===")
# Spawn netcat udp listener on 20199 inside FS-2 container
run("docker exec -d freeswitch-2 sh -c 'nc -u -l -p 20199 > /tmp/udp_test.log 2>&1' &", )

# Test from outside (via this Windows machine) - we just verify the port is OPEN with nmap-style probe from hose
print("Test depuis l'hote (192.168.x ou IP publique) - via SSH client...")
print(run("nc -u -w 2 -z 127.0.0.1 20199 && echo 'OK local' || echo 'FAIL local'"))

ssh.close()

print("\n=== 7. Test UDP depuis cette machine Windows vers 187.127.86.27:20199 ===")
try:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(3)
    s.sendto(b"PING_TEST_FROM_WINDOWS", ("187.127.86.27", 20199))
    print("Packet UDP envoye OK")
    try:
        data, addr = s.recvfrom(1024)
        print(f"Reponse recue: {data} de {addr}")
    except socket.timeout:
        print("Pas de reponse (timeout 3s) - normal pour UDP one-way")
    s.close()
except Exception as e:
    print(f"Erreur: {e}")
