#!/usr/bin/env python3
"""Active proxy_media: les 2 browsers font ICE/DTLS peer-to-peer, FS ne touche pas au media."""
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
        <!-- proxy_media=true => FS ne touche pas au RTP/ICE/DTLS du tout.
             Le SDP du caller est forwarde tel quel au callee et vice versa.
             Les 2 browsers font la negociation media en direct.
             C'est la solution la plus simple pour WebRTC ↔ WebRTC. -->
        <action application="set" data="proxy_media=true"/>
        <action application="set" data="bypass_media=false"/>
        <action application="export" data="nolocal:proxy_media=true"/>

        <!-- Pas de recording car FS ne voit pas le media en proxy_media -->
        <action application="bridge" data="sofia/internal/sip:${destination_number}@kamailio:5080;transport=tcp"/>
      </condition>
    </extension>
  </context>
</include>
"""

print("=== Backup et patch dialplan ===")
run(f"cp {DP} {DP}.bak.proxy.$(date +%s)")
run_stdin(f"cat > {DP}", NEW_DP)

print(run(f"cat {DP}"))

print("\n=== Copy to containers ===")
run(f"docker cp {DP} freeswitch-1:/etc/freeswitch/dialplan/default.xml")
run(f"docker cp {DP} freeswitch-2:/etc/freeswitch/dialplan/default.xml")

print("\n=== Reload dialplan ===")
print(run("docker exec freeswitch-1 fs_cli -x 'reloadxml' 2>&1"))
print(run("docker exec freeswitch-2 fs_cli -x 'reloadxml' 2>&1"))

print("\n=== Verif dialplan en place ===")
print(run("docker exec freeswitch-1 cat /etc/freeswitch/dialplan/default.xml"))

ssh.close()
