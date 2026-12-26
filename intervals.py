"""Session-only Tracker scheduling for the owner panel."""
from datetime import datetime
from http.client import HTTPConnection, HTTPException
import os
import secrets
import stat
import time
from result_metrics import trusted_listener
from zoneinfo import ZoneInfo


def enqueue(directory):
    path = directory / "speedtest.token"
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) != 0o600 or not 1 <= info.st_size <= 512):
        raise ValueError("Unsafe token file")
    token = path.read_text().strip()
    conn = HTTPConnection("127.0.0.1", 8765, timeout=4)
    try:
        conn.connect()
        if not trusted_listener():
            return False
        conn.request("POST", "/api/v1/speedtests/run", body=b"{}",
                     headers={"Accept": "application/json", "Content-Type": "application/json",
                              "Authorization": "Bearer " + token})
        return conn.getresponse().status == 201
    finally:
        conn.close()


class Intervals:
    def __init__(self):
        self.period = 0
        self.due = 0
        self.last = float("-inf")
        self.nonce = None
        self.expires = 0

    def options(self):
        self.nonce = secrets.token_hex(8)
        self.expires = time.time() + 120
        return [{"text": f"▶ {minutes} min", "callback_data": f"run:{minutes}:{self.nonce}"}
                for minutes in (30, 60)]

    def single_button(self):
        self.nonce = "once:" + secrets.token_hex(8)
        self.expires = time.time() + 60
        return "run:" + self.nonce

    def describe(self):
        when = datetime.fromtimestamp(self.due, ZoneInfo("Europe/Warsaw"))
        return f"🕒 Co {self.period // 60} min · następny test: {when:%d.%m · %H:%M:%S %Z}"

    def request(self, directory, now):
        self.last = now
        try:
            return ((directory / "speedtest.mode").read_text().strip() == "manual"
                    and enqueue(directory))
        except (HTTPException, OSError, ValueError):
            return False

    def control(self, action, directory):
        if action == "lcc:stop":
            self.period = 0
            self.nonce = None
            return "Wyłączono cykl LCC. Trwający test może się zakończyć."
        now = time.time()
        if action.startswith("run:once:"):
            if (not self.nonce or action != "run:" + self.nonce
                    or not self.expires - 60 <= now < self.expires):
                return "Potwierdzenie wygasło. Wybierz test ponownie."
            self.nonce = None
            if now - self.last < 90 or (self.period and self.due - now < 90):
                return "Za blisko innego pomiaru. Zachowaj odstęp 90 sekund."
            if not self.request(directory, now):
                return "Brak potwierdzenia. Włącz Tracker w trybie ręcznym i sprawdź dostęp."
            return "Zlecono jeden pomiar. Harmonogram bez zmian."
        if (not self.nonce or self.nonce.startswith("once:") or not self.expires - 120 <= now < self.expires
                or action not in (f"run:30:{self.nonce}", f"run:60:{self.nonce}")):
            return "Przycisk wygasł. Otwórz Harmonogram ponownie."
        self.nonce = None
        period = int(action.split(":")[1]) * 60
        if self.period == period:
            return self.describe()
        if now - self.last < 90:
            return "Odczekaj 90 s od pomiaru i otwórz Harmonogram."
        if not self.request(directory, now):
            return "Brak potwierdzenia. Sprawdź Tracker, token i tryb ręczny."
        self.period = period
        self.due = now + period
        return "Zlecono pomiar. " + self.describe()

    def tick(self, reports):
        now = time.time()
        if not self.period or now < self.due:
            return
        late = now - self.due
        self.due += (int(late // self.period) + 1) * self.period
        if late > 60:
            return  # Skip missed runs after suspend.
        if not self.request(reports.directory, now):
            self.period = 0
            try:
                if reports.load():
                    reports.report("speedtest", "⏸ Cykl LCC zatrzymany. Sprawdź Tracker i tryb ręczny.")
            except (OSError, ValueError, KeyError):
                pass


timer = Intervals()
