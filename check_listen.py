#!/usr/bin/env python3
"""Check FS listening ports + direct STUN test."""
import sys, socket, struct, secrets
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

print("=== Ports UDP ouverts dans FS-1 ===")
print(run("docker exec freeswitch-1 ss -ulnp 2>&1 | head -25"))

print("\n=== Ports UDP ouverts dans FS-2 ===")
print(run("docker exec freeswitch-2 ss -ulnp 2>&1 | head -25"))

print("\n=== Channels actifs ===")
print(run("docker exec freeswitch-1 fs_cli -x 'show channels' 2>&1"))
print(run("docker exec freeswitch-2 fs_cli -x 'show channels' 2>&1"))

print("\n=== Test STUN direct depuis Windows vers FS-1 port 20050 (libre) ===")
# Build STUN binding request
trans_id = secrets.token_bytes(12)
# STUN Header: type=BindingRequest(0x0001), length=0, magic, transid
stun_packet = struct.pack('>HHI', 0x0001, 0x0000, 0x2112A442) + trans_id

s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.settimeout(3)
target = ('187.127.86.27', 20050)
try:
    s.sendto(stun_packet, target)
    print(f"Sent STUN binding to {target}")
    try:
        data, addr = s.recvfrom(2048)
        print(f"REPONSE de {addr}: {data.hex()}")
        # parse response type
        rt = struct.unpack('>H', data[:2])[0]
        print(f"  Response type: 0x{rt:04x} ({'BindingResponse' if rt == 0x0101 else 'Other'})")
    except socket.timeout:
        print("Timeout 3s - aucune reponse")
except Exception as e:
    print(f"Erreur: {e}")
s.close()

print("\n=== Lancement de tcpdump dans FS-1 lui-meme pour voir le STUN arriver ===")
print(run("docker exec freeswitch-1 timeout 5 tcpdump -i any -nn 'udp port 20050' 2>&1 || echo 'tcpdump pas dispo dans container'"))

ssh.close()
