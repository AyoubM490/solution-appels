#!/usr/bin/env python3
"""Rebuild Kamailio with outbound module + new cfg, restart."""
import sys, time
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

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

print("=== 1. Upload Dockerfile + kamailio.cfg ===")
sftp = ssh.open_sftp()
sftp.put(r"C:\Users\PC\solution-appels\kamailio\Dockerfile", f"{REMOTE_DIR}/kamailio/Dockerfile")
sftp.put(r"C:\Users\PC\solution-appels\kamailio\kamailio.cfg", f"{REMOTE_DIR}/kamailio/kamailio.cfg")
sftp.close()
print("OK")

print("\n=== 2. Rebuild Kamailio with outbound module (apt install) ===")
run(f"cd {REMOTE_DIR} && docker compose build --no-cache kamailio 2>&1 | tail -25")

print("\n=== 3. Recreate container ===")
run(f"cd {REMOTE_DIR} && docker compose up -d --no-deps kamailio 2>&1 | tail -10")

print("\n=== 4. Wait 10s ===")
time.sleep(10)

print("\n=== 5. Verify outbound module present ===")
print(run("docker exec calls-kamailio ls /usr/lib/x86_64-linux-gnu/kamailio/modules/ | grep -i outbound"))

print("\n=== 6. Logs ===")
print(run("docker logs calls-kamailio --tail 40 2>&1 | grep -vE 'probe_max|SO_|ip6|main\\(|TCP_USER|core/udp|sctp_core|fix_hostname'"))

print("\n=== 7. Errors? ===")
print(run("docker logs calls-kamailio --tail 60 2>&1 | grep -iE 'error|fatal|parse error' | head -10"))

print("\n=== 8. État ===")
print(run("docker ps --filter name=calls-kamailio --format 'table {{.Names}}\\t{{.Status}}'"))

ssh.close()
print("\nDéployé. Refais Ctrl+Shift+R + appel test.")
