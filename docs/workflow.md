# Operating LCC and Speedtest Tracker

The operator starts Tracker locally. Tracker measures the connection and stores results. LCC reads the latest result and sends a compact message to the paired owner's Speedtest topic. Telegram has no Docker control commands.

```mermaid
flowchart LR
    CLI["tracker.py"] -->|sudo docker compose| T["Speedtest Tracker"]
    UI["Local dashboard"] -->|Manual test| T
    T -->|SQLite| V[("history volume")]
    B["LCC user bot"] -->|GET latest on loopback| T
    T -->|Result| B
    B -->|HTTPS sendMessage| S["Private Speedtest topic"]
```

## First setup

1. Follow [pairing and topic setup](../README.md#quick-start-on-cachyos). Run one bot process per token. Verify /ping, /topics and /test_reports in the paired private chat.
2. Install Docker Engine and the Compose plugin separately. Check existing workloads and restart policies before starting the engine. From the repository root, run `python3 -I -B tracker.py init` once as the normal user. Enter the dashboard password only in a private terminal.
3. Follow the session steps below. Sign in at [the local dashboard](http://127.0.0.1:8765/admin/login) with the initial account `admin@example.com` and your chosen password.
4. Enable notifications with `touch ~/.config/lcc/speedtest.enabled`. This persists across bot restarts. An existing latest result may be sent immediately. Remove only this marker to disable automatic delivery.

## Start a session after login

The verified setup uses a temporary user unit. Check for an existing bot first. A foreground bot or installed lcc.service must also be stopped before starting another poller.

```fish
systemctl --user is-active lcc-preview.service lcc.service
# Only when no bot is running, from the checkout
systemd-run --user --collect --unit=lcc-preview -p NoNewPrivileges=yes -p UMask=0077 /usr/bin/python3 -I -B "$PWD/lcc.py"
```

The bot works independently of Docker. To use Tracker, check the engine and socket first. Starting Docker may restart unrelated containers. Skip the start command if the engine is already active.

```fish
systemctl is-active docker.service docker.socket
sudo systemctl start docker.service
python3 -I -B tracker.py manual
python3 -I -B tracker.py status
```

None of these commands enables autostart. The supplied permanent unit assumes a checkout at ~/LCC. The temporary unit uses the current checkout and must be started again after reboot.

## Measure and notify

- **One measurement** — use the dashboard when the connection is free. A speed test can saturate the link.
- **Hourly** — run `python3 -I -B tracker.py on` for minute 00 of each hour. The explicit 60 mode is equivalent.
- **Half-hourly** — run `python3 -I -B tracker.py 30` for minutes 00 and 30.
- **Pause scheduling** — return to manual mode. Wait for any active test to finish before changing modes.

Between Telegram long polls, LCC checks the marker at most once every 55 seconds. When enabled it reads `GET http://127.0.0.1:8765/api/speedtest/latest`. The bot validates the fields, compares the ID and timestamp with the last acknowledged result, reloads the topic mapping and sends only to Speedtest. It records the new delivery state after Telegram accepts the message.

A synthetic example of the Telegram message follows.

```text
🌐 LCC · Speedtest
01.01.2026 · 14:00 · ręczny

Pobieranie  100,25 Mb/s
Wysyłanie    22,00 Mb/s
Ping          5,00 ms
```

The legacy endpoint omits jitter and packet loss. It exposes only the newest result, so downtime can cause missed reports. A lost acknowledgement can cause duplicate delivery. See [security limitations](../SECURITY.md).

## Verify and troubleshoot

| Symptom | Check |
| --- | --- |
| Bot silent | Check the active user unit and /ping. Ensure only one process polls Telegram. |
| Dashboard unavailable | Check docker.service and tracker.py status. The panel binds to IPv4 loopback on port 8765. |
| No new report | Check the marker, the latest dashboard result and /test_reports. An unchanged result is skipped. |
| Missing topic | In a replacement topic send /bind speedtest. Reports never fall back to General. |
| Need to verify formatting | Run `python3 -I -B lcc.py preview-speedtest` to resend the latest result once, even with automatic reporting disabled. This leaves the delivery marker unchanged. |

## End a session

Run `python3 -I -B tracker.py stop` to stop only Tracker. SQLite history stays in the Compose volume mounted at /config. Do not remove the volume. The bot and Docker Engine remain available. Check unrelated workloads before considering any engine shutdown. To stop the temporary bot separately, use `systemctl --user stop lcc-preview.service`.

## Validation boundary

Live checks covered pairing, private topics, local login, one manual measurement, owner-confirmed Telegram receipt and a table preview accepted by Telegram. The schedule configurations passed Compose validation. Timed runs, persistence across container recreation, recovery after suspend and deleted-topic recovery still need live verification.
