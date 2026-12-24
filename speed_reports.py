"""Opt-in local Speedtest Tracker notifications."""
from datetime import datetime
from http.client import HTTPConnection, HTTPException
import json
import math
import os
import tempfile
import time


def latest():
    # Direct loopback only. Never follow redirects or use environment proxies.
    conn = HTTPConnection("127.0.0.1", 8765, timeout=2)
    try:
        conn.request("GET", "/api/speedtest/latest", headers={"Accept": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            return None
        raw = response.read(16385)
        if len(raw) > 16384:
            return None
        return json.loads(raw)["data"]
    finally:
        conn.close()


def render(row):
    if type(row["id"]) is not int or row["id"] <= 0 or type(row["failed"]) is not bool:
        raise ValueError("Invalid result")
    stamp = datetime.fromisoformat(row["created_at"].replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("Missing timezone")
    lines = ["🌐 LCC · Speedtest", stamp.astimezone().strftime("%d.%m.%Y · %H:%M %Z")]
    if row["failed"]:
        lines.append("Pomiar nie powiódł się.")
    else:
        for key, label, unit in (("download", "📥 Pobieranie", "Mb/s"),
                                 ("upload", "📤 Wysyłanie", "Mb/s"),
                                 ("ping", "🏓 Ping", "ms")):
            value = row[key]
            if type(value) not in (int, float) or not 0 <= value <= 1e9 or not math.isfinite(value):
                raise ValueError("Invalid metric")
            lines.append(f"{label}  {value:.2f} {unit}".replace(".", ","))
    return f"{row['id']}:{stamp.isoformat()}", "\n".join(lines)


class SpeedReports:
    def __init__(self, reports):
        self.reports = reports
        self.next_check = 0

    def poll(self):
        now = time.monotonic()
        if now < self.next_check:
            return
        self.next_check = now + 55
        directory = self.reports.directory
        if not (directory / "speedtest.enabled").is_file():
            return
        try:
            row = latest()
            if row is None:
                return
            key, text = render(row)
            path = directory / "speedtest.last"
            if path.exists() and path.read_text() == key:
                return
            if not self.reports.load():
                return
            self.reports.report("speedtest", text)
            with tempfile.NamedTemporaryFile(mode="w", dir=directory, delete=False) as f:
                f.write(key)
            os.replace(f.name, path)
        except (OSError, HTTPException, ValueError, TypeError, KeyError, AttributeError,
                OverflowError, RecursionError):
            # Retry later without disclosing API responses or changing destinations.
            return
