"""Read-only local storage and Docker cgroup snapshots."""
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
            lines.extend(["", f"<b>{label}</b> · {usage.used / usage.total:.0%} zajęte",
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
    missing = []
    deadline = time.monotonic() + 6
    for path, label in selected.items():
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            missing.append(label)
            continue
        try:
            result = subprocess.run(
                ["/usr/bin/ionice", "-c", "3", "/usr/bin/du", "-sx", "-B1", "--", path],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True,
                timeout=min(remaining, 1.5), env={"LC_ALL": "C"})
            counts[label] = int(result.stdout.partition(b"\t")[0])
        except (OSError, ValueError, subprocess.SubprocessError):
            missing.append(label)
    lines = [f"{label} · {size(count)}" for label, count in
             sorted(counts.items(), key=lambda item: -item[1])]
    if missing:
        lines.append("⚠️ Limit czasu lub brak dostępu · " + ", ".join(missing))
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
    for i, (path, before) in enumerate(sample, 1):
        after = cpu(path)
        memory = read_number(path / "memory.current")
        load = "—"
        if before is not None and after is not None and after >= before and elapsed > 0:
            load = f"{100 * (after - before) / elapsed:.1f}%"
        lines.append(f"#{i} · CPU {load} · RAM {size(memory) if memory is not None else '—'}")
    lines.append("Do 10 pozycji · 100% CPU = jeden rdzeń. RAM obejmuje cache.")
    return "\n".join(lines)
