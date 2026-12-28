"""One persistent, owner-scoped Telegram control message."""
from datetime import datetime
import json
import os
import tempfile

from intervals import timer
from hardware import snapshot
import disk_health
import host_views
import network_monitor
from speed_stats import summary as speed_summary
from workspace import workspace, local_status
from service_status import tracker_status
from speed_reports import schedule
from tracker_control import docker_status


def button(label, action):
    return {"text": label, "callback_data": action}


MEASURE = button("▶ Wykonaj pomiar", "hw:measure")
HW_IDLE = ("🖥 <b>Hardware Monitor</b>\n\nPomiar tylko na żądanie. "
           "Po jednym odczycie czujników pomiar się kończy.")
HOME = button("🏠 Menu główne", "lcc:home")
BACK = button("⬅️ Wstecz", "lcc:speed")


class ControlCenter:
    slug = "panel"
    title = "🎛 Control Center"
    slot = "panel_thread"

    def __init__(self, reports):
        self.reports = reports
        self.api = reports.api
        self.owner = reports.owner
        self.path = reports.directory / f"{self.slug}-{self.api.bot_id}-{self.owner}.json"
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
        setattr(self.reports, self.slot, thread)
        return True

    def matches(self, message):
        return (self.message is not None and message.get("message_id") == self.message
                and message.get("message_thread_id") == self.thread)

    def open(self):
        if not self.reports.load():
            raise ValueError("Topics disabled")
        if not self.restore():
            result = self.api.call("createForumTopic", chat_id=self.owner, name=self.title)
            thread = result["message_thread_id"]
            if type(thread) is not int or thread <= 0 or thread in self.reports.ids.values():
                raise ValueError("Invalid panel topic")
            self.thread = thread
            setattr(self.reports, self.slot, thread)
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
        if view == "ai":
            self.ai_view()
            return
        if view == "stats":
            text = "📊 <b>Średnie z udanych pomiarów</b>\n\n" + speed_summary(directory)
            rows = [[button("🔄 Odśwież", "lcc:stats")], [BACK, HOME]]
        elif view == "once":
            text = ("⚡ <b>Jednorazowy Speedtest</b>\n\nTest może zająć całe łącze. "
                    "Harmonogram pozostanie bez zmian. Potwierdź w ciągu 60 sekund.")
            rows = [[button("▶ Wykonaj teraz", timer.single_button())], [BACK, HOME]]
        elif view == "time":
            text = "🕒 <b>Harmonogram</b>\n\n" + plan + "\n\nPierwszy pomiar ruszy od razu. Wybór jest ważny 2 min."
            rows = [timer.options(), [button("⏸ Wyłącz cykl", "lcc:stop")], [BACK, HOME]]
        elif view == "speed":
            text = "🌐 <b>Speedtest Tracker</b>\n\n" + tracker_status(directory) + "\n" + plan
            rows = [[button("⚡ Wykonaj test", "lcc:once"), button("📊 Statystyki", "lcc:stats")],
                    [button("📨 Wyślij wynik do Speedtest", "lcc:last")],
                    [button("🕒 Harmonogram", "lcc:time"), button("⏸ Wyłącz cykl", "lcc:stop")],
                    [button("🔄 Odśwież", "lcc:speed"), HOME]]
        else:
            text = ("🎛 <b>Legion Control Center</b>\n\n🟢 Bot LCC · działa\n" + docker_status()
                    + "\n" + tracker_status(directory) + "\n\n" + plan
                    + "\n\n" + local_status())
            rows = [[button("🟢 Włącz Tracker", "tracker:open"), button("🔴 Wyłącz Tracker", "off:open")],
                    [button("🌐 Speedtest", "lcc:speed"), button("🕒 Harmonogram", "lcc:time")],
                    [button("🖥 Hardware", "hw:open"), button("💽 Disk Health", "disk:open")],
                    [button("🗂 Storage Analyzer", "storage:open"), button("🐳 Docker Dashboard", "docker:show")],
                    [button("📡 Network Monitor", "net:open")],
                    [button("🤖 AI Workspace", "ai:show"), button("🔄 Odśwież", "lcc:home")]]
        self.edit(view, text + datetime.now().strftime("\n\nAktualizacja · %H:%M:%S"), rows)

    def host_view(self, action):
        if action == "docker:show":
            view = "docker"
            text = "\n\n".join(["🐳 <b>Docker Dashboard</b>", docker_status(),
                                host_views.containers(), tracker_status(self.reports.directory),
                                schedule(self.reports.directory)])
            rows = [[button("🟢 Włącz Tracker", "tracker:open"), button("🔴 Wyłącz Tracker", "off:open")],
                    [button("🌐 Speedtest", "lcc:speed"), button("🔄 Odśwież", action)]]
        else:
            view = "storage"
            text = host_views.storage(action == "storage:scan")
            rows = [[button("🔎 Skanuj katalogi", "storage:scan")],
                    [button("💽 Disk Health", "disk:open"), button("🔄 Miejsce", "storage:open")]]
        self.edit(view, text + datetime.now().strftime("\n\nOdczyt · %H:%M:%S"), rows + [[HOME]])

    def network_view(self, measure=False):
        text = (network_monitor.snapshot() if measure else network_monitor.TITLE
                + "\n\nSprawdź łącze, ping do bramy, Cloudflare i Google oraz rozwiązywanie nazw. "
                  "Pomiar jednorazowy. Brak odpowiedzi może oznaczać blokadę ICMP.")
        self.edit("network", text, [[button("📡 Wykonaj diagnostykę", "net:read")],
                                    [button("🌐 Speedtest", "lcc:speed"), HOME]])

    def disk_view(self, measure=False):
        text = (disk_health.snapshot() if measure else disk_health.TITLE
                + "\n\nJednorazowy odczyt na żądanie. Bez testu obciążenia.")
        self.edit("disk", text, [[button("🔄 Wykonaj odczyt", "disk:read")], [HOME]])

    def hardware_view(self, result=None):
        self.edit("hardware", result or HW_IDLE, [[MEASURE], [HOME]])

    def ai_view(self, confirm=None):
        status = local_status()
        text = ("🤖 <b>Legion AI Workspace</b>\n\n" + status + "\n\n" + workspace.api_state
                + "\nDostęp konta i limit API nie są sprawdzane.")
        if confirm == "ai:stop":
            text += ("\n\n⚠️ <b>Wyłączyć Open WebUI i Open Terminal?</b>\n"
                     "Bieżące sesje i zadania mogą zostać przerwane. Zapisz pracę przed wyłączeniem. "
                     "Potwierdzenie jest ważne 60 s.")
            rows = [[button("⏹ Potwierdź wyłączenie", workspace.confirm(stop=True))],
                    [button("Anuluj", "ai:show")]]
        elif confirm == "ai:start":
            text += "\n\nUruchomić AI Workspace i otworzyć Open WebUI w Firefoksie na laptopie? Potwierdź w ciągu minuty."
            rows = [[button("▶ Potwierdź start", workspace.confirm()), button("Anuluj", "ai:show")]]
        else:
            rows = [[button("▶ Włącz AI Workspace", "ai:start")],
                    [button("⏹ Wyłącz AI Workspace", "ai:stop")],
                    [button("🔄 Odśwież", "ai:refresh"), button("🌐 Sprawdź API", "ai:api")]]
        if self.slot == "panel_thread":
            rows.append([HOME])
        self.edit("ai-confirm" if confirm else "ai", text + datetime.now().strftime("\n\nAktualizacja · %H:%M:%S"), rows)
        if self.slot == "ai_thread":
            workspace.local = status


class WorkspaceCenter(ControlCenter):
    slug = "ai-panel"
    title = "🤖 AI Workspace"
    slot = "ai_thread"

    def show(self, view):
        self.ai_view()


class HardwareCenter(ControlCenter):
    """Reuse the explicitly bound Hardware thread and never fall back to General."""
    slug = "hardware-panel"
    slot = "hardware_thread"

    def refresh(self, *, measure=False):
        if not self.reports.load():
            raise ValueError("Topics disabled")
        thread = self.reports.ids.get("hardware")
        if not thread or thread in (self.reports.panel_thread, self.reports.ai_thread):
            raise ValueError("Missing or reserved Hardware destination")
        if thread != self.thread:
            self.thread = self.reports.hardware_thread = thread
            self.message = None
        first = self.message is None
        result = snapshot() if measure else HW_IDLE
        self.edit("hardware", result, [[MEASURE]])
        if first:
            self.api.call("pinChatMessage", chat_id=self.owner, message_id=self.message,
                          disable_notification=True)
        return result
