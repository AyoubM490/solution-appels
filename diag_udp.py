#!/usr/bin/env python3
import sys
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST = "187.127.86.27"
USER = "root"
PASS = "q6I?xU(xzWk(Q;nx"

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, 22, USER, PASS, timeout=30)

def run(cmd):
    _, o, e = ssh.exec_command(cmd, get_pty=False)
    return (o.read() + e.read()).decode('utf-8', 'replace').strip()

print("=== DNAT rules for FS-1 (20000-20100) ===")
print(run("iptables -t nat -L DOCKER -n | grep '200[0-9][0-9]' | head -10"))

print("\n=== FS-1 container IP ===")
print(run("docker inspect freeswitch-1 --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}'"))

print("\n=== FS-2 container IP ===")
print(run("docker inspect freeswitch-2 --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}'"))

print("\n=== UDP test: send packet to 127.0.0.1:20070, check FS-1 receives it ===")
# Start tcpdump on FS-1 for 3s, then send UDP, see if captured
run("docker exec freeswitch-1 sh -c 'timeout 3 tcpdump -i any -c 5 udp port 20070 2>/dev/null &'")
import time; time.sleep(0.5)
run("echo test | socat - UDP:127.0.0.1:20070 2>/dev/null || python3 -c \"import socket; s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.sendto(b'STUN_TEST', ('127.0.0.1', 20070))\"")
time.sleep(3)
result = run("docker exec freeswitch-1 sh -c 'tcpdump -i any -c 1 udp port 20070 -l 2>/dev/null' 2>/dev/null || echo 'tcpdump not available'")
print(result)

print("\n=== Docker daemon userland-proxy setting ===")
print(run("cat /etc/docker/daemon.json 2>/dev/null || echo 'no daemon.json'"))
print(run("dockerd --version 2>/dev/null; docker info 2>/dev/null | grep -i 'userland\\|proxy\\|iptables'"))

print("\n=== Test UDP reachability: socat UDP listen on FS-1's mapped port ===")
# Alternative: just verify docker-proxy is listening on the right ports for FS-1
print(run("ss -ulnp | grep -E '200[0-6][0-9]|200[0-9][0-9]' | head -5"))
print(run("ss -ulnp | grep '20070'"))

ssh.close()
