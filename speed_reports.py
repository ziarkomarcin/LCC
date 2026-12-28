"""Opt-in local Speedtest Tracker notifications."""
from meters import bar
from datetime import datetime
from http.client import HTTPConnection, HTTPException
from html import escape
import json
import math
import os
import tempfile
import time
from zoneinfo import ZoneInfo
from intervals import timer
from result_metrics import enrich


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
    lines = ["🌐 <b>LCC · Speedtest</b>", stamp.astimezone().strftime("%d.%m.%Y · %H:%M")]
    if type(row.get("scheduled")) is bool:
        lines[1] += " · " + ("automatyczny" if row["scheduled"] else "ręczny")
    lines.append("")
    if row["failed"]:
        lines.append("Pomiar nie powiódł się.")
    else:
        for key, label, unit in (
            ("ping", "Opóźnienie | <b>Ping:</b>", "ms"),
            ("jitter", "Zmienność | <b>Jitter:</b>", "ms"),
            ("download", "Pobieranie | <b>Download:</b>", "Mbps"),
            ("upload", "Wysyłanie | <b>Upload:</b>", "Mbps"),
            ("packetLoss", "Utrata pakietów | <b>Packet loss:</b>", "%"),
        ):
            value = row.get(key)
            if value is None and key in ("jitter", "packetLoss"):
                lines.append(f"{label} brak danych")
                continue
            limit = 100 if key == "packetLoss" else 1e9
            if type(value) not in (int, float) or not 0 <= value <= limit or not math.isfinite(value):
                raise ValueError("Invalid metric")
            precision = 3 if key in ("jitter", "packetLoss") else 2
            number = f"{value:.{precision}f}".rstrip("0").rstrip(".")
            if value > 0 and number == "0":
                number = "&lt;0.001" if precision == 3 else "&lt;0.01"
            lines.append(f"{label} {number} {unit}" + (bar(value) if key == "packetLoss" else ""))

        server = row.get("server_name")
        if not isinstance(server, str) or not server.isprintable() or not 1 <= len(server.strip()) <= 100:
            server = "brak danych"
        lines.extend(["", f"Serwer | <b>Server:</b> {escape(server.strip())}"])
    return f"{row['id']}:{stamp.isoformat()}", "\n".join(lines)


def schedule(directory, now=None):
    if timer.period:
        elapsed = timer.period - (timer.due - time.time())
        return timer.describe() + "\nUpłynęło w cyklu" + bar(max(0, elapsed), timer.period)
    try:
        mode = (directory / "speedtest.mode").read_text().strip()
    except OSError:
        mode = ""
    if mode == "manual":
        return "⏸ Kolejny test: brak · tryb ręczny"
    if mode == "stop":
        return "⏹ Tracker zatrzymany"
    if mode not in ("30", "60"):
        return "🕒 Harmonogram nieznany"
    seconds = int(mode) * 60
    current = time.time() if now is None else now
    boundary = (int(current) // seconds + 1) * seconds
    stamp = datetime.fromtimestamp(boundary, ZoneInfo("Europe/Warsaw"))
    return f"🕒 Następny planowany test: {stamp:%d.%m · %H:%M %Z}"


def deliver(reports, row):
    row = enrich(row, reports.directory)
    body = render(row)[1] + "\n\n" + schedule(reports.directory)
    if not reports.load():
        raise ValueError("Topics disabled")
    reports.report("speedtest", body, html=True)


class SpeedReports:
    def __init__(self, reports):
        self.reports = reports
        self.next_check = 0

    def poll(self):
        timer.tick(self.reports)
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
            key, _ = render(row)
            path = directory / "speedtest.last"
            if path.exists() and path.read_text() == key:
                return
            deliver(self.reports, row)
            with tempfile.NamedTemporaryFile(mode="w", dir=directory, delete=False) as f:
                f.write(key)
            os.replace(f.name, path)
            return True
        except (OSError, HTTPException, ValueError, TypeError, KeyError, AttributeError,
                OverflowError, RecursionError):
            # Retry later without disclosing API responses or changing destinations.
            return
