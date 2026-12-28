# Changelog

## Unreleased
- Added shared text meters to resource, network, speed, timer and AI readiness views.
- Preserve partial folder sizes and give application cache the remaining scan budget.
- Added on-demand Storage Analyzer and Docker Dashboard previews to Control Center.
- Reorganized the project overview around common tasks and moved setup details to docs/setup.md.
- Added Duo brand assets, a README banner and the main branch CI badge.
- Added a GitHub Actions matrix for Python 3.12–3.14, syntax checks and selected Ruff rules.
- Added manual IPv4 diagnostics, Wi-Fi details and interface counters in Control Center.
- Added manual Disk Health in Control Center for nvme0. SMART counters require a separate provider via an optional systemd socket.
- Added a Hardware view in Control Center and a manual measurement button in both panels. Opening either panel takes no readings. The owner-only snapshot includes CPU, RAM, root storage, temperatures, fan speeds, uptime and optional active NVIDIA telemetry.
- Added confirmed single tests and rolling 24-hour and 7-day statistics in the Speedtest panel.
- Enrich Telegram speed reports with per-result jitter and packet loss using a dedicated read-only Tracker token.
- Added confirmed shutdown for Open WebUI and Open Terminal, with cancellation of pending browser launches.
- Open the local Open WebUI page in Firefox after confirmed AI Workspace startup and readiness.

- Added pinned AI Workspace status, local health checks, confirmed start and a credential-free OpenAI endpoint probe.

Entries describe repository history. Version headings do not imply published GitHub releases.

## 0.3.1-preview · Unreleased

- Pin one persistent Control Center message and edit it for navigation, status and service confirmations.
- Reject buttons outside the stored message and reserve the panel topic for controls.

## 0.3.0-preview · 2026-12-24

- Added a service menu, read-only status and confirmed Tracker shutdown with shared Docker checks.
- Added an optional on-demand system controller and confirmed Telegram start action for an existing manual Tracker container.

- Added Speedtest-only stop confirmations and optional private startup summaries once per Linux boot.
- Added a Telegram inline menu with immediate and recurring 30/60 minute tests and next planned test time to speed reports.

- Replaced code blocks with bilingual Telegram text, an escaped server name and explicit missing measurements.

- Documented the verified local Tracker to private Telegram workflow, session commands and pending live checks.
- Added a local report preview command.

- Added optional topic-only Telegram notifications for the latest local Tracker result. Verified delivery through the Telegram API.

- Added tracker.py on to enable hourly measurements by default. Manual mode remains unscheduled.

- Added an offline-tested local Compose CLI for Speedtest Tracker with manual, half-hourly and hourly modes. Validated all three modes with Compose config and confirmed manual startup and the login page on loopback. Dashboard login and a manual test were subsequently confirmed.

- Recorded owner confirmation of live pairing, basic replies, topic creation and test delivery on the preview.
- Refuse visible token input. Limit polling and retry waits to the remaining pairing window and count Linux suspend time. Added three offline tests.

- Added contributor instructions, development milestones, change history and security documentation.

## 0.2.0 preview · 2026-12-24 · c392c91

- Added /topics, /test_reports and /bind for Speedtest, Hardware and Alerts.
- Persisted distinct thread IDs per bot and owner. Routed replies to the incoming thread and limited the age of topic commands.
- Added seven offline topic tests. Live delivery was pending at this revision. The status command displays 0.2.0 without a preview suffix.

## 0.1.0 baseline · 2026-12-24 · c8d1e00

- Added private pairing, long polling and owner-only /start, /ping and /status commands.
- Added a systemd user unit and four offline tests.
