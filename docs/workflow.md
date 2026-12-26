# Operating LCC and Speedtest Tracker

The operator creates Tracker locally. Tracker measures the connection and stores results. LCC reads the latest result and sends a compact message to the paired owner's Speedtest topic. An optional system controller supports startup and shutdown.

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

For a temporary session use the following user unit. Check for an existing bot first. A foreground bot or installed lcc.service must also be stopped before starting another poller.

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

🌐 **LCC · Speedtest**<br>
01.01.2026 · 14:00 · ręczny

Opóźnienie | **Ping:** 5 ms<br>
Zmienność | **Jitter:** brak danych<br>
Pobieranie | **Download:** 100.25 Mbps<br>
Wysyłanie | **Upload:** 22 Mbps<br>
Utrata pakietów | **Packet loss:** brak danych

Serwer | **Server:** Example ISP

The legacy endpoint omits jitter and packet loss. Before sending, result_metrics.py optionally retrieves ping.jitter in milliseconds and packetLoss in percent for that exact result using the read-only API token. The discovery endpoint exposes only the newest result, so downtime can cause missed reports. A lost acknowledgement can cause duplicate delivery. See [security limitations](../SECURITY.md).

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

Live checks covered pairing, private topics, local login, one manual measurement, owner-confirmed Telegram receipt and a report preview accepted by Telegram. The schedule configurations passed Compose validation. Timed runs, persistence across container recreation, recovery after suspend and deleted-topic recovery still need live verification.

## Check the next run

Open /menu and choose Harmonogram. The CLI records successful mode changes in ~/.config/lcc/speedtest.mode. This local hint can be stale after external changes. The next boundary is calculated at report delivery, including day and time zone. The Ostatni wynik button sends a fresh copy to Speedtest without initiating a measurement. Status bota checks responsiveness only.

## Start a Telegram interval

With Tracker in manual mode and the [scoped token configured](../README.md#telegram-panel-and-session-schedules), choose Harmonogram, then 30 or 60 minutes. The bot submits an immediate POST to /api/v1/speedtests/run. HTTP 201 means queued. The regular result reporter handles completion. During a cycle the next run shown is relative to the original button press. Stop with Wyłącz cykl LCC. Restarting the bot also clears the cycle. This leaves local Compose scheduling unchanged.

## Login notifications

Choose one poller. The persistent systemd user unit sets LCC_BOOT_NOTICE=1. Before enabling it, ensure ExecStart points at the reviewed checkout. The sample assumes ~/LCC. Stop the temporary poller before starting lcc.service. Enabling the unit changes login behavior and requires operator approval. Leave lingering and Docker autostart unchanged.

The bot uses the Linux boot ID in a local startup.last marker after successful delivery. Failed sends retry on a subsequent polling cycle after at least a minute. A missing acknowledgement or failed marker write can cause a repeat. General receives a summary without a topic ID. The panel check uses the loopback health endpoint. An unreachable panel cannot establish whether the container is stopped.

Check with `systemctl --user is-enabled lcc.service` and `systemctl --user is-active lcc.service`. To undo login startup and stop the bot, run `systemctl --user disable --now lcc.service`. Never run two pollers for the same token.

## On-demand startup

Provision the container once via tracker.py manual. The controller starts the existing container and cannot create it. Review controller/ and the system policy with the operator before running `bash controller/install.sh` as the normal account. Installation requires administrative authorization. Restarting lcc.service resets the session schedule. Neither the system controller nor Docker needs to be enabled at login.

The confirmation calls systemctl start lcc-tracker-start.service. Docker pulls in its socket through the host unit dependency. The oneshot checks the Compose labels, image reference, restart policy, empty built-in schedule and loopback port binding. It starts the matching container by ID only if stopped, then checks the HTTP health endpoint. A failed operation may leave the engine running. Inspect the host before shutting it down. Other containers can start according to their existing restart policies.

To revoke access, remove the installed 49-lcc-tracker.rules from /etc/polkit-1/rules.d. Remove /etc/systemd/system/lcc-tracker-start.service and /usr/local/lib/lcc/start_tracker.py after the oneshot exits and run systemctl daemon-reload as administrator. This does not stop any containers.

## Guarded shutdown

The root-owned lcc-tracker-stop.service has no dependency on Docker, so a shutdown request does not activate a stopped engine. When Docker is running the helper requires a single matching Compose container, expected image reference and restart policy. It addresses that container by full ID. The volume is preserved.

The engine stays up if another container exists (including stopped containers), reverse systemd dependencies are detected, Swarm is enabled, or a connected local API socket is detected. Failed checks abort shutdown. These checks are snapshots. Do not request shutdown during builds or concurrent changes on a shared daemon. Verify the summary in Speedtest. The bot remains active. Removing the controller also requires removing lcc-tracker-stop.service and /usr/local/lib/lcc/stop_tracker.py.

## Persistent Control Center

The first /menu creates a private topic, saves its ID, sends one home message and pins it. State is stored outside Git as ~/.config/lcc/panel-<bot>-<owner>.json with mode 0600. Keep it across upgrades. The bot restores the same message on restart. A manual refresh, completed operation or new result updates the status. Confirmation and interval selection screens stay in place while awaiting input. External changes may require a manual refresh.

Home → Speedtest → Harmonogram → Wstecz returns to Speedtest. Menu główne cancels pending confirmations. The latest result button delivers a report only to Speedtest. If an edit fails the bot does not send a replacement elsewhere. If the panel is unpinned, pin the same message manually. Deleted topics and messages require manual recovery.
