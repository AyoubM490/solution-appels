import os
import re
import logging
from flask import Flask, Response
import docker

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
app = Flask(__name__)
docker_client = docker.from_env()

# "freeswitch-1:20000:20100,freeswitch-2:20101:20200"
INSTANCES = []
for entry in os.environ.get("FS_INSTANCES", "freeswitch-1:20000:20100,freeswitch-2:20101:20200").split(","):
    parts = entry.strip().split(":")
    if len(parts) == 3:
        INSTANCES.append({
            "name":      parts[0],
            "max_calls": (int(parts[2]) - int(parts[1]) + 1) // 2,
        })


def query_channels(name):
    try:
        c = docker_client.containers.get(name)
        if c.status != "running":
            return None
        result = c.exec_run(["fs_cli", "-x", "show channels count"], timeout=5)
        m = re.search(r"^(\d+)", result.output.decode("utf-8", errors="replace"), re.M)
        return int(m.group(1)) if m else 0
    except Exception as e:
        logging.warning("Cannot query %s: %s", name, e)
        return None


HELP = """\
# HELP freeswitch_up 1 if the FreeSWITCH instance is running, 0 otherwise
# TYPE freeswitch_up gauge
# HELP freeswitch_active_channels Number of active call channels on this instance
# TYPE freeswitch_active_channels gauge
# HELP freeswitch_max_channels Maximum channels allowed by the RTP port range
# TYPE freeswitch_max_channels gauge
# HELP freeswitch_capacity_pct Capacity used in percent (0-100)
# TYPE freeswitch_capacity_pct gauge
# HELP freeswitch_instances_up Total number of running FreeSWITCH instances
# TYPE freeswitch_instances_up gauge
# HELP freeswitch_total_active_channels Sum of active channels across all instances
# TYPE freeswitch_total_active_channels gauge
"""


@app.route("/metrics")
def metrics():
    lines = [HELP.strip()]
    instances_up = 0
    total_channels = 0

    for inst in INSTANCES:
        name     = inst["name"]
        max_c    = inst["max_calls"]
        channels = query_channels(name)
        up       = 0 if channels is None else 1
        channels = channels or 0

        instances_up   += up
        total_channels += channels
        pct = (channels * 100 // max_c) if max_c else 0

        lines.append(f'freeswitch_up{{instance="{name}"}} {up}')
        lines.append(f'freeswitch_active_channels{{instance="{name}"}} {channels}')
        lines.append(f'freeswitch_max_channels{{instance="{name}"}} {max_c}')
        lines.append(f'freeswitch_capacity_pct{{instance="{name}"}} {pct}')

    lines.append(f"freeswitch_instances_up {instances_up}")
    lines.append(f"freeswitch_total_active_channels {total_channels}")

    return Response("\n".join(lines) + "\n", mimetype="text/plain; version=0.0.4; charset=utf-8")


@app.route("/health")
def health():
    return "ok"


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=9101, threaded=True)
