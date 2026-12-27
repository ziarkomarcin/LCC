"""One fixed read per socket activation. Return only numeric NVMe counters."""
import json
import subprocess

FIELDS = ("critical_warning", "percentage_used", "available_spare", "media_errors",
          "data_units_read", "data_units_written", "power_on_hours", "power_cycles",
          "unsafe_shutdowns")


def counters():
    result = subprocess.run(["/usr/bin/smartctl", "-j", "-A", "/dev/nvme0"],
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, timeout=3, env={"LC_ALL": "C"})
    if result.returncode < 0 or result.returncode & 7:
        return {}
    log = json.loads(result.stdout)["nvme_smart_health_information_log"]
    return {key: log[key] for key in FIELDS if type(log.get(key)) is int}


if __name__ == "__main__":
    try:
        print(json.dumps(counters()))
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, AttributeError):
        print("{}")
