"""Tracker controls for the paired owner."""
from http.client import HTTPException
from intervals import timer
from tracker_control import starter, stopper, docker_status
from service_status import stopped, tracker_status
from speed_reports import latest, schedule, deliver


def menu(api, owner, thread=None):
    target = {} if thread is None else {"message_thread_id": thread}
    buttons = [[{"text": "🟢 Włącz usługi", "callback_data": "tracker:open"},
                {"text": "🔴 Wyłącz usługi", "callback_data": "off:open"}],
               [{"text": "🌐 Speedtest", "callback_data": "lcc:speed"}],
               [{"text": "📊 Status usług", "callback_data": "lcc:services"},
                {"text": "⚙️ Ustawienia", "callback_data": "lcc:time"}]]
    api.call("sendMessage", chat_id=owner, text="Legion Control Center · Panel",
             reply_markup={"inline_keyboard": buttons}, **target)


def callback(query, owner, reports):
    sender = query.get("from", {})
    chat = query.get("message", {}).get("chat", {})
    if (sender.get("id") != owner or sender.get("is_bot") is not False
            or chat.get("type") != "private" or chat.get("id") != owner):
        return
    action = query.get("data")
    if not isinstance(action, str) or not query.get("id"):
        return
    if action == "tracker:open" or action.startswith("tracker:go:"):
        stopper.pending = None
        starter.handle(query, owner, reports)
        return
    if action == "off:open" or action.startswith("off:go:"):
        starter.pending = None
        stopper.handle(query, owner, reports)
        return
    text = "LCC działa."
    if action == "lcc:services":
        text = "🟢 LCC działa\n" + docker_status() + "\n" + tracker_status(reports.directory) + "\n" + schedule(reports.directory)
        text = text[:195]
    elif action == "lcc:speed":
        thread = query["message"].get("message_thread_id")
        target = {} if thread is None else {"message_thread_id": thread}
        buttons = [[{"text": "📊 Ostatni wynik", "callback_data": "lcc:last"}],
                   [{"text": "🕒 Harmonogram", "callback_data": "lcc:time"}],
                   [{"text": "⏸ Wyłącz tylko cykl", "callback_data": "lcc:stop"}]]
        reports.api.call("answerCallbackQuery", callback_query_id=query["id"])
        reports.api.call("sendMessage", chat_id=owner, **target, text="🌐 Speedtest",
                         reply_markup={"inline_keyboard": buttons})
        return
    elif action == "lcc:time":
        thread = query["message"].get("message_thread_id")
        target = {} if thread is None else {"message_thread_id": thread}
        reports.api.call("sendMessage", chat_id=owner, **target,
                         text=schedule(reports.directory) + "\n\nWybierz odstęp. Pierwszy test ruszy od razu. Przyciski startu są ważne 2 min.",
                         reply_markup={"inline_keyboard": [timer.options(),
                                       [{"text": "⏸ Wyłącz cykl LCC", "callback_data": "lcc:stop"}]]})
        text = "Wybierz odstęp w wiadomości."
    elif action.startswith("run:") or action == "lcc:stop":
        text = timer.control(action, reports.directory)
        if action == "lcc:stop" and not stopped(reports):
            text = "Cykl LCC wyłączony. Nie dostarczono potwierdzenia do Speedtest."
    elif action == "lcc:last":
        try:
            row = latest()
            if row is None:
                text = "Brak wyniku lub Tracker niedostępny."
            else:
                deliver(reports, row)
                text = "Wysłano do tematu Speedtest."
        except (HTTPException, OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError):
            text = "Sprawdź Tracker i przypisanie tematu Speedtest."
    elif action != "lcc:status":
        return
    reports.api.call("answerCallbackQuery", callback_query_id=query["id"], text=text, show_alert=True)
