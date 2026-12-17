#!/usr/bin/env bash
# Install the wake-on-connect proxy on the control plane. As root, from this directory:
#
#   sudo bash install.sh --check   # tests and config parse; nothing installed
#   sudo bash install.sh           # install, enable, start
#
# Files: /opt/wake-proxy/wake-proxy.py (root 644), /etc/wake-proxy/wake-proxy.toml (root 644),
# /etc/systemd/system/wake-proxy.service. Firewall rules for who may reach the ports are a separate step.
# Undo: systemctl disable --now wake-proxy; rm -r /opt/wake-proxy /etc/wake-proxy/wake-proxy.toml
# /etc/systemd/system/wake-proxy.service; systemctl daemon-reload.
set -euo pipefail
DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
[ "$(id -u)" = 0 ] || { echo "run as root" >&2; exit 2; }
if [ "${1:-}" = --check ]; then
	python3 "$DIR/test_wake_proxy.py" 2>&1 | tail -1
	python3 -c "import tomllib,sys; c=tomllib.load(open(sys.argv[1],'rb')); print('config ok:', list(c['nodes']))" "$DIR/wake-proxy.toml"
	exit 0
fi
install -d -m 755 /opt/wake-proxy /etc/wake-proxy
install -m 644 "$DIR/wake-proxy.py" /opt/wake-proxy/
install -m 644 "$DIR/wake-proxy.toml" /etc/wake-proxy/wake-proxy.toml
install -m 644 "$DIR/wake-proxy.service" /etc/systemd/system/
systemctl daemon-reload
systemctl enable wake-proxy.service
systemctl restart wake-proxy.service
sleep 2
echo "== $(systemctl is-active wake-proxy.service)"
journalctl -u wake-proxy -n 3 -o cat --no-pager
