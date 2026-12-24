# Changelog

Entries describe repository history. Version headings do not imply published GitHub releases.

## Unreleased

- Documented the verified local Tracker to private Telegram workflow, session commands and pending live checks.
- Format Telegram speed reports as compact aligned tables and add a local preview command.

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
