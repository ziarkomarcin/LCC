"""Local operator CLI for the isolated LCC Speedtest Tracker Compose project."""
import argparse
import base64
import getpass
import json
import os
from pathlib import Path
import secrets
import stat
import subprocess
import sys
import tempfile
import warnings

TEMPLATE = Path(__file__).resolve().parent / "speedtest" / "compose.json"
CONFIG = Path.home() / ".config" / "lcc" / "tracker.env"
SCHEDULES = {"manual": "", "30": "*/30 * * * *", "60": "0 * * * *"}
PROJECT = "lcc-speedtest"


def initialize(path):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.exists():
        raise ValueError("Tracker configuration already exists")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        password = getpass.getpass("New local dashboard password (16+ characters): ")
        if not (16 <= len(password) <= 100 and password.isascii()
                and password.isprintable() and "'" not in password
                and password == password.strip()):
            raise ValueError("Use 16-100 printable ASCII characters without single quotes or outer spaces")
        if password != getpass.getpass("Repeat password: "):
            raise ValueError("Passwords differ")
    key = base64.b64encode(secrets.token_bytes(32)).decode("ascii")
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as f:
        f.write(f"APP_KEY=base64:{key}\nADMIN_EMAIL=admin@example.com\nADMIN_PASSWORD='{password}'\n")


def compose(action, path):
    config = json.loads(TEMPLATE.read_text())
    service = config["services"]["tracker"]
    service["environment"].update(PUID=str(os.getuid()), PGID=str(os.getgid()),
                                  SPEEDTEST_SCHEDULE=SCHEDULES.get(action, ""))
    if action in SCHEDULES:
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                or stat.S_IMODE(info.st_mode) != 0o600):
            raise ValueError("Unsafe tracker configuration, expected owner-only mode 0600")
        service["env_file"] = [str(path)]
        operation = ["up", "-d", "--pull", "missing", "tracker"]
    else:
        operation = {"stop": ["stop", "tracker"], "status": ["ps", "-a", "tracker"]}[action]
    command = ["sudo", "/usr/bin/docker", "--host", "unix:///var/run/docker.sock",
               "compose", "--env-file", "/dev/null", "-p", PROJECT, "-f", "-", *operation]
    code = subprocess.run(command, input=json.dumps(config), text=True, cwd="/").returncode
    if code == 0 and action != "status":
        record_mode(path.parent, action)
    return code


def record_mode(directory, mode):
    if mode not in (*SCHEDULES, "stop"):
        raise ValueError("Invalid mode")
    with tempfile.NamedTemporaryFile(mode="w", dir=directory, delete=False) as f:
        f.write(mode)
    os.replace(f.name, directory / "speedtest.mode")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["init", "on", *SCHEDULES, "status", "stop"])
    action = parser.parse_args().action
    if action == "on":
        action = "60"
    if os.getuid() == 0:
        parser.error("Run as a normal user")
    if action == "init":
        initialize(CONFIG)
        print("Tracker configuration created. No container started.")
        return 0
    if subprocess.run(["systemctl", "is-active", "--quiet", "docker.service"]).returncode:
        sys.exit("Docker Engine is inactive or inaccessible. No Docker request sent.")
    return compose(action, CONFIG)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, EOFError, getpass.GetPassWarning, ValueError) as error:
        sys.exit(str(error) if isinstance(error, ValueError) else
                 "Check the local terminal, tracker configuration and Docker installation.")
