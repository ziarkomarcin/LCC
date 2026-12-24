# LCC · Legion Control Center

I use the same laptop for gaming and running a small homelab on CachyOS. A scheduled speed test can saturate the connection in the middle of a match. LCC will let me switch those services on and off from Telegram or a local terminal.

**Status** · Planning. No runnable release yet.

## How it should work

- **Gaming** is the default after boot. The bot stays available while Speedtest Tracker and other optional services stay off.
- **Homelab** starts the services selected for that profile.
- Switching back to **Gaming** stops only services managed by LCC. The controller checks their state before confirming the switch.

Both interfaces will use the same controller. Local commands should work even when Telegram is unreachable.

## First milestones

- [ ] **v0.1.0** · Respond to `/ping` and `/status` in the owner's private Telegram chat. Ignore other users and groups.
- [ ] **v0.2.0** · Report uptime, battery and memory usage on demand.
- [ ] **v0.3.0** · Start and stop Speedtest Tracker from the terminal and Telegram. Verify that it stays off after a reboot.
- [ ] **v0.4.0** · Add profile switching and Telegram buttons.

## Security design

The bot will use long polling and run without access to the Docker socket. A separate local controller will accept only predefined actions for explicitly configured services. Telegram messages must never be treated as shell commands.

Keep bot tokens and account IDs in a local `.env` file. Never include them in commits, screenshots or logs.
