#!/usr/bin/bash
# Run as the normal operator from a reviewed checkout.
set -euo pipefail
cd "$(dirname "$0")"
account=$(id -un)
[[ $UID != 0 && $account =~ ^[a-z_][a-z0-9_-]*$ ]]
tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT
sed "s/@USER@/$account/g" lcc-tracker.rules.in > "$tmp"
sudo -v
sudo install -D -o root -g root -m 0644 start_tracker.py /usr/local/lib/lcc/start_tracker.py
sudo install -o root -g root -m 0644 lcc-tracker-start.service /etc/systemd/system/
sudo install -o root -g root -m 0644 stop_tracker.py /usr/local/lib/lcc/stop_tracker.py
sudo install -o root -g root -m 0644 lcc-tracker-stop.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo install -o root -g root -m 0644 "$tmp" /etc/polkit-1/rules.d/49-lcc-tracker.rules
echo "LCC: controller installed."
