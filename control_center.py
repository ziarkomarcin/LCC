"""One persistent, owner-scoped Telegram control message."""
from datetime import datetime
import json
import os
import tempfile

from intervals import timer
from service_status import tracker_status
from speed_reports import schedule
from tracker_control import docker_status


def button(label, action):
    return {"text": label, "callback_data": action}


HOME = button("🏠 Menu główne", "lcc:home")
BACK = button("⬅️ Wstecz", "lcc:speed")


class ControlCenter:
    def __init__(self, reports):
        self.reports = reports
        self.api = reports.api
        self.owner = reports.owner
        self.path = reports.directory / f"panel-{self.api.bot_id}-{self.owner}.json"
        self.thread = self.message = None
        self.view = "home"

    def save(self):
        with tempfile.NamedTemporaryFile(mode="w", dir=self.path.parent, delete=False) as f:
            json.dump([self.thread, self.message], f)
        os.replace(f.name, self.path)

    def restore(self):
        if not self.path.exists():
            return False
        thread, message = json.loads(self.path.read_text())
        if type(thread) is not int or thread <= 0 or (
                message is not None and (type(message) is not int or message <= 0)):
            raise ValueError("Invalid panel state")
        self.thread, self.message = thread, message
        self.reports.panel_thread = thread
        return True

    def matches(self, message):
        return (self.message is not None and message.get("message_id") == self.message
                and message.get("message_thread_id") == self.thread)

    def open(self):
        if not self.reports.load():
            raise ValueError("Topics disabled")
        if not self.restore():
            result = self.api.call("createForumTopic", chat_id=self.owner, name="🎛 Control Center")
            thread = result["message_thread_id"]
            if type(thread) is not int or thread <= 0 or thread in self.reports.ids.values():
                raise ValueError("Invalid panel topic")
            self.thread = self.reports.panel_thread = thread
            self.save()
        if self.thread in self.reports.ids.values():
            raise ValueError("Panel is reserved")
        first = self.message is None
        self.show("home")
        if first:
            self.api.call("pinChatMessage", chat_id=self.owner, message_id=self.message,
                          disable_notification=True)

    def edit(self, view, text, rows):
        params = dict(chat_id=self.owner, text=text, parse_mode="HTML",
                      reply_markup={"inline_keyboard": rows})
        if self.message is None:
            if self.thread is None:
                raise ValueError("Missing panel topic")
            result = self.api.call("sendMessage", message_thread_id=self.thread, **params)
            self.message = result["message_id"]
            self.save()
        else:
            self.api.call("editMessageText", message_id=self.message, **params)
        self.view = view

    def show(self, view):
        directory = self.reports.directory
        plan = schedule(directory)
        if view == "time":
            text = "🕒 <b>Harmonogram</b>\n\n" + plan + "\n\nPierwszy pomiar ruszy od razu. Wybór jest ważny 2 min."
            rows = [timer.options(), [button("⏸ Wyłącz cykl", "lcc:stop")], [BACK, HOME]]
        elif view == "speed":
            text = "🌐 <b>Speedtest Tracker</b>\n\n" + tracker_status(directory) + "\n" + plan
            rows = [[button("📊 Wyślij wynik do Speedtest", "lcc:last")],
                    [button("🕒 Harmonogram", "lcc:time"), button("⏸ Wyłącz cykl", "lcc:stop")],
                    [button("🔄 Odśwież", "lcc:speed"), HOME]]
        else:
            text = ("🎛 <b>Legion Control Center</b>\n\n🟢 Bot LCC · działa\n" + docker_status()
                    + "\n" + tracker_status(directory) + "\n\n" + plan)
            rows = [[button("🟢 Włącz usługi", "tracker:open"), button("🔴 Wyłącz usługi", "off:open")],
                    [button("🌐 Speedtest", "lcc:speed"), button("🕒 Harmonogram", "lcc:time")],
                    [button("🔄 Odśwież status", "lcc:home")]]
        self.edit(view, text + datetime.now().strftime("\n\nAktualizacja · %H:%M:%S"), rows)
