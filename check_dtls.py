#!/usr/bin/env python3
"""Vérifie certificats DTLS et capture pendant un appel avec debug max."""
import sys, time
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

print("=== Certificats DTLS FS-1 ===")
print(run("docker exec freeswitch-1 ls -la /etc/freeswitch/tls 2>&1"))
print("\n=== Certificats DTLS FS-2 ===")
print(run("docker exec freeswitch-2 ls -la /etc/freeswitch/tls 2>&1"))

print("\n=== Vérif que dtls-srtp.pem existe ===")
print(run("docker exec freeswitch-1 find / -name 'dtls-srtp.pem' 2>/dev/null"))
print(run("docker exec freeswitch-2 find / -name 'dtls-srtp.pem' 2>/dev/null"))

print("\n=== Verify SDP que FS envoie maintenant (a-t-il toujours a=fingerprint) ===")
print(run(r"docker logs freeswitch-1 --since 5m 2>&1 | grep -E 'a=fingerprint|a=setup|m=audio|a=crypto' | tail -10"))

print("\n=== Logs FS-1 du dernier appel - tout sur ICE/STUN ===")
# Pendant l'appel échoué (14:13:28 - 14:13:50)
print(run("docker logs freeswitch-1 --since 5m 2>&1 | grep -B1 -A1 -iE 'ICE|STUN|DTLS|SSL|cert|setup|fingerprint|opus|audio.*ip' | tail -60"))

print("\n=== Sofia debug est actif ? ===")
print(run("docker exec freeswitch-1 fs_cli -x 'sofia status profile internal' 2>&1 | grep -i debug"))

ssh.close()
