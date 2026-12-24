"""Tracker controls for the paired owner."""
from http.client import HTTPException
from intervals import timer
from tracker_control import starter, stopper
from service_status import stopped
from speed_reports import latest, schedule, deliver


def callback(query, owner, reports):
    sender = query.get("from", {})
    chat = query.get("message", {}).get("chat", {})
    if (sender.get("id") != owner or sender.get("is_bot") is not False
            or chat.get("type") != "private" or chat.get("id") != owner):
        return
    action = query.get("data")
    if not isinstance(action, str) or not query.get("id"):
        return
    center = reports.center
    if not center.matches(query["message"]):
        reports.api.call("answerCallbackQuery", callback_query_id=query["id"],
                         text="Otwórz przypięty panel w Control Center.")
        return
    if not action.startswith("run:"):
        timer.nonce = None
    if not action.startswith("tracker:go:"):
        starter.pending = None
    if not action.startswith("off:go:"):
        stopper.pending = None
    if action == "tracker:open" or action.startswith("tracker:go:"):
        stopper.pending = None
        starter.handle(query, owner, reports)
        return
    if action == "off:open" or action.startswith("off:go:"):
        starter.pending = None
        stopper.handle(query, owner, reports)
        return
    text = "LCC działa."
    if action in ("lcc:home", "lcc:speed", "lcc:time"):
        reports.api.call("answerCallbackQuery", callback_query_id=query["id"])
        center.show(action.split(":")[1])
        return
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
    if action.startswith("run:") or action == "lcc:stop":
        center.show("speed")
