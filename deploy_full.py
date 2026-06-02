#!/usr/bin/env python3
"""Déploie docker-compose.yml + kamailio.cfg, restart web + kamailio."""
import sys
sys.stdout.reconfigure(encoding='utf-8')
import paramiko, time

HOST = "187.127.86.27"
USER = "root"
PASS = "q6I?xU(xzWk(Q;nx"
REMOTE_DIR = "/opt/solution-appels"

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, 22, USER, PASS, timeout=30)

def run(cmd, show=True):
    _, o, e = ssh.exec_command(cmd, get_pty=False)
    r = (o.read() + e.read()).decode('utf-8', 'replace').strip()
    if show and r:
        print(r)
    return r

print("=== 1. Upload docker-compose.yml + kamailio.cfg ===")
sftp = ssh.open_sftp()
sftp.put(r"C:\Users\PC\solution-appels\docker-compose.yml", f"{REMOTE_DIR}/docker-compose.yml")
sftp.put(r"C:\Users\PC\solution-appels\kamailio\kamailio.cfg", f"{REMOTE_DIR}/kamailio/kamailio.cfg")
sftp.close()
print("OK")

print("\n=== 2. Restart web service (SIP_SERVER changed) ===")
run(f"cd {REMOTE_DIR} && docker compose up -d web 2>&1 | tail -10")

print("\n=== 3. Ensure kamailio also up-to-date ===")
run(f"cd {REMOTE_DIR} && docker compose up -d --build kamailio 2>&1 | tail -10")

print("\n=== 4. Wait 10s ===")
time.sleep(10)

print("\n=== 5. State ===")
run(f"cd {REMOTE_DIR} && docker compose ps --format 'table {{{{.Name}}}}\\t{{{{.Status}}}}'")

print("\n=== 6. Vérification /config endpoint ===")
print(run("curl -sk https://127.0.0.1/config 2>&1 | head -3"))

ssh.close()
print("\nDéployé. Les utilisateurs doivent FORCE-RELOAD (Ctrl+Shift+R) pour récupérer la nouvelle config, puis tester un appel.")
