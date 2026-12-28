"""Explicit, read-only snapshot of the first NVMe controller and namespace."""
from meters import bar
from datetime import datetime
from html import escape
import json
from pathlib import Path
import socket

DEVICE = Path("/sys/class/nvme/nvme0")
SOCKET = Path("/run/lcc-disk/smart.sock")
TITLE = "💽 <b>Disk Health · NVMe 0</b>"


def read(path):
    try:
        return path.read_text().strip()
    except OSError:
        return ""


def telemetry():
    if not SOCKET.is_socket():
        return {}
    try:
        with socket.socket(socket.AF_UNIX) as client:
            client.settimeout(4)
            client.connect(str(SOCKET))
            with client.makefile("rb") as stream:
                data = json.loads(stream.readline(2048))
                return data if isinstance(data, dict) else {}
    except (OSError, ValueError, RecursionError):
        return {}


def metrics(data):
    def number(key):
        value = data.get(key)
        return value if type(value) is int and 0 <= value < 2**128 else None

    def display(key, unit=""):
        value = number(key)
        return "—" if value is None else f"{value}{unit}"

    def volume(key):
        value = number(key)
        return "—" if value is None else f"{value * 512000 / 1e12:.2f} TB"

    warning = number("critical_warning")
    if warning is None:
        return "⚪ S.M.A.R.T. niedostępny · stan nieznany"
    status = (f"🔴 Ostrzeżenia krytyczne · 0x{warning:02X}" if warning
              else "🟠 Wykryto błędy nośnika" if number("media_errors")
              else "🟢 Brak ostrzeżeń krytycznych")
    return "\n".join([
        status,
        "Szacowane zużycie · " + display("percentage_used", "%") + bar(number("percentage_used")),
        "Dostępna rezerwa · " + display("available_spare", "%") + bar(number("available_spare")),
        "Błędy nośnika · " + display("media_errors"),
        "", "📊 <b>Eksploatacja</b>",
        "Odczyt · " + volume("data_units_read"),
        "Zapis · " + volume("data_units_written"),
        "Czas pracy · " + display("power_on_hours", " h"),
        "Uruchomienia · " + display("power_cycles"),
        "Niebezpieczne wyłączenia · " + display("unsafe_shutdowns"),
    ])


def snapshot():
    model = read(DEVICE / "model")
    if not model:
        return TITLE + "\n\nKontroler nvme0 niedostępny."
    size = read(DEVICE / "nvme0n1/size")
    capacity = f"{int(size) * 512 / 1e9:.1f} GB" if size.isdecimal() else "—"
    raw = read(next(DEVICE.glob("hwmon*/temp1_input"), DEVICE))
    try:
        temperature = f"{int(raw) / 1000:.1f} °C"
    except ValueError:
        temperature = "—"
    return "\n".join([TITLE, "", escape(model), "Pojemność nvme0n1 · " + capacity,
                      "Firmware · " + escape(read(DEVICE / "firmware_rev") or "—"),
                      "🌡 Temperatura · " + temperature, "", metrics(telemetry()), "",
                      datetime.now().strftime("Odczyt · %d.%m %H:%M:%S")])
