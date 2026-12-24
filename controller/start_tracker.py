"""Fixed operation for a root-owned systemd oneshot. No input from Telegram."""
from http.client import HTTPConnection, HTTPException
import re
import subprocess
import sys
import time


def docker(*args):
    return subprocess.run(
        ["/usr/bin/docker", "--host", "unix:///var/run/docker.sock", *args],
        capture_output=True, check=True, text=True, timeout=20,
        env={"PATH": "/usr/bin", "HOME": "/nonexistent"},
    ).stdout.strip()


def start():
    identity = docker("ps", "-aq", "--no-trunc",
                      "--filter", "label=com.docker.compose.project=lcc-speedtest",
                      "--filter", "label=com.docker.compose.service=tracker")
    if not re.fullmatch("[0-9a-f]{64}", identity):
        return False
    # Return only policy checks. Never print container environment values.
    template = ('{{.Config.Image}} {{.HostConfig.RestartPolicy.Name}} '
                '{{range .Config.Env}}{{if eq . "SPEEDTEST_SCHEDULE="}}manual{{end}}{{end}} '
                '{{range (index .HostConfig.PortBindings "80/tcp")}}{{.HostIp}}:{{.HostPort}}{{end}} '
                '{{.State.Running}}')
    policy = docker("inspect", "--type", "container", "--format", template, identity)
    expected = "lscr.io/linuxserver/speedtest-tracker:latest no manual 127.0.0.1:8765 "
    if policy == expected + "false":
        docker("start", identity)
    elif policy != expected + "true":
        return False
    for _ in range(30):
        conn = HTTPConnection("127.0.0.1", 8765, timeout=1)
        try:
            conn.request("GET", "/api/healthcheck")
            if conn.getresponse().status == 200:
                return True
        except (OSError, HTTPException):
            pass
        finally:
            conn.close()
        time.sleep(1)
    return False


if __name__ == "__main__":
    try:
        sys.exit(0 if start() else 1)
    except (OSError, subprocess.SubprocessError, ValueError):
        sys.exit(1)
