"""One fixed user-side request. The system service owns all Docker access."""
import secrets
import subprocess
import time

from tracker import record_mode
from intervals import timer


def docker_status():
    labels = {"active": "działa", "inactive": "wyłączony", "failed": "błąd"}
    lines = []
    for name, unit in (("Docker", "docker.service"), ("Docker Socket", "docker.socket")):
        try:
            result = subprocess.run(["/usr/bin/systemctl", "--system", "show", "-p",
                                     "ActiveState", "--value", unit],
                                    capture_output=True, text=True, timeout=3, check=True)
            state = labels.get(result.stdout.strip(), "stan przejściowy")
        except (OSError, subprocess.SubprocessError):
            state = "stan nieznany"
        lines.append(f"{name} · {state}")
    return "\n".join(lines)



class TrackerStart:
    def __init__(self, shutdown=False):
        self.shutdown = shutdown
        self.prefix = "off" if shutdown else "tracker"
        self.pending = None
        self.last = float("-inf")

    def handle(self, query, owner, reports):
        action = query["data"]
        api = reports.api
        now = time.time()

        def answer(text):
            api.call("answerCallbackQuery", callback_query_id=query["id"], text=text)

        if action == self.prefix + ":open":
            if now - self.last < 60:
                answer("Odczekaj minutę przed kolejną próbą.")
                return
            nonce = secrets.token_hex(12)
            self.pending = (nonce, now)
            answer("Potwierdź w ciągu minuty.")
            thread = query["message"].get("message_thread_id")
            target = {} if thread is None else {"message_thread_id": thread}
            api.call("sendMessage", chat_id=owner, **target,
                     text=("Zatrzymać cykl i Tracker? Trwający pomiar może zostać przerwany. Docker zostanie wyłączony, jeśli jest wolny."
                           if self.shutdown else "Uruchomić Docker i panel Speedtest Tracker? Docker może wznowić inne kontenery zgodnie z ich ustawieniami."),
                     reply_markup={"inline_keyboard": [[{"text": "🔴 Potwierdź wyłączenie" if self.shutdown else "▶ Uruchom bez pomiaru",
                                                          "callback_data": self.prefix + ":go:" + nonce}]]})
            return
        if not self.pending or action != self.prefix + ":go:" + self.pending[0] or not 0 <= now - self.pending[1] < 60:
            answer("Potwierdzenie wygasło. Użyj /menu.")
            return
        self.pending = None
        if now - self.last < 60:
            answer("Odczekaj minutę.")
            return
        if not reports.load() or "speedtest" not in reports.ids:
            answer("Najpierw skonfiguruj temat Speedtest.")
            return
        answer("Sprawdzam Docker i Tracker…")
        self.last = now
        if self.shutdown:
            timer.control("lcc:stop", reports.directory)
        unit = "lcc-tracker-stop.service" if self.shutdown else "lcc-tracker-start.service"
        try:
            subprocess.run(["/usr/bin/systemctl", "--system", "--no-ask-password",
                            "start", unit],
                           timeout=160, check=True, capture_output=True)
            record_mode(reports.directory, "stop" if self.shutdown else "manual")
        except (OSError, subprocess.SubprocessError):
            success = False
            text = "⚠️ Nie potwierdzono gotowości Trackera. Sprawdź kontroler i tryb ręczny. Docker może działać."
        else:
            success = True
            text = "🟢 Docker i Speedtest Tracker działają.\nNie zlecono pomiaru. Wybierz /menu → Speedtest → Harmonogram."
        if self.shutdown:
            text = ("⏸ Cykl LCC wyłączony.\n" + ("⚪ Tracker wyłączony." if success else
                    "⚠️ Nie potwierdzono wyłączenia Trackera.") + "\n" + docker_status()
                    + "\n🟢 Bot LCC działa.")
        reports.report("speedtest", text)


starter = TrackerStart()
stopper = TrackerStart(shutdown=True)
