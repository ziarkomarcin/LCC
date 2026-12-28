"""One bounded IPv4 diagnostic. Never forward raw command output."""
from meters import bar
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from ipaddress import IPv4Address
import json
from pathlib import Path
import re
import subprocess
import time

TITLE = "📡 <b>Network Monitor</b>"
TARGETS = {"Cloudflare": "1.1.1.1", "Google": "8.8.8.8"}


def run(*args):
    try:
        return subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              timeout=3, env={"LC_ALL": "C"}, encoding="utf-8",
                              errors="replace").stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def route():
    try:
        item = json.loads(run("/usr/bin/ip", "-j", "-4", "route", "get",
                              TARGETS["Cloudflare"]))[0]
        dev = item["dev"]
        if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,14}", dev):
            return None, None
        return dev, item.get("gateway")
    except (ValueError, KeyError, TypeError, IndexError):
        return None, None


def ping(host):
    data = run("/usr/bin/ping", "-4", "-n", "-c", "3", "-i", "0.3", "-W", "1", host)
    loss = re.search(r"([0-9.]+)% packet loss", data)
    avg = re.search(r"min/avg/max/\w+ = [0-9.]+/([0-9.]+)/", data)
    if not loss:
        return "niedostępny"
    latency = avg[1] + " ms" if avg else "brak odpowiedzi"
    return f"{latency} · {loss[1]}%" + bar(loss[1])


def lookup():
    start = time.monotonic()
    if not run("/usr/bin/getent", "ahostsv4", "example.org"):
        return "brak wyniku"
    return f"{(time.monotonic() - start) * 1000:.0f} ms"


def wifi(data):
    lines = ["📶 Wi-Fi"]
    for field, label, unit in (("freq", "Częstotliwość", "MHz"),
                               ("signal", "Sygnał", "dBm"),
                               ("tx bitrate", "Prędkość łącza TX", "Mb/s")):
        match = re.search(rf"^\s*{field}:\s*(-?\d+(?:\.\d+)?)", data, re.M)
        if match:
            lines.append(f"{label} · {match[1]} {unit}")
    return lines


def traffic(root, name):
    try:
        count = int((root / "statistics" / name).read_text())
        return f"{count / 2**30:.2f} GiB"
    except (OSError, ValueError):
        return "—"


def snapshot():
    dev, gateway = route()
    if not dev:
        return TITLE + "\n\nNie udało się ustalić trasy IPv4 do Cloudflare."
    root = Path("/sys/class/net") / dev
    lines = [TITLE, ""]
    if (root / "wireless").exists() or (root / "phy80211").exists():
        lines.extend(wifi(run("/usr/bin/iw", "dev", dev, "link")))
    else:
        lines.append("🔌 Ethernet" if dev.startswith(("en", "eth")) else "🔗 Inny interfejs")
    lines += ["", "📊 <b>Liczniki interfejsu</b>",
              "Pobrano · " + traffic(root, "rx_bytes"),
              "Wysłano · " + traffic(root, "tx_bytes"),
              "", "⏱ <b>Średni ping · straty (3 próby)</b>"]
    targets = TARGETS.copy()
    if gateway:
        try:
            ip = IPv4Address(gateway)
            if not (ip.is_multicast or ip.is_unspecified or ip.is_loopback):
                targets = {"Brama": str(ip), **targets}
        except ValueError:
            pass
    with ThreadPoolExecutor(max_workers=4) as pool:
        dns = pool.submit(lookup)
        for label, result in zip(targets, pool.map(ping, targets.values())):
            lines.append(f"{label} · {result}")
        lines.extend(["", "Rozwiązanie nazwy · " + dns.result()])
    lines.append(datetime.now().strftime("Pomiar · %d.%m %H:%M:%S"))
    return "\n".join(lines)
