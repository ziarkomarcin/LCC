"""Tracker controls for the paired owner."""
from http.client import HTTPException
import time
from intervals import timer
from workspace import workspace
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
    if action == "hw:measure" and reports.hardware.matches(query["message"]):
        center = reports.hardware
    if action.startswith("ai:") and reports.ai.matches(query["message"]):
        center = reports.ai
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
    if action.startswith("ai:"):
        if action not in ("ai:start", "ai:stop", "ai:show", "ai:refresh", "ai:api") and not action.startswith(("ai:go:", "ai:off:")):
            return
        text = ""
        if action.startswith("ai:go:"):
            text = workspace.start(action)
        elif action.startswith("ai:off:"):
            text = workspace.stop(action)
        else:
            workspace.pending = None
        reports.api.call("answerCallbackQuery", callback_query_id=query["id"], text=text or "AI Workspace")
        if action == "ai:api":
            workspace.refresh_api()
        confirm = action if action in ("ai:start", "ai:stop") else None
        center.ai_view(confirm=confirm)
        if center is reports.center and reports.ai.message and not confirm:
            reports.ai.show("ai")
        elif center is reports.ai and reports.center.view == "home":
            reports.center.show("home")
        return
    workspace.pending = None
    if action in ("storage:open", "storage:scan", "docker:show"):
        now = time.monotonic()
        limits = getattr(center, "host_limits", {})
        if now < limits.get(action, 0):
            reports.api.call("answerCallbackQuery", callback_query_id=query["id"],
                             text="Odczekaj chwilę przed kolejnym odczytem.")
            return
        limits[action] = now + (30 if action == "storage:scan" else 5)
        center.host_limits = limits
        reports.api.call("answerCallbackQuery", callback_query_id=query["id"])
        center.host_view(action)
        return
    if action in ("net:open", "net:read"):
        measure = action == "net:read"
        now = time.monotonic()
        if measure and now < getattr(center, "next_network", 0):
            reports.api.call("answerCallbackQuery", callback_query_id=query["id"],
                             text="Odczekaj 10 sekund między pomiarami.")
            return
        if measure:
            center.next_network = now + 10
        reports.api.call("answerCallbackQuery", callback_query_id=query["id"])
        center.network_view(measure)
        return
    if action in ("disk:open", "disk:read"):
        measure = action == "disk:read"
        now = time.monotonic()
        if measure and now < getattr(center, "next_disk", 0):
            reports.api.call("answerCallbackQuery", callback_query_id=query["id"],
                             text="Odczekaj kilka sekund przed kolejnym odczytem.")
            return
        if measure:
            center.next_disk = now + 5
        reports.api.call("answerCallbackQuery", callback_query_id=query["id"])
        center.disk_view(measure)
        return
    if action == "hw:open":
        reports.api.call("answerCallbackQuery", callback_query_id=query["id"])
        center.hardware_view()
        return
    if action == "hw:measure":
        now = time.monotonic()
        if now < getattr(reports.hardware, "next_read", 0):
            text = "Odczekaj kilka sekund przed kolejnym odczytem."
        else:
            reports.hardware.next_read = now + 5
            try:
                result = reports.hardware.refresh(measure=True)
                if center is reports.center:
                    center.hardware_view(result)
                text = "Pomiar zakończony."
            except (HTTPException, OSError, ValueError, KeyError):
                text = "Sprawdź przypisanie tematu Hardware i dostępność panelu."
        reports.api.call("answerCallbackQuery", callback_query_id=query["id"], text=text)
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
    if action in ("lcc:home", "lcc:speed", "lcc:time", "lcc:once", "lcc:stats"):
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
