#!/usr/bin/env python3
import sys
sys.stdout.reconfigure(encoding='utf-8')
import paramiko, json, time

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
    if show and r: print(r)
    return r

# Read current daemon.json
current = run("cat /etc/docker/daemon.json 2>/dev/null || echo '{}'", show=False)
config = json.loads(current)

# Add userland-proxy: false
config["userland-proxy"] = False

new_config = json.dumps(config, indent=2)
print("New daemon.json:")
print(new_config)

# Write it
run(f"echo '{new_config}' > /etc/docker/daemon.json")
print("\nVerify:")
run("cat /etc/docker/daemon.json")

print("\nRestarting Docker daemon (will briefly stop all containers)...")
run("systemctl restart docker", show=False)
time.sleep(5)

print("Waiting for Docker to be ready...")
for i in range(30):
    r = run("docker info 2>/dev/null | head -1", show=False)
    if 'Client' in r or 'Server' in r:
        break
    time.sleep(2)

print("Starting all containers...")
run(f"cd {REMOTE_DIR} && docker compose up -d 2>&1 | tail -20")

time.sleep(15)

print("\nVerify docker-proxy NOT running on RTP ports:")
r = run("ss -ulnp | grep '20070' 2>/dev/null || echo 'no process on 20070'")

print("\nVerify iptables DNAT for port 20070:")
run("iptables -t nat -L DOCKER -n | grep '20070'")

print("\nAll containers status:")
run(f"cd {REMOTE_DIR} && docker compose ps --format 'table {{{{.Name}}}}\\t{{{{.Status}}}}' 2>&1")

ssh.close()
print("\nDone. Hard-reload and test the call again.")
