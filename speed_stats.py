"""On-demand rolling statistics. No history is stored by LCC."""
from meters import bar
from datetime import datetime
from http.client import HTTPException
from statistics import fmean
import time

from result_metrics import page


def samples(directory, now):
    seen = set()
    for number in range(1, 7):
        payload = page(directory, number)
        meta = payload["meta"]
        if meta["current_page"] != number:
            raise ValueError("Unexpected page")
        older = False
        for row in payload["data"]:
            if row["status"] != "completed" or row["id"] in seen:
                continue
            seen.add(row["id"])
            data = row.get("data") or {}
            stamp = data.get("timestamp")
            if not isinstance(stamp, str):
                continue
            try:
                dt = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            except ValueError:
                continue
            if dt.tzinfo is None:
                continue
            age = now - dt.timestamp()
            if age > 604800:
                older = True
                continue
            values = [row.get(k) for k in ("download_bits", "upload_bits", "ping")]
            if age < 0 or not all(type(v) in (float, int) and 0 <= v <= 1e15 for v in values):
                continue
            yield age, values[0] / 1e6, values[1] / 1e6, values[2]
        if older or number >= meta["last_page"]:
            return
    raise ValueError("Incomplete history")


def summary(directory):
    try:
        rows = sorted(samples(directory, time.time()))
    except (HTTPException, OSError, TypeError, ValueError, KeyError, AttributeError,
            RecursionError, OverflowError):
        return "Nie pobrano pełnych danych. Sprawdź Tracker i dostęp do wyników."
    sections = []
    for label, seconds in (("24 godziny", 86400), ("7 dni", 604800)):
        group = [r for r in rows if r[0] <= seconds]
        if not group:
            sections.append(f"<b>{label}</b> · brak pomiarów")
            continue
        down, up, ping = (fmean(r[i] for r in group) for i in (1, 2, 3))
        text = (f"<b>{label}</b> · liczba pomiarów: {len(group)}\n"
                f"↓ {down:.2f} Mbps   ↑ {up:.2f} Mbps\nPing · {ping:.2f} ms")
        peak = max(r[1] for r in group)
        if peak:
            text += f"\nŚrednie pobieranie / szczyt {peak:.2f} Mbps" + bar(down, peak)
        if len(group) > 1:
            baseline = fmean(r[1] for r in group[1:])
            if baseline:
                delta = (group[0][1] / baseline - 1) * 100
                text += f"\nOstatnie pobieranie vs poprzednie · {delta:+.1f}%"
        sections.append(text)
    return "\n\n".join(sections)
