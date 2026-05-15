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

print("=== FS-1 last call logs ===")
print(run("docker logs freeswitch-1 --since 10m 2>&1 | grep -iE 'stun|AUDIO RTP|m=audio|candidate.*host|port [0-9]{4,5}|delay|invite|ringing|ICE' | tail -30"))

print("\n=== FS-2 last call logs ===")
print(run("docker logs freeswitch-2 --since 10m 2>&1 | grep -iE 'stun|AUDIO RTP|m=audio|candidate.*host|port [0-9]{4,5}|invite|ringing|ICE' | tail -30"))

print("\n=== Which FS got the last call? ===")
print(run("docker logs calls-kamailio --since 10m 2>&1 | grep -iE 'INVITE|dispatch' | tail -10"))

print("\n=== sofia.conf.xml stun settings ===")
print(run("docker exec freeswitch-1 grep -iE 'stun' /etc/freeswitch/autoload_configs/sofia.conf.xml 2>/dev/null | head -10"))

ssh.close()
