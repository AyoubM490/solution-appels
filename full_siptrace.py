#!/usr/bin/env python3
"""Active siptrace + persistant et live tail durant 60s."""
import sys, time
sys.stdout.reconfigure(encoding='utf-8')
import paramiko

HOST="187.127.86.27"; USER="root"; PASS="q6I?xU(xzWk(Q;nx"
ssh=paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST,22,USER,PASS,timeout=30)
def run(cmd):
    _,o,e=ssh.exec_command(cmd,get_pty=False); return (o.read()+e.read()).decode('utf-8','replace').strip()

# Activate verbose tracing
print("=== Activation siptrace + debug ===")
print(run("docker exec freeswitch-1 fs_cli -x 'sofia profile internal siptrace on' 2>&1"))
print(run("docker exec freeswitch-2 fs_cli -x 'sofia profile internal siptrace on' 2>&1"))
print(run("docker exec freeswitch-1 fs_cli -x 'sofia loglevel all 9' 2>&1"))
print(run("docker exec freeswitch-2 fs_cli -x 'sofia loglevel all 9' 2>&1"))
print(run("docker exec freeswitch-1 fs_cli -x 'console loglevel debug' 2>&1"))
print(run("docker exec freeswitch-2 fs_cli -x 'console loglevel debug' 2>&1"))

# Save current log offset
run("docker logs freeswitch-1 --tail 0 > /dev/null 2>&1")
run("docker logs freeswitch-2 --tail 0 > /dev/null 2>&1")

# Mark log
print("\n=== ATTENTION : Fais ton test MAINTENANT (60s) ***")
time.sleep(60)

# Dump logs
print("\n=== FS-1 SIP messages + SDP (60s) ===")
print(run(r"""docker logs freeswitch-1 --since 70s 2>&1 | grep -E 'send.*sip:|recv.*sip:|INVITE|^[a-z]=|c=IN|m=audio|a=fingerprint|a=ice|a=candidate|a=setup|a=crypto|Local SDP|Remote SDP|STUN|chose|setting' | head -100"""))

print("\n=== FS-2 SIP messages + SDP (60s) ===")
print(run(r"""docker logs freeswitch-2 --since 70s 2>&1 | grep -E 'send.*sip:|recv.*sip:|INVITE|^[a-z]=|c=IN|m=audio|a=fingerprint|a=ice|a=candidate|a=setup|a=crypto|Local SDP|Remote SDP|STUN|chose|setting' | head -100"""))

# Restore
run("docker exec freeswitch-1 fs_cli -x 'sofia profile internal siptrace off' > /dev/null 2>&1")
run("docker exec freeswitch-2 fs_cli -x 'sofia profile internal siptrace off' > /dev/null 2>&1")

ssh.close()
