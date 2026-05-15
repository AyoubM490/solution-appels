#!/usr/bin/env python3
"""Fix: rtp-secure-media mandatory -> optional + redémarrage FS."""
import sys, time
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

print("=== AVANT - rtp-secure-media courant ===")
print(run("docker exec freeswitch-1 grep -n 'rtp-secure-media' /etc/freeswitch/sip_profiles/internal.xml 2>&1"))
print(run("docker exec freeswitch-2 grep -n 'rtp-secure-media' /etc/freeswitch/sip_profiles/internal.xml 2>&1"))

# Patch les fichiers internal.xml dans le repo bind-mount source
# Les conteneurs FS bind-mount /etc/freeswitch depuis /opt/calls-app/freeswitch-1 et freeswitch-2
print("\n=== Recherche fichiers internal.xml du repo (bind-mount) ===")
print(run("find /opt /root /home -name internal.xml -path '*sip_profiles*' 2>/dev/null"))

# Aussi essayer le mount source
print(run("docker inspect freeswitch-1 --format '{{ range .Mounts }}{{ .Source }} -> {{ .Destination }}\\n{{ end }}' 2>&1"))

ssh.close()
