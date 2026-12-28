"""Compact plain-text meters shared by Telegram views and reports."""
import math


def bar(value, total=100):
    """Return a new line or nothing when the scale is unavailable."""
    if isinstance(value, bool) or isinstance(total, bool):
        return ""
    try:
        value, total = float(value), float(total)
    except (ValueError, TypeError, OverflowError):
        return ""
    if not math.isfinite(value) or not math.isfinite(total) or value < 0 or total <= 0:
        return ""
    filled = int(10 * min(value / total, 1) + 0.5)
    return "\n" + "▰" * filled + "▱" * (10 - filled)
