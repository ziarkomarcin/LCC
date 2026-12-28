"""On-demand Linux hardware snapshot. No background sampling."""
from meters import bar
from datetime import datetime
from html import escape
from pathlib import Path
import math
import shutil
import subprocess
import time

PROC = Path("/proc")
SYS = Path("/sys")


def read(path):
    try:
        return path.read_text().strip()
    except (OSError, UnicodeError):
        return ""


def cpu_sample():
    with (PROC / "stat").open() as f:
        counters = list(map(int, f.readline().split()[1:9]))
    return sum(counters), sum(counters[3:5])


def utilization(first, last):
    total = last[0] - first[0]
    idle = last[1] - first[1]
    if total <= 0 or not 0 <= idle <= total:
        return "—"
    return f"{100 * (total - idle) / total:.1f}%"


def cpu():
    first = cpu_sample()
    name = next((line.partition(":")[2].strip() for line in read(PROC / "cpuinfo").splitlines()
                 if line.startswith("model name")), "CPU")
    speeds = [int(value) for path in SYS.glob("devices/system/cpu/cpu[0-9]*/cpufreq/scaling_cur_freq")
              if (value := read(path)).isdigit()]
    time.sleep(0.25)
    frequency = f" · {sum(speeds) / len(speeds) / 1e6:.2f} GHz" if speeds else ""
    load = utilization(first, cpu_sample())
    return f"🧠 <b>{escape(name[:70])}</b>\nObciążenie · {load}{frequency}" + bar(load.removesuffix("%"))


def sensors():
    lines = []
    for chip in sorted(SYS.glob("class/hwmon/hwmon*")):
        name = read(chip / "name")
        if name in ("k10temp", "coretemp", "nvme"):
            temp = read(chip / "temp1_input")
            if temp.isdigit():
                label = "SSD NVMe" if name == "nvme" else "CPU"
                lines.append(f"🌡 {label} · {int(temp) / 1000:.1f} °C")
        if name == "yogafan":
            fans = [read(chip / f"fan{i}_input") for i in (1, 2)]
            lines.append("🌀 Wentylatory · " + " / ".join(v if v.isdigit() else "—" for v in fans) + " RPM")
    return "\n".join(lines) or "Sensory · brak odczytu"


def gpu():
    cards = [path for path in SYS.glob("class/drm/card[0-9]*/device")
             if read(path / "vendor") == "0x10de"]
    if len(cards) != 1:
        return "GPU · brak jednoznacznego odczytu NVIDIA"
    state = read(cards[0] / "power/runtime_status")
    if state != "active":
        return "💤 NVIDIA · uśpiona" if state == "suspended" else "NVIDIA · stan nieznany"
    result = subprocess.run(
        ["/usr/bin/nvidia-smi", "--query-gpu=name,temperature.gpu,utilization.gpu,memory.used,memory.total,power.draw",
         "--format=csv,noheader,nounits"], capture_output=True, check=True, timeout=2, text=True)
    name, temp, usage, used, total, watts = map(str.strip, result.stdout.split(","))
    def fmt(raw, digits=0):
        try:
            value = float(raw)
            if math.isfinite(value) and value >= 0:
                return f"{value:.{digits}f}"
        except ValueError:
            pass
        return "—"
    return (f"🎮 <b>{escape(name[:70])}</b>\n{fmt(temp, 1)} °C · {fmt(usage)}% · {fmt(watts, 1)} W" + bar(usage)
            + f"\nVRAM · {fmt(used)} / {fmt(total)} MiB" + bar(used, total))


def memory():
    fields = {line.split(":")[0]: int(line.split()[1]) for line in read(PROC / "meminfo").splitlines()
              if line.startswith(("MemTotal:", "MemAvailable:"))}
    total = fields["MemTotal"]
    used = total - fields["MemAvailable"]
    return f"🧩 RAM · {used / 2**20:.1f} / {total / 2**20:.1f} GiB · {used / total:.0%}" + bar(used, total)


def disk():
    usage = shutil.disk_usage("/")
    return f"💾 Dysk / · {usage.used / 2**30:.1f} / {usage.total / 2**30:.1f} GiB · {usage.used / usage.total:.0%}" + bar(usage.used, usage.total)


def uptime():
    minutes = int(float(read(PROC / "uptime").split()[0])) // 60
    return f"⏱ Uptime · {minutes // 60} h {minutes % 60} min"


def snapshot():
    lines = ["🖥 <b>Hardware Monitor</b>"]
    for label, fn in (("CPU", cpu), ("Sensory", sensors), ("GPU", gpu),
                      ("RAM", memory), ("Dysk", disk), ("Uptime", uptime)):
        try:
            lines.append(fn())
        except (OSError, subprocess.SubprocessError, ValueError, IndexError, KeyError, ArithmeticError):
            lines.append(label + " · brak odczytu")
    return "\n\n".join(lines) + datetime.now().strftime("\n\nOdczyt · %d.%m %H:%M:%S")
