# LCC · Legion Control Center

I use the same laptop for gaming and running a small homelab on CachyOS. A scheduled speed test can saturate the connection in the middle of a match. LCC will let me switch those services on and off from Telegram or a local terminal.

**v0.3.1 preview** · A private Telegram panel for Speedtest Tracker, optional 30 or 60 minute schedules and on-demand service controls.

[Operating workflow and diagram](docs/workflow.md) · [Security](SECURITY.md) · [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md)

## Quick start on CachyOS

Use Python 3.10+ and Git. Create a dedicated bot with [@BotFather](https://t.me/BotFather) using `/newbot`. Keep the token private. Run as your normal user.

```bash
git clone https://github.com/ziarkomarcin/LCC.git "$HOME/LCC"
cd "$HOME/LCC"
python3 -I lcc.py setup
```

Setup stops if input cannot be hidden. Paste the token at the hidden prompt. Complete pairing within five minutes of code generation, including suspend time on Linux. Open the bot link printed by the terminal, tap Start and send the exact one-time `/pair ...` message privately. Wait for the terminal to confirm pairing. The setup process exits without sending a Telegram reply.

Start the bot in the foreground. Leave this terminal open and use a second terminal for Tracker. For a temporary user unit, follow the [session instructions](docs/workflow.md#start-a-session-after-login) instead.

```fish
python3 -I -B lcc.py
```

Send /ping and /status in the paired private chat. The laptop must be awake and connected.

## Login and stop notices

The optional lcc.service user unit enables a private General summary on the first successful bot start per Linux boot. It reports bot availability, LCC schedule state and local Tracker health separately. A bot restart clears the in-memory schedule. Docker and Tracker are independent and are never started by this check. See [login setup](docs/workflow.md#login-notifications).

The stop button sends confirmation only to the bound Speedtest topic. It stops LCC scheduling. An active measurement may finish and an independent Compose schedule remains unchanged.

## Operations

- Stop the foreground bot with Ctrl+C. For the temporary unit use `systemctl --user stop lcc-preview.service`.
- Offline tests: `python3 -m unittest -v` from the checkout. The sample pairing code in test output is fake.
- If pairing stalls, check connectivity and make sure no other process polls the same bot. Ctrl+C cancels setup. For a new token, stop the service, remove the old local configuration, repeat setup and restart the service.

## Private report topics

Enable Topics for your dedicated bot in @BotFather. In your private chat with the paired bot:

1. Send `/topics` once. LCC creates Speedtest, Hardware and Alerts and stores each returned ID locally in `~/.config/lcc/topics-<bot>-<owner>.json`. Keep that file across upgrades to reuse existing topics.
2. Send `/test_reports`. Expect one labeled test in each topic and a delivery summary in the original conversation. No measurement runs.
3. To replace a deleted destination, open a new topic and send e.g. `/bind speedtest`. Available keys are `speedtest`, `hardware` and `alerts`. One topic can only serve one key.

Topic commands expire after two minutes. If a creation request times out, check Telegram before retrying. Bind any created but unsaved topic first to avoid duplicates. Reports never fall back to the main conversation. Ordinary replies follow the incoming thread.

The bot does not install Docker or change system startup. Local result reporting is opt-in. Only the bot process needs to run for commands. Check Docker service and socket autostart separately on the host.

## Planned profiles


- **Gaming** is the default after boot. The bot stays available while Speedtest Tracker and other optional services stay off.
- **Homelab** starts the services selected for that profile.
- Switching back to **Gaming** stops only services managed by LCC. The controller checks their state before confirming the switch.

Both interfaces will use the same controller. Local commands should work even when Telegram is unreachable.

## First milestones

- [x] **v0.1.0** · Respond to `/ping` and `/status` in the owner's private Telegram chat. Ignore other users and groups.
- [x] **v0.2.0 preview** · Route test reports to private topics. Owner confirmed live pairing, /ping, /status, topic creation and test delivery. The bot was restarted successfully. Deleted-topic recovery still needs a live check.
- [x] **v0.3.0 preview** · Interactive menu, speed reports and guarded service controls.
- [ ] Extend service isolation and add hardware reports.

## Security design

The bot uses long polling and makes no Docker calls. The optional system controller accepts fixed startup and shutdown requests. Telegram messages must never be treated as shell commands.

Keep bot tokens and account IDs in `~/.config/lcc/.env` (mode 0600). Never include them in commits, screenshots or logs.

## Local Speedtest Tracker preview

This experimental CLI is separate from the Telegram bot. It requires a local system Docker Engine, Compose v2 or newer and sudo for Docker commands. No Docker group membership is needed. The CLI checks docker.service before contacting Docker. It does not install, start, enable or stop the engine. Start it separately only after reviewing the host and other container restart policies.

Run from the checkout as a normal user. Initialize once in a private terminal and choose a unique dashboard password. The initial account is admin@example.com. The application key and bootstrap password stay in ~/.config/lcc/tracker.env. Keep this file when upgrading.

```fish
python3 -I -B tracker.py init
python3 -I -B tracker.py manual
python3 -I -B tracker.py status
```

Open [the local dashboard](http://127.0.0.1:8765). Verify authentication and the absence of scheduled runs before enabling tests. The first launch downloads the [LinuxServer image](https://docs.linuxserver.io/images/docker-speedtest-tracker/). The latest tag is mutable. Compose reuses the cached image. Pin a verified digest before deployment.

| Command | Effect |
| --- | --- |
| `python3 -I -B tracker.py on` | Enable the default hourly schedule at minute 00 |
| `python3 -I -B tracker.py 30` | Start or switch to tests at minutes 00 and 30 |
| `python3 -I -B tracker.py 60` | Start or switch to hourly tests at minute 00 |
| `python3 -I -B tracker.py manual` | Keep the dashboard available with an empty schedule |
| `python3 -I -B tracker.py stop` | Stop only the tracker and preserve history |

The [schedule](https://docs.speedtest-tracker.dev/getting-started/environment-variables) follows clock boundaries. Switching modes may recreate the container and interrupt an active measurement. SQLite history lives in the lcc-speedtest project's history volume. Automatic restart is disabled. Stop before gaming or using metered data. Automatic gaming detection is pending. Measurements can saturate the link and share network data with external test providers. Manual startup and the loopback login page were verified. Dashboard login and a manual measurement were confirmed. Scheduled measurements and history retention across recreation still need live checks.

## Optional Telegram speed reports

After pairing and verifying the Speedtest topic with /test_reports, enable reporting as the same user as the bot:

```fish
touch ~/.config/lcc/speedtest.enabled
```

Remove that marker to disable reports. This setting does not start Docker or run a test. The bot checks the local Tracker legacy endpoint at most once every 55 seconds between long polls. The first check sends the latest result. Later checks send a changed result ID and timestamp only to the bound Speedtest topic. Reports include local time, download, upload and ping, or a failure notice. For jitter and packet loss, create a separate Tracker API token with only `results:read`. Save it privately in `~/.config/lcc/results.token` (regular file owned by the operator, mode 0600). Keep the scheduler token separate. LCC requests /api/v1/results/{id} only for a report or preview and checks that the result IDs match. Missing measurements or unavailable access leave the basic report intact. Zero is a valid measurement. The supported setup uses a root-owned Docker proxy listening on IPv4 loopback.

Only the newest result is available. Tests between checks can be missed during downtime. If delivery fails, the latest result is retried on a later check. A crash or lost acknowledgement during delivery can cause a duplicate. The last acknowledged result is recorded in ~/.config/lcc/speedtest.last. Use one paired bot per configuration directory.

Speed reports use regular Telegram text with bilingual labels, a separate server name, explicit missing values and a manual or scheduled label when available. Run `python3 -I -B lcc.py preview-speedtest` to resend the latest result to the bound topic without starting a measurement or changing delivery state.

## Telegram panel and session schedules

Send /menu or /start in the paired private chat. The first request creates a dedicated Control Center topic and pins one message. Subsequent requests reset that message to the home view. Open the topic to see it. Navigation, refresh and service confirmations edit the same message. Buttons in old menus are ignored. Service and speed reports continue to use Speedtest. Login summaries go to General.

Choose Harmonogram and press 30 min or 60 min within two minutes. The first request goes to Tracker immediately. Subsequent requests follow the selected interval from activation, independently of clock boundaries. Reports and the schedule view show the next planned time in Europe/Warsaw. Stop the LCC cycle before gaming. Stopping leaves any running measurement and the dashboard alone.

The Tracker must already run in manual mode. For a new installation create a Tracker API token with only speedtests:run and store it as a single line in ~/.config/lcc/speedtest.token (owner only, mode 0600). Never paste it into Telegram. The local Docker CLI's fixed clock schedule is a separate alternative. Do not mix the two schedulers.

Selecting the same active interval is idempotent. Allow 90 seconds after a request before switching or restarting. The session ends on bot restart or a failed recurring submission. Missed intervals over 60 seconds late are skipped. The bot needs a working Telegram connection for timely processing. The optional start controller is described below.

## Optional on-demand startup

After installing the [system controller](docs/workflow.md#on-demand-startup), open /menu, select Włącz Tracker and confirm within one minute. Wait for readiness in Speedtest before selecting a schedule. Starting the panel does not request a test. Stopping a measurement cycle leaves the dashboard and Docker running.

## Stop services from Telegram

Choose **Wyłącz Tracker** in /menu and confirm within 60 seconds. This cancels the LCC timer, stops the identified Tracker container and checks whether Docker can be stopped. An active measurement may be interrupted. The result appears in Speedtest. The bot, containerd and unrelated containers are left alone. Use **Odśwież status** for live engine, socket and panel status.

Use **Speedtest → Wyłącz cykl** to leave the dashboard running. **Harmonogram** opens interval selection. The controller installation requires an update when upgrading from the start-only version.

## Optional AI Workspace

Run `python3 -I -B lcc.py workspace` once after pairing and enabling private topics. This creates a pinned AI Workspace topic and refreshes Control Center. Open WebUI and Open Terminal are existing user services, independent of Docker. The AI start button requests only open-terminal.service and open-webui.service after confirmation. The separate stop button requires a single-use confirmation within 60 seconds. Save work first. Stopping both services can interrupt sessions and jobs. Firefox, LCC, Docker and autostart settings are left alone. Check the refreshed service state after the request.

LCC checks local systemd state and loopback /health responses on ports 8080 and 8000. With the topic configured, the bot checks approximately once a minute between Telegram polls and edits the panel on changes. Use Refresh for an immediate check. The OpenAI check runs during setup, at bot startup with the topic configured and on button requests. It tests HTTPS reachability without credentials or inference. A 401 means the endpoint answered. It cannot verify WebUI authentication, account limits, billing or model availability.

After a confirmed AI Workspace start, LCC waits up to 60 seconds for Open WebUI health and requests one Firefox tab at http://127.0.0.1:8080/ in the laptop's graphical user session. This also applies when the services are already active. Status refreshes and login do not open Firefox. The browser runs in a separate transient user unit. A timeout skips the tab.

## On-demand speed tools

Start Tracker in manual mode and open Speedtest in Control Center. **Wykonaj test** requests one test after a single-use 60-second confirmation. It leaves the session schedule unchanged and requires 90 seconds of separation from LCC requests and the next scheduled run. The normal reporter delivers the result to Speedtest when enabled.

**Statystyki** reads Tracker results on demand using results:read. It shows arithmetic means for download, upload and ping over rolling 24-hour and 7-day windows. The percentage compares the latest download to the mean of earlier samples within that window. Only completed samples with a timezone-aware Ookla timestamp and valid metrics count. LCC reads at most six pages of 100 results and rejects incomplete pagination. Telegram messages remain the human-readable history.

## On-demand Hardware Monitor

After /topics and /test_reports, run `python3 -I -B lcc.py hardware` once from the checkout. This pins an idle panel in the existing Hardware topic and refreshes Control Center. Open Hardware inside Control Center without sampling. Only “Wykonaj pomiar” takes a single snapshot. From Control Center the same result appears in both pinned panels. From Hardware only that topic updates. Both buttons share a five-second cooldown. The timestamp identifies the last snapshot. No background sensor loop runs.

Linux /proc supplies CPU utilization over a short sample, available memory and uptime. CPU frequency is the mean of available scaling_cur_freq readings. Disk usage covers the root filesystem. hwmon support includes k10temp, coretemp, NVMe and yogafan. NVIDIA readings require one recognized active NVIDIA DRM card and /usr/bin/nvidia-smi. Suspended or unknown runtime states skip that command. Missing sensors do not imply zero load. The power figure is GPU power only.

## Disk Health preview

Open Disk Health in Control Center and press Wykonaj odczyt. Opening the view does not sample the drive. Each request reads the nvme0 model, firmware, composite temperature and nvme0n1 namespace size from sysfs. Requests share a five-second cooldown. No self-test or benchmark runs.

SMART status remains unknown without the optional local provider. On a single-controller Linux host with smartctl, review the helper and units, then run `sudo ./controller/install-disk.sh` as the bot owner. This enables lcc-disk.socket at boot. To stop accepting requests run `sudo systemctl disable --now lcc-disk.socket`. The [NVMe health log](https://manpages.debian.org/experimental/libnvme-dev/nvme_smart_log-libnvme3.2.en.html) reports estimated endurance used, which can exceed 100%. Each reported data unit represents 512,000 bytes. A clear critical warning mask does not guarantee drive health.

## Network Monitor preview

Open Network Monitor in Control Center and choose Wykonaj diagnostykę. No probes run on opening the view. Each request uses iproute2 to select the IPv4 path to Cloudflare, reads interface counters (which can reset), and optionally uses iw for Wi-Fi link details. TX rate is a radio link rate, not measured internet throughput.

The bot runs three ICMP probes per destination via iputils ping (gateway if available, Cloudflare and Google). Missing replies can reflect filtering. The getent lookup of example.org includes local caching and process startup. A ten-second cooldown limits requests. Speedtest opens a separate menu without launching a bandwidth test.

## Continuous integration

[CI runs](https://github.com/ziarkomarcin/LCC/actions/workflows/ci.yml) check Python syntax and run the offline unit suite on Python 3.12, 3.13 and 3.14 on Ubuntu. The 3.14 job also runs selected Ruff checks. Pushes, pull requests targeting main and manual dispatch trigger the workflow. Jobs use read-only repository access and require no bot credentials. Live Telegram and host integration checks remain separate.
