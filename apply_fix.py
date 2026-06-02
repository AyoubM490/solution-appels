#!/usr/bin/env python3
"""Applique fix: rtp-secure-media mandatory -> optional. Puis rescan sofia."""
import sys, time
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

CFG = "/opt/solution-appels/freeswitch/conf/sip_profiles/internal.xml"

print("=== AVANT ===")
print(run(f"grep -n 'rtp-secure-media' {CFG} 2>&1"))

# Backup et modif: mandatory -> optional
run(f"cp {CFG} {CFG}.bak.$(date +%s)")
run(f"sed -i 's|<param name=\"rtp-secure-media\" value=\"mandatory\"/>|<param name=\"rtp-secure-media\" value=\"optional\"/>|g' {CFG}")

print("\n=== APRES ===")
print(run(f"grep -n 'rtp-secure-media' {CFG} 2>&1"))

# Vérifie aussi dans les conteneurs
print("\n=== Verif dans conteneurs ===")
print(run("docker exec freeswitch-1 grep -n 'rtp-secure-media' /etc/freeswitch/sip_profiles/internal.xml"))
print(run("docker exec freeswitch-2 grep -n 'rtp-secure-media' /etc/freeswitch/sip_profiles/internal.xml"))

# Rescan sofia profile (no restart needed normally)
print("\n=== Rescan profile internal FS-1 ===")
print(run("docker exec freeswitch-1 fs_cli -x 'sofia profile internal rescan reloadxml' 2>&1"))
print("\n=== Rescan profile internal FS-2 ===")
print(run("docker exec freeswitch-2 fs_cli -x 'sofia profile internal rescan reloadxml' 2>&1"))

# Verify the new value is active
time.sleep(2)
print("\n=== Verif statut ===")
print(run("docker exec freeswitch-1 fs_cli -x 'sofia status profile internal' 2>&1 | grep -iE 'secure|crypto'"))

ssh.close()
