# LCC security

## Current preview

The bot uses outbound HTTPS long polling. Setup checks for an existing webhook. The first human private sender with the random 64-bit pairing code becomes the owner. Keep the terminal and pairing message private. The working tree checks a five-minute deadline before polls, during retry handling and before accepting messages. Linux CLOCK_BOOTTIME includes suspend. A network call can delay exit beyond the deadline. The original preview checked only on message arrival.

Setup exclusively creates ~/.config/lcc/.env with mode 0600 and requests 0700 for a new LCC directory. The token is stored in plaintext. Existing permissions are not checked at startup. Other processes running as the same user may read these files. Setup now aborts if getpass warns that input may be visible.

Commands require a human sender whose ID matches both the private chat ID and the configured owner. The bot requests fixed systemd operations and has no shell interface, Codex integration or direct Docker socket access. Status is a static bot response. Topic commands accept timestamps up to 120 seconds old or 10 seconds ahead. Basic replies have no age check.

Topic mappings use distinct positive integer IDs scoped to bot and owner. Updates replace the local file atomically. A missing mapping or failed send does not trigger a retry in another chat or thread. A delivery summary can return to the requesting conversation. Saved IDs are not checked for deletion by /topics. Verify destinations with synthetic messages before sending sensitive information.

The supplied user unit sets NoNewPrivileges and UMask=0077. Its script path assumes a checkout under ~/LCC. It provides limited isolation. Running the script manually bypasses unit settings. The program does not enforce a non-root identity. Use an ordinary account.

## Remaining work

- Validate configuration ownership and permissions and check the paired bot identity on restart.
- Add rate limits and durable replay protection. Polling offsets are held in memory. An interruption before acknowledgement can repeat a command.
- Test partial topic creation, invalid state and API throttling. A timeout after remote creation can leave a topic without a saved mapping. Inspect and bind it before retrying.
- Restrict filesystem access and privileges. Keep Docker access in a separate controller with a closed operation list and explicit confirmation for destructive actions.

## Incident handling

Stop the affected LCC poller. Revoke a suspected exposed token through BotFather. Verify the bot identity and repeat pairing with a fresh token before resuming. Never post credentials, pairing messages, account IDs, raw logs or configuration in public issues. Report vulnerabilities privately to the maintainer using a verified private channel. Include sanitized reproduction steps and the affected revision.

## Local tracker prototype

Run tracker.py only from a reviewed checkout. Compose runs through interactive sudo and has host administrator privileges. Never grant this command passwordless sudo or invoke it from the bot. The independent tracker container has no Docker socket mount. The dashboard binds to IPv4 loopback and uses plain HTTP. Local processes can reach it. The initial credentials must be changed in the dashboard if exposed. Changing the bootstrap file alone cannot reset an existing database account.

The dedicated tracker.env contains plaintext secrets. Docker administrators can inspect container environment variables. Never share expanded Compose configuration, container inspection output or raw logs. The image tag is mutable and the local login page has been verified, with owner-confirmed authentication.

The optional reporter uses the deprecated unauthenticated loopback endpoint /api/speedtest/latest. Local processes can read its response. A process impersonating the tracker on port 8765 could supply false measurements. LCC treats these as informational only, limits response size, ignores proxies and redirects, and forwards only validated metrics, timestamp, scheduling and failure status, and a length-limited HTML-escaped server name. Never use these values to authorize operations.

Panel callbacks require the paired sender and a matching private chat. Schedule starts require a single-use random button value valid for 120 seconds. The newest selection menu invalidates older start buttons. Stop disables only the in-memory cycle. A result request always reloads the Speedtest binding. The panel has no Docker privileges. Its local token authorizes speedtests:run. Keep port 8765 under trusted control. An impersonating local process could capture this token while Tracker is down. Revoke the token in Tracker if exposure is suspected. Schedule hints are informational and cannot authorize operations.

Two optional root-owned system units run fixed isolated Python helpers. The polkit rule grants all processes belonging to the configured account permission to start the two fixed controller units. It cannot distinguish the Telegram bot from another process of that user. The bot itself requires an owner-only, single-use confirmation valid for 60 seconds. No Telegram input becomes a command argument. The helper uses the administrator-controlled Docker daemon, never Compose files from the checkout. Review existing restart policies before deployment. Controller installation and changes require separate administrative review.

The stop operation uses independent single-use confirmation, cancels the LCC timer and may interrupt a measurement. It does not remove volumes. A process using the same account can directly request the two systemd operations outside Telegram. The shared-engine checks cannot exclude races with a new workload starting between inspection and shutdown. Use this controller only on a trusted personal host.

Control Center buttons require the stored message and topic in the paired private chat. Topic bindings exclude that destination. Treat panel metadata as private and preserve it across upgrades.

AI Workspace uses fixed user systemd start and stop arguments, never a shell or the dev function. Confirmation expires after 60 seconds and is consumed once. The existing services retain their own network and authentication policies. The bot reads no workspace credentials and sends no application response bodies to Telegram. OpenAI reachability uses an unauthenticated GET to /v1/models.

Use a separate results:read token in results.token (0600). The client limits individual result responses to 64 KiB and statistics pages to 1 MiB, checks the connected loopback listener against Linux /proc/net/tcp for a root-owned socket and never follows redirects. This check is not cryptographic authentication. Missing or incompatible listener metadata disables enrichment. Do not expose raw API responses, which may contain network identifiers.

Hardware refresh requires the owner and either the saved Control Center or Hardware message. Sensor reads run as the user. The optional NVIDIA command has fixed arguments and a two-second timeout. Reports omit serial numbers, process lists and device identifiers. Review screenshots before publishing them.

Disk Health uses fixed sysfs paths and escapes device labels. The installed provider runs from a root-owned copy outside the checkout via isolated Python. It accepts no commands and returns only selected integer counters over an access-controlled Unix socket. Never grant the bot raw disk access. The socket accepts requests from any process running as the owner. The root helper retains CAP_SYS_ADMIN for NVMe ioctls and permits device access to nvme0. Review its code before installing and reinstall after updates.

Network Monitor accepts no user-supplied hosts. Only fixed public targets and the IPv4 gateway selected by the kernel are eligible. Reports omit addresses, SSIDs and raw command output. Public probes expose the source IP to their destinations.

Storage scans accept no paths from Telegram and return fixed labels only. Docker resource samples use systemd cgroups without exposing container IDs or adding socket access.
