"""LCC 0.2.0 – read-only Telegram bot for a single owner."""
import getpass
import json
import os
from pathlib import Path
import re
import secrets
import sys
import time
from urllib.request import urlopen

# Isolated mode (-I) excludes the script directory from imports.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from topics import Reports, send

CONFIG = Path.home() / ".config/lcc/.env"
VERSION = "0.2.0"


class Telegram:
    def __init__(self, token):
        if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
            raise ValueError("Invalid token format")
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


def updates(api):
    offset = 0
    delay = 2
    while True:
        try:
            batch = api.call("getUpdates", offset=offset, timeout=25,
                             allowed_updates=["message"])
        except (OSError, ValueError):
            print("Telegram unavailable. Retrying in", delay, "seconds.", file=sys.stderr)
            time.sleep(delay)
            delay = min(60, delay * 2)
            continue
        delay = 2
        for item in batch:
            offset = item["update_id"] + 1
            yield item.get("message", {})


def setup():
    if CONFIG.exists():
        print(f"Configuration already exists at {CONFIG}.")
        return 1
    token = getpass.getpass("BotFather token (hidden): ").strip()
    api = Telegram(token)
    name = api.call("getMe")["username"]
    if api.call("getWebhookInfo")["url"]:
        print("This bot already uses a webhook. Use a dedicated bot.")
        return 1
    code = "/pair " + secrets.token_hex(8)
    print(f"Open https://t.me/{name} and send this private message:\n{code}")
    deadline = time.monotonic() + 300
    for message in updates(api):
        if time.monotonic() >= deadline:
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
        "/status": f"🟢 LCC v{VERSION}\nLegion online\nSterowanie systemem wyłączone",
    }.get(message.get("text"))


def run():
    config = dict(line.split("=", 1) for line in CONFIG.read_text().splitlines())
    api = Telegram(config["BOT_TOKEN"])
    owner = int(config["OWNER_ID"])
    reports = Reports(api, owner, CONFIG.parent)
    for message in updates(api):
        try:
            handle(message, owner, reports)
        except (OSError, ValueError, KeyError):
            print("Telegram or topic configuration error.", file=sys.stderr)


def handle(message, owner, reports):
    if private_sender(message) != owner:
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
        if sys.argv[1:]:
            sys.exit("Usage: python3 lcc.py [setup]")
        run()
    except KeyboardInterrupt:
        sys.exit(0)
    except Exception:
        sys.exit("LCC startup failed. Check configuration, bot token and connectivity.")
