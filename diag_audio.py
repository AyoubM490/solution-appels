#!/usr/bin/env python3
"""Analyse complète audio/WebRTC: SDP, ICE, DTLS, RTP."""
import sys
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

print("=== 1. Sofia internal profile - paramètres WebRTC clés ===")
print(run("docker exec freeswitch-2 grep -E 'rtp-ip|ext-rtp-ip|local-network|apply-nat|stun|dtls|webrtc|enable-3pcc|inbound-late|rfc2833|wss|rtcp-audio-interval-msec|liberal-dtmf|nonce-ttl|aggressive-nat-detection|apply-inbound-acl|enable-rtcp' /etc/freeswitch/sip_profiles/internal.xml 2>&1"))

print("\n=== 2. Vars FreeSWITCH ===")
print(run("docker exec freeswitch-2 grep -E 'rtp_start_port|rtp_end_port|external_rtp_ip|external_sip_ip|internal_sip_ip|local_ip|domain|stun' /etc/freeswitch/vars.xml 2>&1"))

print("\n=== 3. Profil sofia status (RTP IPs résolus) ===")
print(run("docker exec freeswitch-2 fs_cli -x 'sofia status profile internal' 2>&1 | grep -iE 'RTP-IP|Ext-RTP|SIP-IP|Ext-SIP|Auto-NAT|TLS'"))

print("\n=== 4. Récent SDP complet d'un appel ===")
print(run("docker logs freeswitch-2 --since 5m 2>&1 | grep -E 'v=0|o=|s=|c=IN|m=audio|m=video|a=rtpmap|a=ice|a=candidate|a=setup|a=fingerprint|a=mid|a=rtcp|a=ssrc|a=msid|a=sendrecv|a=recvonly|a=sendonly|a=inactive|a=group' | tail -50"))

print("\n=== 5. ACL config ===")
print(run("docker exec freeswitch-2 cat /etc/freeswitch/autoload_configs/acl.conf.xml 2>&1 | head -30"))

ssh.close()
