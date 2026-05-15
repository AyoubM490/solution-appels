#!/usr/bin/env python3
"""Capture détaillée d'un appel complet avec audio: logs FS + tcpdump RTP."""
import sys, time
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

# Launch tcpdump in background to capture RTP for 60s
print("Lancement tcpdump 60s pour capturer RTP/ICE-STUN sur ports 20101-20200...")
run("rm -f /tmp/rtp_capture.txt; timeout 60 tcpdump -i any -n 'udp portrange 20101-20200' -ttt -c 200 > /tmp/rtp_capture.txt 2>&1 &")

print("\n*** Lance maintenant un appel COMPLET (Appeler + Accepter + Parle 10s + Raccroche) ***")
print("Attente 55s...")
time.sleep(55)

print("\n=== RTP packets captured ===")
print(run("cat /tmp/rtp_capture.txt 2>&1 | head -50"))

print("\n=== Total UDP packets received ===")
print(run("wc -l /tmp/rtp_capture.txt"))

print("\n=== FreeSWITCH ICE / DTLS / RTP messages ===")
print(run("docker logs freeswitch-2 --since 90s 2>&1 | grep -iE 'ICE|DTLS|SRTP|select.*path|chosen|nominated|stun|consent|fingerprint|cert|connection.*reset|read failed|writing|reading|m=audio|RTP[^_]*setup|audio_thread' | tail -30"))
print("\n--- FS-1 ---")
print(run("docker logs freeswitch-1 --since 90s 2>&1 | grep -iE 'ICE|DTLS|SRTP|select.*path|chosen|nominated|stun|consent|fingerprint|cert|connection.*reset|read failed|writing|reading|m=audio|RTP[^_]*setup|audio_thread' | tail -30"))

print("\n=== FreeSWITCH active channels ===")
print(run("docker exec freeswitch-2 fs_cli -x 'show channels' 2>&1"))

print("\n=== iptables NAT rules for RTP range (sample) ===")
print(run("iptables -t nat -L DOCKER -n 2>&1 | grep -E '201[0-9][0-9]|2010[0-9]' | head -10"))

print("\n=== Test UDP from EXTERIEUR vers serveur sur RTP port (sample) ===")
print(run("ss -ulnp 2>&1 | grep '20166\\|20178\\|20150' | head -5"))

ssh.close()
