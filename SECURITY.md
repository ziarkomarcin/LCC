# LCC security

## Current preview

The bot uses outbound HTTPS long polling. Setup checks for an existing webhook. The first human private sender with the random 64-bit pairing code becomes the owner. Keep the terminal and pairing message private. The working tree checks a five-minute deadline before polls, during retry handling and before accepting messages. Linux CLOCK_BOOTTIME includes suspend. A network call can delay exit beyond the deadline. The original preview checked only on message arrival.

Setup exclusively creates ~/.config/lcc/.env with mode 0600 and requests 0700 for a new LCC directory. The token is stored in plaintext. Existing permissions are not checked at startup. Other processes running as the same user may read these files. Setup now aborts if getpass warns that input may be visible.

Commands require a human sender whose ID matches both the private chat ID and the configured owner. There is no shell, Codex, system control or Docker integration. Status is a static bot response. Topic commands accept timestamps up to 120 seconds old or 10 seconds ahead. Basic replies have no age check.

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

The optional reporter uses the deprecated unauthenticated loopback endpoint /api/speedtest/latest. Local processes can read its response. A process impersonating the tracker on port 8765 could supply false measurements. LCC treats these as informational only, limits response size, ignores proxies and redirects, and forwards only validated metrics, timestamp and failure status. Never use these values to authorize operations.
