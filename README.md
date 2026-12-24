# LCC · Legion Control Center

I use the same laptop for gaming and running a small homelab on CachyOS. A scheduled speed test can saturate the connection in the middle of a match. LCC will let me switch those services on and off from Telegram or a local terminal.

**v0.2.0 preview** · Private Telegram report topics. It runs independently of Docker and never starts a speed test.

## Quick start on CachyOS

Use Python 3.10+ and Git. Create a dedicated bot with [@BotFather](https://t.me/BotFather) using `/newbot`. Keep the token private. Run as your normal user.

```bash
git clone https://github.com/ziarkomarcin/LCC.git "$HOME/LCC"
cd "$HOME/LCC"
python3 -I lcc.py setup
```

Paste the token at the hidden prompt. Open the bot link printed by the terminal, tap Start and send the exact one-time `/pair ...` message privately. Wait for the terminal to confirm pairing. The setup process exits without sending a Telegram reply. Keep the checkout at `~/LCC` for the supplied unit.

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

This preview does not install Docker, change system startup, or collect metrics. Only the LCC user service needs to run for commands. Check Docker service and socket autostart separately on the host.

## Planned profiles


- **Gaming** is the default after boot. The bot stays available while Speedtest Tracker and other optional services stay off.
- **Homelab** starts the services selected for that profile.
- Switching back to **Gaming** stops only services managed by LCC. The controller checks their state before confirming the switch.

Both interfaces will use the same controller. Local commands should work even when Telegram is unreachable.

## First milestones

- [x] **v0.1.0** · Respond to `/ping` and `/status` in the owner's private Telegram chat. Ignore other users and groups.
- [x] **v0.2.0 preview** · Route test reports to private topics. Live Telegram validation pending.
- [ ] Add service isolation and an interactive menu.
- [ ] Control Docker on demand, then add Speedtest Tracker and hardware reports.

## Security design

The bot uses long polling and makes no Docker calls. A separate local controller will accept only predefined actions for explicitly configured services. Telegram messages must never be treated as shell commands.

Keep bot tokens and account IDs in `~/.config/lcc/.env` (mode 0600). Never include them in commits, screenshots or logs.
