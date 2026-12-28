# Legion Control Center · Project context

Last reviewed on 2026-12-28 against [37b3032](https://github.com/ziarkomarcin/LCC/commit/37b3032) plus local storage cache and meter changes. The bot identifies itself as `0.3.1-preview`. AI Workspace is included in this commit and listed under Unreleased. Check Git history for subsequent changes.

## Start a session

1. Read [AGENTS.md](AGENTS.md) for collaboration rules and [SECURITY.md](SECURITY.md) for trust boundaries. Communicate in Polish and write project documentation in English.
2. Run the checks below from the checkout. Compare live branch tips with local history. Preserve uncommitted changes and keep private screenshots out of Git.
3. Identify the affected component below. Consult [README.md](README.md) for setup and [the operating workflow](docs/workflow.md) for session and recovery procedures. Check current code and installed units before deploying.

```fish
git status -sb
git diff --stat
git diff --cached --stat
git log -5 --oneline
git ls-remote --heads origin
systemctl --user is-active lcc.service open-webui.service open-terminal.service
systemctl is-active docker.service docker.socket
systemctl is-enabled docker.service docker.socket
```

These checks do not start Docker. Avoid Docker CLI queries when the socket could activate an idle engine. The project is designed for low idle load on a gaming laptop. Keep optional workloads off until requested.

## Architecture and ownership

| Component | Entry points | Behavior |
| --- | --- | --- |
| Telegram bot | [lcc.py](lcc.py), [lcc.service](lcc.service) | One unprivileged long poller per token. Pair a human owner in a matching private chat. |
| Panels and routing | [control_center.py](control_center.py), [panel.py](panel.py), [topics.py](topics.py) | Edit pinned messages in Control Center and AI Workspace. Validate sender, chat, thread and message before callbacks. Never redirect a failed report. |
| Notifications | [service_status.py](service_status.py), [speed_reports.py](speed_reports.py) | General receives a startup summary once per boot after login. Speedtest receives measurements and Tracker operation summaries. Hardware hosts the on-demand snapshot. Alerts is reserved. |
| Speedtest Tracker | [tracker.py](tracker.py), [Compose template](speedtest/compose.json) | Local Compose project lcc-speedtest, dashboard at 127.0.0.1:8765 and SQLite history in a named volume. Provision locally before using Telegram controls. |
| Service controller | [tracker_control.py](tracker_control.py), [controller/](controller/) | The bot requests fixed systemd operations via polkit. Root-owned helpers start an existing manual Tracker or stop it and check for other Docker consumers. The bot has no Docker socket access. |
| Session timer | [intervals.py](intervals.py) | A confirmed interval selection queues a test immediately, then every 30 or 60 minutes from activation. The scoped token permits speedtests:run. |
| AI Workspace | [workspace.py](workspace.py) | Independent user services. Open WebUI uses port 8080 and Open Terminal uses 8000. Confirmed start waits for WebUI health before requesting a Firefox tab. The OpenAI probe checks reachability only. |

## Deployment snapshot

The reference host uses CachyOS, KDE Plasma and Fish. Local main and GitHub main both pointed to 37b3032 at review. The observations below are a snapshot. Recheck them before acting.

- The user unit lcc.service was enabled and running. It loads Python from the checkout. The sample unit assumes ~/LCC. Verify the installed path before replacing it.
- Docker Engine and its socket were observed active with autostart disabled. Both LCC controller units were static and inactive between requests, as expected for oneshot units. Engine activity alone does not establish Tracker health or a running schedule.
- Open WebUI and Open Terminal were both active. The owner uses these services to work. Do not stop or restart them during development. The owner-facing stop button is a separate, explicitly confirmed operation.
- Keep secrets, pairing state, topic IDs and delivery markers under ~/.config/lcc outside Git. Never print their contents. Preserve this directory and the Tracker volume across upgrades.

## Deployment decisions

- **Code and running processes differ.** A Git update does not reload the bot. A checkout change affects its next start. Restarting lcc.service clears the in-memory timer, outstanding confirmations and pending browser launch. Warn the owner before disrupting a session.
- **Two schedulers exist.** Use Tracker manual mode for Telegram intervals. Local tracker.py on uses fixed hourly clock boundaries. Do not combine them. Stopping a session timer leaves Tracker available. Stopping Tracker may interrupt a measurement.
- **Controller updates are separate.** Review [the installer](controller/install.sh) and the system policy before privileged installation. A bot restart does not update root-owned copies. Keep autostart unchanged without explicit approval.
- **Delivery is best effort.** The legacy endpoint exposes only the latest result. Downtime can skip results. [result_metrics.py](result_metrics.py) enriches the selected result at delivery. Missing jitter and packet loss are displayed as unavailable. A missing acknowledgement can cause duplicate delivery.

## Verification and next work

Run both offline suites from the checkout. The last baseline was 100 tests passing per interpreter on Python 3.12 and 3.14. Compose validation can skip if the plugin is missing.

```fish
python3 -B -m unittest -v
/usr/bin/python3 -B -m unittest -v
git diff --check
```

Live checks covered Telegram pairing, pinned navigation, report receipt, Tracker controls, local AI health and Firefox launch. AI shutdown was tested with mocks. Avoid interrupting the owner's session to test it.

Disk Health was deployed from the feature branch. The owner-only socket is enabled, live SMART counters were verified and the Telegram menu was refreshed. The owner approved publication after rollout.

Network Monitor was deployed from the feature branch. Live Wi-Fi and IPv4 probes succeeded with NoNewPrivileges. Owner approved publication after Telegram rollout. Ethernet and VPN paths remain unverified.

CI runs on pushes and pull requests targeting main. Check hosted results with `gh run list --workflow ci.yml`.

Duo assets live in assets/brand. The README uses the rendered banner and a Mermaid architecture diagram. Module instructions live in docs/setup.md. The owner confirmed the Telegram avatar. The first hosted CI run passed on all three Python versions.

Storage Analyzer and Docker Dashboard were deployed from the feature branch. The local cache fix was deployed and verified against both caches. Confirm display in Telegram. Check both panels on the phone and verify live container metrics when Docker is next in use.

Shared meters deployed and the Control Center menu refreshed. The owner approved the meter layout.

Suggested next checks, subject to the owner's priorities:

1. Verify timed delivery over a full interval and suspend/resume behavior in an approved test window.
2. Review stale schedule hints, recovery after deleted panel messages and durable replay protection before expanding privileged controls.
3. Historical jitter and packet loss were verified using results:read. Rolling statistics were verified against historical results. The owner confirmed the new Speedtest panel works. Verify the next scheduled notification. Hardware pinning and repeat updates were verified. The manual-only UI was deployed and both panels refreshed without sampling. The owner confirmed the manual measurement workflow in Control Center. Keep continuous monitoring, profiles and automated alerts on the [roadmap](ROADMAP.md) until implemented.

After a deployment, update the review date, baseline revision, verified behavior and outstanding checks here. Record changes in [CHANGELOG.md](CHANGELOG.md). Keep private machine identifiers, screenshots and real measurement data out of this handoff.
