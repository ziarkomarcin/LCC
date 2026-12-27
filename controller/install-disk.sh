#!/bin/sh
set -eu
PATH=/usr/bin:/bin
export PATH
cd "$(dirname "$0")"
owner=${PKEXEC_UID:-${SUDO_UID:-}}
case "$owner" in ''|*[!0-9]*|0) echo "Run via sudo or pkexec as the bot owner" >&2; exit 1;; esac
test "$(id -u)" = 0
test -c /dev/nvme0
test -x /usr/bin/smartctl
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
sed "s/@OWNER@/$owner/" lcc-disk.socket > "$tmp/lcc-disk.socket"
install -m 0644 lcc-disk@.service "$tmp/"
systemd-analyze verify "$tmp/lcc-disk.socket" "$tmp/lcc-disk@.service"
install -D -o root -g root -m 0644 disk_smart.py /usr/local/libexec/lcc-disk-smart.py
install -o root -g root -m 0644 "$tmp"/lcc-disk* /etc/systemd/system/
systemctl daemon-reload
systemctl enable lcc-disk.socket
systemctl restart lcc-disk.socket
