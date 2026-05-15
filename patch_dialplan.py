#!/usr/bin/env python3
"""Ajoute bridge_early_media et rtp_secure_media=optional + pre_answer."""
import sys, time
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()
def run_stdin(cmd, stdin_data):
    stdin, stdout, stderr = ssh.exec_command(cmd)
    stdin.write(stdin_data); stdin.channel.shutdown_write()
    return (stdout.read() + stderr.read()).decode('utf-8','replace').strip()

DP = "/opt/solution-appels/freeswitch/conf/dialplan/default.xml"

NEW_DP = """<include>
  <context name="default">
    <extension name="local-users">
      <condition field="destination_number" expression="^\\d{4,6}$">
        <!-- WebRTC compatibility: les browsers ne supportent que DTLS-SRTP.
             rtp_secure_media=optional => offre DTLS-SRTP en priorite.
             media_webrtc=true => SDP en RTP/SAVPF + a=fingerprint + ICE. -->
        <action application="set" data="rtp_secure_media=optional"/>
        <action application="export" data="nolocal:rtp_secure_media=optional"/>
        <action application="set" data="media_webrtc=true"/>
        <action application="export" data="nolocal:media_webrtc=true"/>

        <!-- bridge_early_media=true: FS commence le media bridge des l'envoi du
             183 Session Progress, ce qui permet aux 2 navigateurs de demarrer
             ICE/DTLS sans attendre le 200 OK final. Indispensable pour casser
             le deadlock ICE entre 2 clients WebRTC. -->
        <action application="set" data="bridge_early_media=true"/>
        <action application="set" data="instant_ringback=true"/>
        <action application="set" data="ignore_early_media=false"/>

        <action application="set" data="record_stereo=true"/>
        <action application="set" data="rec_file=$${recordings_dir}/${strftime(%Y-%m-%d)}/${caller_id_number}_to_${destination_number}_${uuid}.wav"/>
        <action application="set" data="execute_on_answer=record_session ${rec_file}"/>

        <action application="bridge" data="sofia/internal/sip:${destination_number}@kamailio:5080;transport=tcp"/>
      </condition>
    </extension>
  </context>
</include>
"""

print("=== Backup et ecriture du dialplan ===")
run(f"cp {DP} {DP}.bak.$(date +%s)")
run_stdin(f"cat > {DP}", NEW_DP)

print(run(f"cat {DP}"))

# Copy to containers
print("\n=== Copy to containers ===")
run(f"docker cp {DP} freeswitch-1:/etc/freeswitch/dialplan/default.xml")
run(f"docker cp {DP} freeswitch-2:/etc/freeswitch/dialplan/default.xml")

# Reload dialplan
print("\n=== Reload dialplan ===")
print(run("docker exec freeswitch-1 fs_cli -x 'reloadxml' 2>&1"))
print(run("docker exec freeswitch-2 fs_cli -x 'reloadxml' 2>&1"))

# Verify
print("\n=== Verif dialplan dans conteneurs ===")
print(run("docker exec freeswitch-1 cat /etc/freeswitch/dialplan/default.xml | head -20"))

ssh.close()
