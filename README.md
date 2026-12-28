# ![LCC — Legion Control Center](assets/brand/banner.png)

[![CI](https://github.com/ziarkomarcin/LCC/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ziarkomarcin/LCC/actions/workflows/ci.yml)

**A private Telegram control panel for a Linux laptop that doubles as a homelab.**

[Quick start](#quick-start-on-cachyos) · [Module setup](docs/setup.md) · [Operating guide](docs/workflow.md) · [Security](SECURITY.md) · [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md)

I built LCC because I play games and run services on the same laptop. A speed test can saturate the connection mid-match. From my phone I can check the next run, cancel the schedule and shut down Tracker without losing its history.

**v0.3.1 preview** · Developed on CachyOS with KDE Plasma and Fish. The Telegram interface uses Polish labels. Automatic game detection and profiles are still [planned](ROADMAP.md).

## From the phone

One pinned message in **Control Center** changes as you navigate. Speed reports go to the Speedtest topic. A missing destination blocks delivery instead of sending the report to another conversation.

| What I want to know | Where I look | What happens |
| --- | --- | --- |
| Is the delay local or upstream? | [Network Monitor](docs/setup.md#network-monitor-preview) | Compare three pings each to the gateway when available, Cloudflare and Google. Check Wi-Fi signal and link rate. |
| Is the connection slower than usual? | [Speedtest](docs/setup.md#on-demand-speed-tools) | Compare a recent result with 24-hour and 7-day averages, or confirm a one-off test. |
| Is the laptop running hot? | [Hardware](docs/setup.md#on-demand-hardware-monitor) | Sample CPU, RAM, temperatures and fans. Read NVIDIA telemetry only when the GPU is active. |
| Where is disk space going? | [Storage Analyzer](docs/setup.md#storage-analyzer) | Check capacity or request a bounded scan with partial results marked. |
| What is Docker using? | [Docker Dashboard](docs/setup.md#docker-dashboard) | Check engine, socket and Tracker status and sample visible container CPU and memory. |
| Is the SSD reporting errors? | [Disk Health](docs/setup.md#disk-health-preview) | Read NVMe temperature and, with the optional helper, wear estimates, media errors and critical warnings. |
| Can I stop Tracker safely? | [Service controls](docs/workflow.md#guarded-shutdown) | Stop Tracker after confirmation. The controller checks for other Docker workloads before stopping the engine. |
| Is my local workspace ready? | [AI Workspace](docs/setup.md#optional-ai-workspace) | Check Open WebUI and Open Terminal, confirm start or stop, and open Firefox after WebUI responds. |

Hardware, disk and network diagnostics run on request. Optional Tracker reporting and Workspace health checks poll local endpoints when configured. The laptop must be awake and online to respond.

Ten-segment bars summarize existing readings. Folder sizes and container memory use the largest displayed reading as the reference. [Scale guide](docs/setup.md#reading-the-bars)

## Architecture

```mermaid
flowchart TD
    Owner["Paired owner"] <--> TG["Private Telegram chat"]
    Bot["LCC · Python user service"] <-->|Outbound HTTPS long polling| TG
    Bot --> Local["Linux sensors and network tools"]
    Bot --> User["User systemd · AI Workspace"]
    Bot -->|Unix socket| Disk["Optional NVMe helper"]
    Bot -->|Fixed actions via polkit| Controller["System service controller"]
    Controller --> Docker["Docker Engine"]
    Docker --> Tracker["Speedtest Tracker"]
    Bot -->|Loopback HTTP| Tracker
```

The bot runs as a regular user. It checks both the sender and private chat, accepts predefined operations and needs no inbound administration port. The optional system controller handles privileged Docker operations separately. The bot needs no Docker socket access. Review the [trust boundaries](SECURITY.md) before installing helpers.

## Quick start on CachyOS

For the basic panel, use Git, Python 3.12–3.14 and a dedicated bot created through [BotFather](https://t.me/BotFather). Enable private topics for that bot. Docker is optional.

```fish
git clone https://github.com/ziarkomarcin/LCC.git "$HOME/LCC"
cd "$HOME/LCC"
python3 -I lcc.py setup
```

1. Enter the token at the hidden terminal prompt. Send the one-time pairing message to the bot privately within five minutes. Wait for confirmation in the terminal.
2. Run `python3 -I -B lcc.py` and leave it running. Use one polling process per token.
3. Send `/ping`, then `/topics` and `/test_reports`. These checks do not start a speed test.
4. Send `/menu` and open the pinned message in Control Center. Try **Network Monitor → Wykonaj diagnostykę** for a short IPv4 check.

See [setup and module requirements](docs/setup.md) for individual tools, optional login startup and topic recovery. Keep credentials and pairing state outside the checkout.

## Before gaming

**Wyłącz cykl** cancels the Telegram timer. It leaves Tracker running and lets a current measurement finish. **Wyłącz Tracker** requests a confirmed service shutdown and can interrupt a measurement.

For [Telegram intervals](docs/setup.md#telegram-panel-and-session-schedules), keep Tracker in manual mode. Choosing 30 or 60 minutes queues a test immediately. Restarting LCC clears this timer. A separate [Compose schedule](docs/setup.md#local-speedtest-tracker-preview) follows clock boundaries and survives a bot restart. Use only one scheduler.

## Continuous integration

[CI runs](https://github.com/ziarkomarcin/LCC/actions/workflows/ci.yml) check Python syntax and run the offline unit suite on Python 3.12, 3.13 and 3.14 on Ubuntu. The 3.14 job also runs selected Ruff checks. Pushes, pull requests targeting main and manual dispatch trigger the workflow. Jobs use read-only repository access and require no bot credentials. Live Telegram and host integration checks remain separate.

Run the same unit suite locally from the checkout with `python3 -B -m unittest -v`. The tests use synthetic pairing data. See the [operating guide](docs/workflow.md#validation-boundary) for checks that require a live host.
