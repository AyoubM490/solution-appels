#!/usr/bin/env python3
"""Surveille en temps réel un appel: Kamailio + FreeSWITCH."""
import sys, threading, time
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST = "187.127.86.27"
USER = "root"
PASS = "q6I?xU(xzWk(Q;nx"

def stream(label, cmd):
    s = paramiko.SSHClient()
    s.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    s.connect(HOST, 22, USER, PASS, timeout=30)
    _, o, _ = s.exec_command(cmd, get_pty=True)
    for line in iter(o.readline, ""):
        if not line:
            break
        line = line.rstrip()
        if line:
            print(f"[{label}] {line}")

print("Surveillance en cours. Tente un appel maintenant. Ctrl+C pour arrêter.\n")

threads = [
    threading.Thread(target=stream, args=("KAM", "docker logs -f --tail 0 calls-kamailio 2>&1 | grep --line-buffered -iE 'INVITE|REGISTER|leg|relay|ERROR|WARNING|ws |WebSocket'"), daemon=True),
    threading.Thread(target=stream, args=("FS1", "docker logs -f --tail 0 freeswitch-1 2>&1 | grep --line-buffered -iE 'INVITE|HANGUP|Ring|recv|NO_USER|originate|CHANNEL_'"), daemon=True),
    threading.Thread(target=stream, args=("FS2", "docker logs -f --tail 0 freeswitch-2 2>&1 | grep --line-buffered -iE 'INVITE|HANGUP|Ring|recv|NO_USER|originate|CHANNEL_'"), daemon=True),
]
for t in threads:
    t.start()

try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    print("\nArrêt.")
