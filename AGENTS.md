# Working on Legion Control Center

LCC is a public Linux operations portfolio project for a laptop used for gaming. Keep the idle bot small. Prefer standard library modules, long polling and on-demand work. Avoid background measurements and unnecessary dependencies.

## Collaboration

- Read [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) at the start of each session. Refresh its deployment snapshot and outstanding checks after relevant changes.

- Speak Polish with the owner. Explain key mechanisms and tradeoffs. Write technical documentation and code comments in English. Guide setup one step at a time and wait for confirmation of manual steps.
- Before editing, inspect Git status, local changes, branch history and live GitHub branch tips. Distinguish cached references from verified remote state. Preserve user changes. Never force push.
- Work in small roadmap increments. Use Semantic Versioning and Conventional Commits. Update README.md and CHANGELOG.md with behavior changes. Keep security claims and roadmap status accurate.
- Run offline unit tests with `python3 -B -m unittest -v`. Check the system Python and uv-managed Python when available. Add regression tests for changed behavior. Report test results and changes before every commit. Obtain explicit approval for commits, pushes, merges and releases.
- Target portable Linux installations. The development host uses CachyOS, KDE Plasma, Fish and Python 3.12/3.14. Provide Fish-compatible commands. Avoid fixed checkout paths.

## Operational boundaries

- Leave Legion AI Workspace, its dev commands, Open WebUI and Open Terminal untouched. Never stop unrelated containers. Never change autostart without presenting a plan and receiving approval. Do not enable lingering by default.
- Only the user bot should eventually start at login. Docker Engine, its socket, Speedtest Tracker and monitors should default to off. Never schedule speed tests during gaming. Check unrelated workloads and dependencies before any Docker shutdown. Bind management panels to loopback by default.
- Run unprivileged. Never weaken host protections, grant the bot Docker socket access, expose an administration port or connect Telegram to Codex or a shell. Use a separate least-privilege controller for future allowlisted service actions.
- Never inspect or display private configuration contents, credentials, SSH keys or real pairing codes. Keep secrets outside Git and logs. Use synthetic fixtures. Enter tokens only through a trusted local hidden prompt.
- Require the paired human sender and matching private chat for every operation, including future buttons. Validate parameters. Never redirect a failed report. Require freshness, replay protection, rate limits and appropriate confirmation before enabling system control. See SECURITY.md.
