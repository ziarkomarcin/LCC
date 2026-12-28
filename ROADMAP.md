# LCC roadmap

## Current priorities

1. Network Monitor preview published.
2. Maintain GitHub Actions checks for Python 3.12–3.14.
3. Validate Storage Analyzer and Docker Dashboard previews on the host.
4. Review the Duo README and architecture diagram, then add privacy-reviewed screenshots.

Defer additional modules and profiles until these priorities are reviewed.

Versions describe milestones. The v0.3.0 preview includes early controller and Tracker features from later milestones. Release publication is tracked separately.

| Version | Scope | Status |
| --- | --- | --- |
| 0.1.0 | Pair one owner, poll Telegram, answer basic commands | Historical baseline |
| 0.2.0 | Private Speedtest, Hardware and Alerts test messages | Preview on feature/private-topics, live creation and delivery confirmed |
| 0.2.1 | Harden pairing, command processing and the systemd user unit | Pairing hardening in progress |
| 0.3.0 | Inline keyboard, help and authenticated callbacks | Panel and session schedule preview, help pending |
| 0.4.0 | Restricted controller for Docker Engine and socket, dependency checks | Start and guarded shutdown prototype |
| 0.5.0 | Manage explicitly selected Compose services and preserve unrelated workloads | Planned |
| 0.6.0 | Speedtest Tracker, history, alerts and daily summaries | Manual measurement and Telegram delivery verified, scheduling checks pending |
| 0.7.0 | On-demand hardware, temperature and network observations | Hardware and Disk Health previews, SMART deployed, manual network preview |
| 0.8.0 | Battery monitoring and alerts | Planned |
| 0.9.0 | Profiles, automation and suspend/resume handling | Planned |
| 1.0.0 | Stable installer, upgrade and recovery documentation | Planned |

## Validate the preview

The owner confirmed pairing, /ping, /status, /topics and /test_reports. Repeat creation, restart and failure recovery remain unconfirmed on Telegram.

1. Confirm the preview checkout and a private terminal with hidden input. Create a dedicated bot through BotFather, enable private topics and pair locally. Use one foreground poller without installing a service.
2. Check /start, /ping and /status. Verify that unauthorized messages get no response where a second account is available.
3. Run /topics twice. Verify three destinations and no duplicates. Run /test_reports and check each label and the summary in the originating conversation.
4. Restart the foreground process and repeat. Test a deleted test destination, verify no report appears elsewhere and use /bind in a replacement topic. Record sanitized results and any untested cases.

## Before system control

Fix checkout discovery and validate login behavior only after approval. Test idle pairing expiry, suspend, repeated updates, malformed state, API failures and throttling. Require confirmation for potentially destructive operations. Keep future local and Telegram interfaces behind the same controller.

## Operating targets

Gaming keeps optional modules off. Work permits selected monitors. Homelab enables selected services and reporting. Powersave minimizes activity while retaining Telegram access. Apply the gaming restriction before adding any scheduled tests.

Speed tests should start manually or on an explicit 30 or 60 minute schedule. Track interface, download, upload, latency and available jitter and loss data. Compare with historical averages. Avoid catch-up bursts after sleep.

Add Network, Battery, Docker, Daily Reports, System Logs and Updates destinations as modules arrive. Reserve General for ordinary interaction. Never use it as an automatic backup for reports.
