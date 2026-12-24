# LCC · Legion Control Center

I use the same laptop for gaming and running a small homelab on CachyOS. A scheduled speed test can saturate the connection in the middle of a match. LCC will let me switch those services on and off from Telegram or a local terminal.

**v0.2.0 preview** · Private Telegram report topics. It runs independently of Docker and never starts a speed test.

## Quick start on CachyOS

Use Python 3.10+ and Git. Create a dedicated bot with [@BotFather](https://t.me/BotFather) using `/newbot`. Keep the token private. Run as your normal user.

```bash
git clone --branch feature/private-topics https://github.com/ziarkomarcin/LCC.git "$HOME/LCC"
cd "$HOME/LCC"
python3 -I lcc.py setup
```

Setup stops if input cannot be hidden. Paste the token at the hidden prompt. Complete pairing within five minutes of code generation, including suspend time on Linux. Open the bot link printed by the terminal, tap Start and send the exact one-time `/pair ...` message privately. Wait for the terminal to confirm pairing. The setup process exits without sending a Telegram reply. Keep the checkout at `~/LCC` for the supplied unit.

```bash
install -Dm644 "$HOME/LCC/lcc.service" "$HOME/.config/systemd/user/lcc.service"
systemctl --user daemon-reload
systemctl --user enable --now lcc.service
systemctl --user status lcc.service --no-pager
```

Send `/ping` for a Pong, then `/status` for the bot version and online status. The service starts at user login. The laptop must be awake and connected. To start at boot before login, optionally enable lingering with `loginctl enable-linger "$USER"` (affects all your user services).

## Operations

- Logs: `journalctl --user -u lcc.service -n 30 --no-pager`
- Stop and disable: `systemctl --user disable --now lcc.service`
- Offline tests: `python3 -m unittest -v` from the checkout. The sample pairing code in test output is fake.
- If pairing stalls, check connectivity and make sure no other process polls the same bot. Ctrl+C cancels setup. For a new token, stop the service, remove the old local configuration, repeat setup and restart the service.

## Private report topics

Enable Topics for your dedicated bot in @BotFather. In your private chat with the paired bot:

1. Send `/topics` once. LCC creates Speedtest, Hardware and Alerts and stores each returned ID locally in `~/.config/lcc/topics-<bot>-<owner>.json`. Keep that file across upgrades to reuse existing topics.
2. Send `/test_reports`. Expect one labeled test in each topic and a delivery summary in the original conversation. No measurement runs.
3. To replace a deleted destination, open a new topic and send e.g. `/bind speedtest`. Available keys are `speedtest`, `hardware` and `alerts`. One topic can only serve one key.

Topic commands expire after two minutes. If a creation request times out, check Telegram before retrying. Bind any created but unsaved topic first to avoid duplicates. Reports never fall back to the main conversation. Ordinary replies follow the incoming thread.

The bot does not install Docker or change system startup. Local result reporting is opt-in. Only the LCC user service needs to run for commands. Check Docker service and socket autostart separately on the host.

## Planned profiles


- **Gaming** is the default after boot. The bot stays available while Speedtest Tracker and other optional services stay off.
- **Homelab** starts the services selected for that profile.
- Switching back to **Gaming** stops only services managed by LCC. The controller checks their state before confirming the switch.

Both interfaces will use the same controller. Local commands should work even when Telegram is unreachable.

## First milestones

- [x] **v0.1.0** · Respond to `/ping` and `/status` in the owner's private Telegram chat. Ignore other users and groups.
- [x] **v0.2.0 preview** · Route test reports to private topics. Owner confirmed live pairing, /ping, /status, topic creation and test delivery. Restart and deleted-topic recovery still need live checks.
- [ ] Add service isolation and an interactive menu.
- [ ] Control Docker on demand, then add Speedtest Tracker and hardware reports.

## Security design

The bot uses long polling and makes no Docker calls. A separate local controller will accept only predefined actions for explicitly configured services. Telegram messages must never be treated as shell commands.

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

The [schedule](https://docs.speedtest-tracker.dev/getting-started/environment-variables) follows clock boundaries. Switching modes may recreate the container and interrupt an active measurement. SQLite history lives in the lcc-speedtest project's history volume. Automatic restart is disabled. Stop before gaming or using metered data. No automatic gaming detection, wake-up handling or Telegram control is implemented. Measurements can saturate the link and share network data with external test providers. Manual startup and the loopback login page were verified. Dashboard login and a manual measurement were confirmed. Scheduled measurements and history retention across recreation still need live checks.

## Optional Telegram speed reports

After pairing and verifying the Speedtest topic with /test_reports, enable reporting as the same user as the bot:

```fish
touch ~/.config/lcc/speedtest.enabled
```

Remove that marker to disable reports. This setting does not start Docker or run a test. The bot checks the local Tracker legacy endpoint at most once every 55 seconds between long polls. The first check sends the latest result. Later checks send a changed result ID and timestamp only to the bound Speedtest topic. Reports include local time, download, upload and ping, or a failure notice. This endpoint lacks jitter and packet loss.

Only the newest result is available. Tests between checks can be missed during downtime. If delivery fails, the latest result is retried on a later check. A crash or lost acknowledgement during delivery can cause a duplicate. The last acknowledged result is recorded in ~/.config/lcc/speedtest.last. Use one paired bot per configuration directory.

Speed reports use a compact Telegram table with aligned values and a manual or scheduled label when available. Run `python3 -I -B lcc.py preview-speedtest` to resend the latest result to the bound topic without starting a measurement or changing delivery state.
