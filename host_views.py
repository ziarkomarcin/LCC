"""Read-only local storage and Docker cgroup snapshots."""
from meters import bar
from pathlib import Path
import re
import shutil
import subprocess
import time


def size(value):
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if value < 1024 or unit == "TiB":
            return f"{value:.1f} {unit}"
        value /= 1024


def storage(scan=False):
    lines = ["🗂 <b>Storage Analyzer</b>"]
    home = Path.home()
    for label, path in (("System /", Path("/")), ("Katalog domowy", home)):
        try:
            usage = shutil.disk_usage(path)
            lines.extend(["", f"<b>{label}</b> · {usage.used / usage.total:.0%} zajęte" + bar(usage.used, usage.total),
                          f"Wolne · {size(usage.free)} z {size(usage.total)}"])
        except (OSError, ZeroDivisionError):
            lines.append(label + " · brak danych")
    lines += ["", "Obie lokalizacje mogą współdzielić miejsce."]
    if scan:
        lines.extend(["", "<b>Wybrane katalogi · największe najpierw</b>", *folders(home)])
    else:
        lines += ["", "Skan obejmuje cache, kosz, pobrane, gry Steam i logi. Może obciążyć dysk."]
    return "\n".join(lines)


def folders(home):
    paths = {"Cache aplikacji": home / ".cache", "Kosz": home / ".local/share/Trash/files",
             "Pobrane": home / "Downloads", "Pobrane (PL)": home / "Pobrane", "Steam": home / ".local/share/Steam/steamapps",
             "Cache pacmana": Path("/var/cache/pacman/pkg"), "Dziennik": Path("/var/log/journal")}
    selected = {str(path): label for label, path in paths.items()
                if path.is_dir() and not path.is_symlink()}
    counts = {}
    partial = set()
    missing = []
    timed_out = []
    deadline = time.monotonic() + 6
    # Give the largest tree the remaining time after the smaller probes.
    for path, label in sorted(selected.items(), key=lambda item: item[1] == "Cache aplikacji"):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            timed_out.append(label)
            continue
        try:
            result = subprocess.run(
                ["/usr/bin/ionice", "-c", "3", "/usr/bin/du", "-sx", "-B1", "--", path],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                timeout=remaining if label == "Cache aplikacji" else min(remaining, 1.5), env={"LC_ALL": "C"})
            count, separator, _ = result.stdout.partition(b"\t")
            if not separator or not count.isdigit() or result.returncode not in (0, 1):
                missing.append(label)
                continue
            if result.returncode:
                partial.add(label)
            counts[label] = int(count)
        except subprocess.TimeoutExpired:
            timed_out.append(label)
        except (OSError, ValueError, subprocess.SubprocessError):
            missing.append(label)
    lines = []
    peak = max(counts.values(), default=0)
    for label, count in sorted(counts.items(), key=lambda item: -item[1]):
        suffix = " (odczyt częściowy)" if label in partial else ""
        lines.append(f"{label} · {size(count)}" + suffix + bar(count, peak))
    if peak:
        lines.append("Skala · największy wynik skanu = 100%")
    if timed_out:
        lines.append("⏱ Limit czasu · " + ", ".join(timed_out))
    if missing:
        lines.append("⚠️ Brak odczytu · " + ", ".join(missing))
    return lines + ["Pominięto brakujące katalogi i dowiązania."]


def read_number(path):
    try:
        return int(path.read_text())
    except (OSError, ValueError):
        return None


def cpu(path):
    try:
        return int(dict(line.split() for line in (path / "cpu.stat").read_text().splitlines())["usage_usec"])
    except (OSError, KeyError, ValueError):
        return None


def containers(root=Path("/sys/fs/cgroup/system.slice")):
    try:
        groups = sorted(p for p in root.iterdir() if re.fullmatch(r"docker-[a-f0-9]{64}\.scope", p.name))
    except OSError:
        return "Brak dostępu do liczników cgroup."
    if not groups:
        return "Brak widocznych kontenerów w system.slice."
    lines = [f"<b>Kontenery widoczne w systemd · {len(groups)}</b>"]
    start = time.monotonic()
    sample = [(p, cpu(p)) for p in groups[:10]]
    time.sleep(0.25)
    elapsed = (time.monotonic() - start) * 1_000_000
    readings = []
    for i, (path, before) in enumerate(sample, 1):
        after = cpu(path)
        memory = read_number(path / "memory.current")
        load = "—"
        if before is not None and after is not None and after >= before and elapsed > 0:
            load = f"{100 * (after - before) / elapsed:.1f}%"
        readings.append((i, load, memory))
    peak = max((memory or 0 for _, _, memory in readings), default=0)
    for i, load, memory in readings:
        ram = size(memory) if memory is not None else "—"
        lines.append(f"#{i} · CPU {load} · RAM {ram}" + bar(memory, peak))
    if peak:
        lines.append("Paski RAM · względem największego odczytu na liście.")
    lines.append("Do 10 pozycji · 100% CPU = jeden rdzeń. RAM obejmuje cache.")
    return "\n".join(lines)
