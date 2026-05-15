#!/usr/bin/env python3
"""Active sofia siptrace + capture appel et voir SDP."""
import sys, time
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

# Activate siptrace pour voir tous les SIP messages
print("=== Activation sofia siptrace ===")
print(run("docker exec freeswitch-1 fs_cli -x 'sofia global siptrace on' 2>&1"))
print(run("docker exec freeswitch-2 fs_cli -x 'sofia global siptrace on' 2>&1"))
print(run("docker exec freeswitch-1 fs_cli -x 'sofia profile internal siptrace on' 2>&1"))
print(run("docker exec freeswitch-2 fs_cli -x 'sofia profile internal siptrace on' 2>&1"))
print(run("docker exec freeswitch-1 fs_cli -x 'fsctl loglevel info' 2>&1"))
print(run("docker exec freeswitch-2 fs_cli -x 'fsctl loglevel info' 2>&1"))

# Reset logs
run("docker logs --tail 0 -f freeswitch-1 > /tmp/fs1.log 2>&1 &")
run("docker logs --tail 0 -f freeswitch-2 > /tmp/fs2.log 2>&1 &")

print("\n*** Fais un appel COURT (5s suffisent) MAINTENANT ***")
print("J'attends 35s")
time.sleep(35)

# Stop background log tail
run("pkill -9 -f 'docker logs' 2>/dev/null; sleep 1")

print("\n=== FS-1 - SDP envoyé/reçu ===")
print(run("cat /tmp/fs1.log 2>&1 | grep -E 'send.*sip:|recv.*sip:|m=audio|c=IN|a=fingerprint|a=setup|a=candidate|a=ice|a=crypto|a=rtpmap|^v=|^o=|^s=|^t=' | head -100"))

print("\n=== FS-2 - SDP envoyé/reçu ===")
print(run("cat /tmp/fs2.log 2>&1 | grep -E 'send.*sip:|recv.*sip:|m=audio|c=IN|a=fingerprint|a=setup|a=candidate|a=ice|a=crypto|a=rtpmap|^v=|^o=|^s=|^t=' | head -100"))

# Désactive siptrace
run("docker exec freeswitch-1 fs_cli -x 'sofia profile internal siptrace off' > /dev/null 2>&1")
run("docker exec freeswitch-2 fs_cli -x 'sofia profile internal siptrace off' > /dev/null 2>&1")

ssh.close()
