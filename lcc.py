"""LCC 0.3.1-preview – single-owner Telegram control panel."""
import getpass
import json
import os
from pathlib import Path
import re
import secrets
import sys
import time
import warnings
from urllib.request import urlopen

# Isolated mode (-I) excludes the script directory from imports.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from topics import Reports, send
from speed_reports import SpeedReports, latest, deliver
import panel
from control_center import ControlCenter, WorkspaceCenter, HardwareCenter
from workspace import workspace, local_status
from intervals import timer
from service_status import BootNotice

CONFIG = Path.home() / ".config/lcc/.env"
VERSION = "0.3.1-preview"


class Telegram:
    def __init__(self, token):
        if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
            raise ValueError("Invalid token format")
        self.bot_id = int(token.split(":")[0])
        self.base = f"https://api.telegram.org/bot{token}/"

    def call(self, method, **params):
        from urllib.request import Request
        request = Request(self.base + method, data=json.dumps(params).encode(),
                          headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=40) as response:
            data = json.load(response)
        if not data["ok"]:
            raise OSError("Telegram API error")
        return data["result"]


def private_sender(message):
    sender = message.get("from", {})
    chat = message.get("chat", {})
    uid = sender.get("id")
    if (chat.get("type") == "private" and type(uid) is int and uid > 0
            and chat.get("id") == uid and sender.get("is_bot") is False):
        return uid


def pairing_clock():
    # Linux boot time includes time spent suspended.
    if hasattr(time, "CLOCK_BOOTTIME"):
        return time.clock_gettime(time.CLOCK_BOOTTIME)
    return time.monotonic()


def updates(api, deadline=None, idle=None):
    def remaining():
        if deadline is None:
            return float("inf")
        seconds = deadline - pairing_clock()
        if seconds <= 0:
            raise SystemExit("Pairing expired. Restart setup.")
        return seconds

    offset = 0
    delay = 2
    while True:
        if idle is not None:
            idle()
        budget = remaining()
        if idle and timer.period:
            budget = min(budget, max(0, timer.due - time.time()))
        if budget < 1:
            time.sleep(budget)
            continue
        try:
            batch = api.call("getUpdates", offset=offset, timeout=int(min(25, budget)),
                             allowed_updates=["message"] if deadline is not None else ["message", "callback_query"])
        except (OSError, ValueError):
            print("Telegram unavailable. Retrying in", delay, "seconds.", file=sys.stderr)
            time.sleep(min(delay, remaining()))
            delay = min(60, delay * 2)
            continue
        delay = 2
        for item in batch:
            offset = item["update_id"] + 1
            if "callback_query" in item and deadline is None:
                yield {"callback_query": item["callback_query"]}
            else:
                yield item.get("message", {})


def setup():
    if CONFIG.exists():
        print(f"Configuration already exists at {CONFIG}.")
        return 1
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        try:
            token = getpass.getpass("BotFather token (hidden): ").strip()
        except getpass.GetPassWarning:
            sys.exit("Hidden input unavailable. Use a private terminal.")
    api = Telegram(token)
    name = api.call("getMe")["username"]
    if api.call("getWebhookInfo")["url"]:
        print("This bot already uses a webhook. Use a dedicated bot.")
        return 1
    code = "/pair " + secrets.token_hex(8)
    print(f"Open https://t.me/{name} and send this private message:\n{code}")
    deadline = pairing_clock() + 300
    for message in updates(api, deadline):
        if pairing_clock() >= deadline:
            sys.exit("Pairing expired. Restart setup.")
        owner = private_sender(message)
        if owner and message.get("text") == code:
            CONFIG.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with os.fdopen(os.open(CONFIG, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as f:
                f.write(f"BOT_TOKEN={token}\nOWNER_ID={owner}\n")
            print("Paired. Start the service and send /ping.")
            return 0


def reply(message, owner):
    if private_sender(message) != owner:
        return None
    return {
        "/start": "Legion Control Center\n/ping · /status · /topics · /test_reports",
        "/ping": "🏓 Pong!",
        "/status": f"🟢 LCC v{VERSION}\nLegion online\nPanel sterowania · /menu",
    }.get(message.get("text"))


def run(preview=False):
    config = dict(line.split("=", 1) for line in CONFIG.read_text().splitlines())
    api = Telegram(config["BOT_TOKEN"])
    owner = int(config["OWNER_ID"])
    reports = Reports(api, owner, CONFIG.parent)
    reports.center = ControlCenter(reports)
    reports.center.restore()
    reports.ai = WorkspaceCenter(reports)
    reports.ai.restore()
    reports.hardware = HardwareCenter(reports)
    reports.hardware.restore()
    if preview == "hardware":
        reports.hardware.refresh()
        reports.center.open()
        return
    if preview == "workspace":
        workspace.refresh_api()
        reports.ai.open()
        reports.center.open()
        return
    if preview == "menu":
        reports.center.open()
        return
    if preview:
        row = latest()
        if row is None:
            sys.exit("No tracker result available.")
        deliver(reports, row)
        return
    if reports.ai.message:
        workspace.refresh_api()
    notifications = SpeedReports(reports)
    notice = BootNotice(reports) if os.getenv("LCC_BOOT_NOTICE") == "1" else None

    refresh = bool(reports.center.message)

    def poll():
        nonlocal refresh
        if notice:
            notice.poll()
        if reports.ai.message and time.monotonic() >= workspace.next_check:
            workspace.next_check = time.monotonic() + 60
            if reports.ai.view != "ai-confirm" and local_status() != workspace.local:
                try:
                    reports.ai.show("ai")
                    if reports.center.view in ("home", "ai"):
                        reports.center.show(reports.center.view)
                except (OSError, ValueError, KeyError):
                    pass
        previous = (timer.period, timer.due)
        changed = notifications.poll()
        if refresh or changed or previous != (timer.period, timer.due):
            refresh = False
            if reports.center.message and reports.center.view in ("home", "speed"):
                try:
                    reports.center.show(reports.center.view)
                except (OSError, ValueError, KeyError):
                    pass

    for message in updates(api, idle=poll):
        try:
            if "callback_query" in message:
                panel.callback(message["callback_query"], owner, reports)
            else:
                handle(message, owner, reports)
        except (OSError, ValueError, KeyError):
            print("Telegram or topic configuration error.", file=sys.stderr)


def handle(message, owner, reports):
    if private_sender(message) != owner:
        return
    if message.get("text") in ("/menu", "/start"):
        timer.nonce = None
        panel.starter.pending = panel.stopper.pending = None
        reports.center.open()
        return
    text = reply(message, owner)
    if not text:
        try:
            text = reports.command(message)
        except (OSError, ValueError, KeyError):
            text = "Błąd konfiguracji tematów lub API. Sprawdź /topics i ustawienia bota."
    if text:
        send(reports.api, owner, text, message.get("message_thread_id"))


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["setup"]:
            sys.exit(setup())
        if sys.argv[1:] == ["hardware"]:
            sys.exit(run(preview="hardware"))
        if sys.argv[1:] == ["workspace"]:
            sys.exit(run(preview="workspace"))
        if sys.argv[1:] == ["menu"]:
            sys.exit(run(preview="menu"))
        if sys.argv[1:] == ["preview-speedtest"]:
            sys.exit(run(preview=True))
        if sys.argv[1:]:
            sys.exit("Usage: python3 lcc.py [setup|preview-speedtest|menu|workspace|hardware]")
        run()
    except KeyboardInterrupt:
        sys.exit(0)
    except Exception:
        sys.exit("LCC startup failed. Check configuration, bot token and connectivity.")
