"""Confirmed user service controls and credential-free health probes."""
from meters import bar
from datetime import datetime
from http.client import HTTPConnection, HTTPSConnection, HTTPException
import json
import secrets
import subprocess
import time
from threading import Event, Thread

SERVICES = (("Open WebUI", "open-webui.service", 8080),
            ("Open Terminal", "open-terminal.service", 8000))
SYSTEM = ["/usr/bin/systemctl", "--user", "--no-ask-password"]


def healthy(conn):
    conn.request("GET", "/health")
    response = conn.getresponse()
    return response.status == 200 and json.loads(response.read(1024)).get("status") in (True, "ok", "healthy")


def open_webui(cancel=None):
    # Keep browser startup independent of the Telegram polling loop and bot lifetime.
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        if cancel and cancel.is_set():
            return False
        conn = HTTPConnection("127.0.0.1", 8080, timeout=1)
        try:
            if healthy(conn):
                break
        except (OSError, HTTPException, ValueError, AttributeError):
            pass
        finally:
            conn.close()
        time.sleep(1)
    else:
        return False

    if cancel and cancel.is_set():
        return False
    try:
        subprocess.run(["/usr/bin/systemd-run", "--user", "--collect", "--quiet",
                        "--property=Type=exec", "--property=StandardOutput=null",
                        "--property=StandardError=null", "/usr/bin/firefox",
                        "--new-tab", "http://127.0.0.1:8080/"],
                       timeout=5, capture_output=True, check=True)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def local_status():
    lines = []
    ready = 0
    for name, unit, port in SERVICES:
        conn = HTTPConnection("127.0.0.1", port, timeout=1)
        try:
            state = subprocess.run([*SYSTEM, "show", "-p", "ActiveState", "--value", unit],
                                   capture_output=True, text=True, timeout=2, check=True).stdout.strip()
            if state == "active":
                icon, label = ("🟢", "działa") if healthy(conn) else ("🟡", "sprawdź aplikację")
            elif state == "inactive":
                icon, label = "⚪", "wyłączony"
            elif state == "failed":
                icon, label = "🔴", "błąd"
            else:
                icon, label = "🟡", "zmiana stanu"
        except (OSError, HTTPException, ValueError, AttributeError, subprocess.SubprocessError):
            icon, label = "🟡", "brak potwierdzenia"
        finally:
            conn.close()
        ready += icon == "🟢"
        lines.append(f"{icon} {name} · {label}")
    lines.append(f"Gotowe usługi AI · {ready}/{len(SERVICES)}" + bar(ready, len(SERVICES)))
    return "\n".join(lines)


def probe():
    conn = HTTPSConnection("api.openai.com", timeout=4)
    try:
        conn.request("GET", "/v1/models")
        code = conn.getresponse().status
        if code in (200, 401):
            return "🟢 OpenAI API · odpowiada"
        return f"🟡 OpenAI API · HTTP {code}"
    except (OSError, HTTPException):
        return "🟡 OpenAI API · brak odpowiedzi"
    finally:
        conn.close()


class Workspace:
    def __init__(self):
        self.api_state = "⚪ OpenAI API · nie sprawdzono"
        self.cancel_browser = Event()
        self.last_stop = self.last_probe = self.last_start = float("-inf")
        self.pending = None
        self.local = ""
        self.next_check = 0

    def refresh_api(self):
        if time.monotonic() - self.last_probe >= 30:
            self.api_state = probe() + datetime.now().strftime(" · %d.%m %H:%M")
            self.last_probe = time.monotonic()

    def confirm(self, stop=False):
        nonce = ("ai:off:" if stop else "ai:go:") + secrets.token_hex(12)
        self.pending = (nonce, time.time())
        return nonce

    def consume(self, action, prefix):
        pending, self.pending = self.pending, None
        return (pending and action.startswith(prefix) and pending[0] == action
                and 0 <= time.time() - pending[1] < 60)

    def stop(self, action):
        if not self.consume(action, "ai:off:"):
            return "Potwierdzenie wygasło."
        if time.monotonic() - self.last_stop < 60:
            return "Odczekaj minutę."
        self.last_stop = time.monotonic()
        self.cancel_browser.set()
        try:
            subprocess.run([*SYSTEM, "--no-block", "stop", "open-webui.service", "open-terminal.service"],
                           timeout=4, check=True, capture_output=True)
            self.next_check = time.monotonic() + 5
            return "Zlecono zatrzymanie AI Workspace. LCC pozostaje aktywny."
        except (OSError, subprocess.SubprocessError):
            return "Nie potwierdzono zatrzymania. Sprawdź status."

    def start(self, action):
        if not self.consume(action, "ai:go:"):
            return "Potwierdzenie wygasło."
        if time.monotonic() - self.last_start < 60:
            return "Odczekaj minutę."
        self.last_start = time.monotonic()
        try:
            subprocess.run([*SYSTEM, "--no-block", "start", "open-terminal.service", "open-webui.service"],
                           timeout=4, check=True, capture_output=True)
            self.cancel_browser = Event()
            Thread(target=open_webui, args=(self.cancel_browser,), daemon=True).start()
            self.next_check = time.monotonic() + 10
            return "Po uruchomieniu WebUI Firefox otworzy kartę na laptopie."
        except (OSError, subprocess.SubprocessError):
            return "Nie potwierdzono startu. Sprawdź status."


workspace = Workspace()
