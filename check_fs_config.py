#!/usr/bin/env python3
"""Vérifie la config FS pour comprendre pourquoi pas de STUN response."""
import sys
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

print("=== Profile internal.xml FS-2 (config complète sans commentaires) ===")
print(run("docker exec freeswitch-2 grep -E '<param ' /etc/freeswitch/sip_profiles/internal.xml 2>&1"))

print("\n=== Modules chargés FS-2 ===")
print(run("docker exec freeswitch-2 fs_cli -x 'show modules' 2>&1 | grep -iE 'sofia|rtp|dtls|stun|spandsp|webrtc'"))

print("\n=== sofia status profile internal (FS-2 verbatim) ===")
print(run("docker exec freeswitch-2 fs_cli -x 'sofia status profile internal' 2>&1"))

print("\n=== Dialplan default extension ===")
print(run("docker exec freeswitch-2 cat /etc/freeswitch/dialplan/default.xml 2>&1 | head -80"))

print("\n=== Voyons sofia loglevel stun ===")
print(run("docker exec freeswitch-2 fs_cli -x 'sofia loglevel stun 9' 2>&1"))

ssh.close()
