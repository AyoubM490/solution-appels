#!/usr/bin/env python3
"""Redémarrage complet des conteneurs FS + ajout candidate-acl."""
import sys, time
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

CFG = "/opt/solution-appels/freeswitch/conf/sip_profiles/internal.xml"

# Vérif courant
print("=== Config avant ===")
print(run(f"grep -E 'rtp-secure-media|candidate-acl|aggressive-nat' {CFG} 2>&1"))

# Ajouter candidate-acl="wan.auto" et désactiver aggressive-nat (peut interférer avec ICE)
# Aussi forcer rtp-secure-media=optional
print("\n=== Patch internal.xml ===")
# 1. Si candidate-acl absent, ajouter avant </settings>
run(f"""grep -q 'candidate-acl' {CFG} || sed -i '/<param name="apply-inbound-acl"/a\\    <param name="candidate-acl" value="wan.auto"/>' {CFG}""")

# 2. Désactiver aggressive-nat-detection (peut causer des problèmes WebRTC)
run(f"""sed -i 's|<param name="aggressive-nat-detection" value="true"/>|<param name="aggressive-nat-detection" value="false"/>|' {CFG}""")

print(run(f"grep -E 'rtp-secure-media|candidate-acl|aggressive-nat' {CFG} 2>&1"))

# Copier dans les conteneurs
print("\n=== Copy config vers conteneurs ===")
run(f"docker cp {CFG} freeswitch-1:/etc/freeswitch/sip_profiles/internal.xml")
run(f"docker cp {CFG} freeswitch-2:/etc/freeswitch/sip_profiles/internal.xml")
print(run("docker exec freeswitch-1 grep -E 'rtp-secure-media|candidate-acl|aggressive-nat' /etc/freeswitch/sip_profiles/internal.xml"))

# Restart full FS containers
print("\n=== Restart FS-1 et FS-2 ===")
print(run("docker restart freeswitch-1 freeswitch-2 2>&1"))

print("Attente que FS soit healthy (30s)...")
time.sleep(25)

print("\n=== Status containers ===")
print(run("docker ps --format '{{.Names}}\t{{.Status}}' | grep freeswitch"))

print("\n=== Profile internal status FS-2 (verif params) ===")
print(run("docker exec freeswitch-2 fs_cli -x 'sofia status profile internal' 2>&1 | head -30"))

ssh.close()
