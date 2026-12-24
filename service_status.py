"""Owner-only status notifications. No Docker socket or service operations."""
from http.client import HTTPConnection, HTTPException
import os
from pathlib import Path
import tempfile
import time

from intervals import timer
from topics import send


def tracker_status(directory):
    conn = HTTPConnection("127.0.0.1", 8765, timeout=2)
    try:
        conn.request("GET", "/api/healthcheck")
        if conn.getresponse().status != 200:
            return "🟡 Tracker · stan nieznany"
    except ConnectionRefusedError:
        return "⚪ Panel Trackera · niedostępny"
    except (HTTPException, OSError):
        return "🟡 Tracker · stan nieznany"
    finally:
        conn.close()
    try:
        mode = (directory / "speedtest.mode").read_text().strip()
    except (OSError, ValueError):
        mode = ""
    if mode in ("30", "60"):
        return f"🟢 Panel Trackera · dostępny\n⚠️ Lokalny plan Trackera · co {mode} min (ostatnie ustawienie)"
    return "🟢 Panel Trackera · dostępny"


def summary(directory):
    cycle = (timer.describe() if timer.period else
             "⚪ Speedtest · cykl LCC wyłączony\nOczekuje na ustalenie harmonogramu.")
    return f"💻 Legion Control Center\n\n🟢 Bot LCC · działa\n{cycle}\n{tracker_status(directory)}\n\n/menu · Panel sterowania"


def stopped(reports):
    text = ("⏸ Speedtest · cykl LCC wyłączony\n\n"
            "Oczekuje na ustalenie harmonogramu.\n"
            "Wybierz /menu → Speedtest → Harmonogram, aby wznowić pomiary.\n\n"
            "Rozpoczęty pomiar może się jeszcze zakończyć.")
    try:
        if reports.load():
            reports.report("speedtest", text)
            return True
    except (OSError, ValueError, KeyError):
        pass
    return False


class BootNotice:
    def __init__(self, reports):
        self.reports = reports
        self.done = False
        self.retry_at = 0

    def poll(self):
        if self.done or time.monotonic() < self.retry_at:
            return
        self.retry_at = time.monotonic() + 60
        directory = self.reports.directory
        marker = directory / "startup.last"
        try:
            boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
            if marker.exists() and marker.read_text() == boot:
                self.done = True
                return
            send(self.reports.api, self.reports.owner, summary(directory))
            self.done = True
            with tempfile.NamedTemporaryFile(mode="w", dir=directory, delete=False) as f:
                f.write(boot)
            os.replace(f.name, marker)
        except (OSError, ValueError, KeyError):
            return
