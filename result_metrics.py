"""Read only optional Ookla metrics for an already selected Tracker result."""
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import re
import stat


def trusted_listener():
    # The system Docker proxy listens on 127.0.0.1:8765 as root.
    with Path("/proc/net/tcp").open() as sockets:
        for line in sockets:
            fields = line.split()
            if len(fields) >= 8 and fields[1] == "0100007F:223D" and fields[3] == "0A":
                return fields[7] == "0"
    return False


def _get(path, endpoint, limit):
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) != 0o600 or not 1 <= info.st_size <= 512):
        return {}
    conn = HTTPConnection("127.0.0.1", 8765, timeout=3)
    try:
        conn.connect()
        if not trusted_listener():
            return {}
        token = path.read_text().strip()
        if not re.fullmatch(r"[0-9]+[|][A-Za-z0-9_-]+", token):
            return {}
        conn.request("GET", endpoint,
                     headers={"Accept": "application/json", "Authorization": "Bearer " + token})
        response = conn.getresponse()
        if response.status != 200:
            return {}
        raw = response.read(limit + 1)
        if len(raw) > limit:
            return {}
        return json.loads(raw)
    finally:
        conn.close()


def page(directory, number):
    endpoint = f"/api/v1/results?sort=-created_at&page[size]=100&page[number]={number}"
    return _get(directory / "results.token", endpoint, 1024 * 1024)


def details(path, identity):
    payload = _get(path, f"/api/v1/results/{identity}", 65536)
    if not payload:
        return {}
    result = payload["data"]
    if type(result["id"]) is not int or result["id"] != identity:
        return {}
    data = result["data"]
    ping = data.get("ping")
    return {"jitter": ping.get("jitter") if isinstance(ping, dict) else None,
            "packetLoss": data.get("packetLoss")}


def enrich(row, directory):
    identity = row.get("id")
    if row.get("failed") is not False or type(identity) is not int or identity <= 0:
        return row
    try:
        values = details(directory / "results.token", identity)
    except (OSError, HTTPException, ValueError, TypeError, KeyError, AttributeError, RecursionError):
        return row
    extra = {}
    for key, limit in (("jitter", 1e9), ("packetLoss", 100)):
        value = values.get(key)
        if type(value) in (float, int) and 0 <= value <= limit:
            extra[key] = value
    return row | extra
