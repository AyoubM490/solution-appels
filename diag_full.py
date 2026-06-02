#!/usr/bin/env python3
"""Diagnostic complet - pourquoi les appels n'arrivent pas"""
import sys
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST = "187.127.86.27"
USER = "root"
PASS = "q6I?xU(xzWk(Q;nx"

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, 22, USER, PASS, timeout=30)

def run(cmd):
    _, o, e = ssh.exec_command(cmd, get_pty=False)
    return (o.read() + e.read()).decode('utf-8', 'replace').strip()

def section(title):
    print(f"\n{'='*70}\n{title}\n{'='*70}")

section("1. CONTENEURS - ÉTAT ACTUEL")
print(run("cd /opt/solution-appels && docker compose ps --format 'table {{.Name}}\\t{{.Status}}\\t{{.Ports}}' 2>&1"))

section("2. PORTS UDP/TCP exposés sur l'hôte")
print(run("ss -tlnp 2>/dev/null | grep -E '5080|5088|443|80|5066|3000|3001' | head -20"))
print("--- UDP ---")
print(run("ss -ulnp 2>/dev/null | grep -E '5080|5060|2000[0-9]' | head -20"))

section("3. KAMAILIO - écoute SIP")
print(run("docker logs calls-kamailio --tail 50 2>&1 | grep -iE 'listen|bind|error|fatal' | head -20"))

section("4. FREESWITCH-1 - statut sofia")
print(run("docker exec freeswitch-1 fs_cli -x 'sofia status' 2>&1 | head -20"))

section("5. FREESWITCH-1 - status profiles")
print(run("docker exec freeswitch-1 fs_cli -x 'sofia status profile internal' 2>&1 | head -30"))

section("6. KAMAILIO - dispatcher list")
print(run("docker exec calls-kamailio kamctl dispatcher list 2>&1 | head -20"))

section("7. KAMAILIO - LOGS récents (erreurs)")
print(run("docker logs calls-kamailio --tail 80 2>&1 | tail -50"))

section("8. NGINX - configuration WSS")
print(run("docker logs calls-nginx --tail 30 2>&1 | tail -20"))

section("9. USERS-SERVICE - santé")
print(run("docker logs calls-users --tail 30 2>&1 | tail -20"))

section("10. Logs FreeSWITCH-1 récents")
print(run("docker logs freeswitch-1 --tail 50 2>&1 | tail -30"))

section("11. Test connexion WSS depuis l'hôte")
print(run("curl -sk https://127.0.0.1/ws -H 'Connection: Upgrade' -H 'Upgrade: websocket' -H 'Sec-WebSocket-Version: 13' -H 'Sec-WebSocket-Key: x' --max-time 3 -o /dev/null -w 'HTTP_CODE: %{http_code}\\n'"))

section("12. utilisateurs (users-service)")
print(run("curl -s http://127.0.0.1:3001/users 2>&1 | head -5"))

section("13. Derniers REGISTER reçus par Kamailio")
print(run("docker logs calls-kamailio --since 10m 2>&1 | grep -iE 'REGISTER|INVITE|200 OK|407|401|404|503' | tail -30"))

section("14. Tentative d'INVITE récente sur FS")
print(run("docker logs freeswitch-1 --since 10m 2>&1 | grep -iE 'INVITE|sofia.*recv|CHANNEL_CREATE|HANGUP_CAUSE' | tail -20"))
print("--- FS-2 ---")
print(run("docker logs freeswitch-2 --since 10m 2>&1 | grep -iE 'INVITE|sofia.*recv|CHANNEL_CREATE|HANGUP_CAUSE' | tail -20"))

ssh.close()
