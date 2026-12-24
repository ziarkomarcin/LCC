"""Stop only the identified LCC container. Leave shared Docker running."""
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from start_tracker import docker


def system(*args):
    return subprocess.run(["/usr/bin/systemctl", "--system", "--no-pager", *args],
                          capture_output=True, check=True, text=True, timeout=100).stdout.strip()


def state(unit):
    return system("show", "-p", "ActiveState", "--value", unit)


def independent(engine):
    allowed = {"docker.service", "docker.socket"}
    for unit in allowed:
        deps = system("list-dependencies", "--reverse", "--plain", "--no-legend", unit)
        if not deps or not set(deps.split()) <= allowed:
            return False
    if engine and docker("info", "--format", "{{.Swarm.LocalNodeState}}") != "inactive":
        return False
    for line in Path("/proc/net/unix").read_text().splitlines():
        fields = line.split()
        if len(fields) >= 8 and fields[7] in ("/run/docker.sock", "/var/run/docker.sock"):
            if fields[5] != "01":
                return False
    return True


def target():
    identity = docker("ps", "-aq", "--no-trunc",
                      "--filter", "label=com.docker.compose.project=lcc-speedtest",
                      "--filter", "label=com.docker.compose.service=tracker")
    if not re.fullmatch("[0-9a-f]{64}", identity):
        raise ValueError("Missing or ambiguous target")
    policy = docker("inspect", "--type", "container", "--format",
                    "{{.Config.Image}} {{.HostConfig.RestartPolicy.Name}} {{.State.Status}}", identity)
    prefix = "lscr.io/linuxserver/speedtest-tracker:latest no "
    if policy not in (prefix + "running", prefix + "exited", prefix + "created"):
        raise ValueError("Unexpected container")
    return identity, policy == prefix + "running"


def stop():
    engine = state("docker.service")
    socket = state("docker.socket")
    if engine == socket == "inactive":
        return
    if engine == "inactive" and socket == "active":
        if independent(False) and state("docker.service") == "inactive":
            system("stop", "docker.socket")
        return
    if engine != "active" or socket != "active":
        raise ValueError("Unstable engine")
    identity, running = target()
    if running:
        docker("stop", "--timeout", "12", identity)
    if target() != (identity, False):
        raise ValueError("Stop not confirmed")
    # Keep the engine even for stopped third-party containers.
    if not independent(True):
        return
    if docker("ps", "-aq", "--no-trunc") != identity or docker("ps", "-q"):
        return
    system("stop", "docker.service", "docker.socket")


if __name__ == "__main__":
    try:
        stop()
    except (OSError, ValueError, subprocess.SubprocessError):
        sys.exit(1)
