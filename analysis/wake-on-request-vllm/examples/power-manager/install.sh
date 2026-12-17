#!/usr/bin/env bash
# Install the node's power manager. As root, from this directory:
#
#   sudo bash install.sh --check   # dry run: tests, one look as this user's root, nothing installed
#   sudo bash install.sh           # install, enable, start (in the MODE of power.conf)
#
# Files: /opt/node-power/{node-power.py,vllm-control.py} (root 644), /etc/node-power/power.conf (root 644;
# /etc/node-power/power.d/ for local additions, not touched here), /etc/systemd/system/node-power.service.
# Undo: systemctl disable --now node-power; rm -r /opt/node-power /etc/node-power/power.conf
# /etc/systemd/system/node-power.service; systemctl daemon-reload (power.d/ only if nothing else uses it).
set -euo pipefail
DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
[ "$(id -u)" = 0 ] || { echo "run as root" >&2; exit 2; }

if [ "${1:-}" = --check ]; then
	python3 "$DIR/test_power.py" 2>&1 | tail -1
	python3 "$DIR/node-power.py" --once --config "$DIR/power.conf"
	exit 0
fi

install -d -m 755 /opt/node-power /etc/node-power /etc/node-power/power.d
install -m 644 "$DIR/node-power.py" "$DIR/vllm-control.py" /opt/node-power/
install -m 644 "$DIR/power.conf" /etc/node-power/power.conf
install -m 644 "$DIR/node-power.service" /etc/systemd/system/
systemctl daemon-reload
systemctl enable node-power.service
systemctl restart node-power.service
sleep 3
echo "== $(systemctl is-active node-power.service)"
journalctl -u node-power -n 5 -o cat --no-pager
