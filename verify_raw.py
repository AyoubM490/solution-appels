#!/usr/bin/env python3
import sys
sys.stdout.reconfigure(encoding='utf-8')
import paramiko
HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

print("=== Kamailio - dernières 60 lignes script ===")
print(run("docker logs calls-kamailio --tail 300 2>&1 | grep '<script>' | tail -60"))

print("\n=== Kamailio - dernières erreurs/warnings ===")
print(run("docker logs calls-kamailio --tail 300 2>&1 | grep -iE 'ERROR|WARNING' | grep -vE 'fix_hostname|outbound|sctp|tm.*Module not init|sl.*could not bind' | tail -30"))

print("\n=== Users in DB ===")
print(run("docker exec calls-db psql -U calls -d calls -c 'SELECT id, extension, display_name FROM users ORDER BY id;'"))

print("\n=== Dispatcher entries ===")
print(run("docker exec calls-db psql -U calls -d calls -c 'SELECT setid, destination, flags, priority FROM dispatcher;'"))

ssh.close()
