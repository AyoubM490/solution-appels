#!/usr/bin/env python3
"""Déploie la correction Kamailio (WebSocket alias) sur le serveur"""
import sys
sys.stdout.reconfigure(encoding='utf-8')
import paramiko, time

HOST = "187.127.86.27"
USER = "root"
PASS = "q6I?xU(xzWk(Q;nx"
REMOTE_DIR = "/opt/solution-appels"
LOCAL_CFG = r"C:\Users\PC\solution-appels\kamailio\kamailio.cfg"

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, 22, USER, PASS, timeout=30)

def run(cmd, show=True):
    _, o, e = ssh.exec_command(cmd, get_pty=False)
    r = (o.read() + e.read()).decode('utf-8', 'replace').strip()
    if show and r:
        print(r)
    return r

print("=== 1. Copie kamailio.cfg vers le serveur ===")
sftp = ssh.open_sftp()
sftp.put(LOCAL_CFG, f"{REMOTE_DIR}/kamailio/kamailio.cfg")
sftp.close()
print("OK")

print("\n=== 2. Vérification du fichier déposé ===")
run(f"grep -n 'set_contact_alias\\|handle_ruri_alias\\|use_path' {REMOTE_DIR}/kamailio/kamailio.cfg")

print("\n=== 3. Reconstruction et redémarrage du conteneur Kamailio ===")
run(f"cd {REMOTE_DIR} && docker compose up -d --build --no-deps kamailio 2>&1 | tail -15")

print("\n=== 4. Attente 8s pour démarrage ===")
time.sleep(8)

print("\n=== 5. Vérification Kamailio démarré ===")
print(run("docker logs calls-kamailio --tail 25 2>&1 | tail -15"))

print("\n=== 6. Vérification: configuration parsée OK ===")
err = run("docker logs calls-kamailio --tail 50 2>&1 | grep -iE 'error|fatal|parse' | head -10")
if err:
    print("[!] Erreurs détectées:")
    print(err)
else:
    print("Pas d'erreurs de parsing.")

print("\n=== 7. État final ===")
print(run("docker ps --filter name=calls-kamailio --format 'table {{.Names}}\\t{{.Status}}'"))

ssh.close()
print("\nFix déployé. Demande aux utilisateurs de se reconnecter (page refresh) puis teste un appel.")
