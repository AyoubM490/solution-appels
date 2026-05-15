#!/usr/bin/env python3
"""Vérifie les bind-mounts des conteneurs FS."""
import sys
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

print("=== Mounts FS-1 ===")
print(run("docker inspect freeswitch-1 --format '{{ range .Mounts }}{{ .Source }} -> {{ .Destination }}{{ println }}{{ end }}'"))

print("\n=== Mounts FS-2 ===")
print(run("docker inspect freeswitch-2 --format '{{ range .Mounts }}{{ .Source }} -> {{ .Destination }}{{ println }}{{ end }}'"))

print("\n=== Docker-compose volumes ===")
print(run("grep -A20 'freeswitch-1:' /opt/solution-appels/docker-compose.yml | head -30"))
print("\n--- freeswitch-2 ---")
print(run("grep -A20 'freeswitch-2:' /opt/solution-appels/docker-compose.yml | head -30"))

print("\n=== Liste réelle dans /opt/solution-appels/freeswitch ===")
print(run("ls /opt/solution-appels/freeswitch/"))

# Copier le fichier patché dans le conteneur
print("\n=== Patch direct dans les conteneurs ===")
print(run("docker cp /opt/solution-appels/freeswitch/conf/sip_profiles/internal.xml freeswitch-1:/etc/freeswitch/sip_profiles/internal.xml 2>&1"))
print(run("docker cp /opt/solution-appels/freeswitch/conf/sip_profiles/internal.xml freeswitch-2:/etc/freeswitch/sip_profiles/internal.xml 2>&1"))

# Verify
print("\n=== Verif post copy ===")
print(run("docker exec freeswitch-1 grep 'rtp-secure-media' /etc/freeswitch/sip_profiles/internal.xml"))
print(run("docker exec freeswitch-2 grep 'rtp-secure-media' /etc/freeswitch/sip_profiles/internal.xml"))

# Reload
print("\n=== Reload sofia ===")
print(run("docker exec freeswitch-1 fs_cli -x 'reloadxml' 2>&1"))
print(run("docker exec freeswitch-1 fs_cli -x 'sofia profile internal restart' 2>&1"))
print(run("docker exec freeswitch-2 fs_cli -x 'reloadxml' 2>&1"))
print(run("docker exec freeswitch-2 fs_cli -x 'sofia profile internal restart' 2>&1"))

ssh.close()
