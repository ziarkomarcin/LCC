"""Private report destinations, scoped to one bot and one owner."""
import json
import os
from pathlib import Path
import tempfile
import time

NAMES = {"speedtest": "Speedtest", "hardware": "Hardware", "alerts": "Alerts"}


def send(api, owner, text, thread=None, *, html=False):
    target = {} if thread is None else {"message_thread_id": thread}
    if html:
        target["parse_mode"] = "HTML"
    api.call("sendMessage", chat_id=owner, text=text, **target)


class Reports:
    def __init__(self, api, owner, directory):
        self.api = api
        self.owner = owner
        self.directory = Path(directory)
        self.panel_thread = self.ai_thread = self.hardware_thread = None
        self.path = None
        self.ids = {}

    def load(self):
        info = self.api.call("getMe")
        if not info.get("has_topics_enabled"):
            return False
        path = self.directory / f"topics-{info['id']}-{self.owner}.json"
        ids = json.loads(path.read_text()) if path.exists() else {}
        if (not isinstance(ids, dict) or not ids.keys() <= NAMES.keys()
                or any(type(v) is not int or v <= 0 for v in ids.values())
                or len(set(ids.values())) != len(ids)):
            raise ValueError("Invalid topic configuration")
        self.path, self.ids = path, ids
        return True

    def bind(self, key, thread):
        if key not in NAMES or type(thread) is not int or thread <= 0:
            raise ValueError("Invalid destination")
        if thread in (self.panel_thread, self.ai_thread) or (key != "hardware" and thread == self.hardware_thread):
            raise ValueError("Reserved panel topic")
        updated = {**self.ids, key: thread}
        if len(set(updated.values())) != len(updated):
            raise ValueError("Duplicate destination")
        with tempfile.NamedTemporaryFile(mode="w", dir=self.directory, delete=False) as f:
            json.dump(updated, f)
        os.replace(f.name, self.path)
        self.ids = updated

    def report(self, key, text, *, html=False):
        if self.path is None and not self.load():
            raise ValueError("Topics disabled")
        if key not in self.ids or self.ids[key] in (self.panel_thread, self.ai_thread):
            raise ValueError("Missing destination")
        send(self.api, self.owner, text, self.ids[key], html=html)

    def command(self, message):
        # The caller must authenticate the private sender first.
        cmd = message.get("text", "")
        if cmd not in ("/topics", "/test_reports") and not cmd.startswith("/bind "):
            return None
        if not -10 <= time.time() - message.get("date", 0) <= 120:
            return "Polecenie wygasło. Wyślij je ponownie."
        if not self.load():
            return "Włącz tematy prywatne (Topics) dla bota w @BotFather i ponów polecenie."
        if cmd == "/topics":
            for key, name in NAMES.items():
                if key not in self.ids:
                    result = self.api.call("createForumTopic", chat_id=self.owner, name=name)
                    self.bind(key, result["message_thread_id"])
            return "Tematy gotowe: " + ", ".join(NAMES.values()) + ". Wyślij /test_reports."
        if cmd == "/test_reports":
            failed = []
            for key, name in NAMES.items():
                try:
                    self.report(key, f"LCC · Test dostarczania raportów · {name}")
                except (OSError, ValueError):
                    failed.append(key)
            if failed:
                return "Brak dostarczenia: " + ", ".join(failed) + ". Użyj /topics lub /bind."
            return "Wysłano po jednej wiadomości testowej do każdego tematu."
        key = cmd.split(" ", 1)[1]
        thread = message.get("message_thread_id")
        if key not in NAMES or not thread:
            return "W wybranym temacie wpisz /bind speedtest, /bind hardware lub /bind alerts."
        if thread in self.ids.values() and self.ids.get(key) != thread:
            return "Ten temat jest już przypisany do innego raportu."
        self.bind(key, thread)
        return f"Przypisano raporty: {NAMES[key]}."
