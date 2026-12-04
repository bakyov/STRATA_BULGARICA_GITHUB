#!/usr/bin/env bash
set -euo pipefail
[[ $EUID = 0 ]] || { echo 'Run with sudo'; exit 1; }
SRC=$(cd "$(dirname "$0")/.." && pwd)
APP=/opt/strata; DATA=/var/lib/strata
apt-get update && apt-get install -y python3 rsync util-linux ca-certificates
id strata >/dev/null 2>&1 || useradd --system --home-dir "$DATA" --shell /usr/sbin/nologin strata
install -d -m 0755 "$APP"; install -d -o strata -g strata -m 0700 "$DATA" "$DATA/backups"
systemctl stop strata-collect.timer strata-collect.service strata-web.service strata-backup.timer strata-backup.service 2>/dev/null || true
# Preserve state and existing generated snapshots on updates.
rsync -a --exclude runtime --exclude __pycache__ --exclude .git --exclude site/data/ --exclude engine/state.json "$SRC/" "$APP/"
mkdir -p "$APP/site/data"
rsync -a --ignore-existing "$SRC/site/data/" "$APP/site/data/"
[ -e "$APP/engine/state.json" ] || cp "$SRC/engine/state.json" "$APP/engine/state.json"
chown -R root:root "$APP"; chmod -R a+rX "$APP"
chown -R strata:strata "$APP/site/data"
chmod -R u+rwX "$APP/site/data"
install -m 0755 "$APP/vps/strata-cli" /usr/local/bin/strata
install -m 0644 "$APP/vps/strata-collect.service" "$APP/vps/strata-collect.timer" "$APP/vps/strata-web.service" "$APP/vps/strata-backup.service" "$APP/vps/strata-backup.timer" /etc/systemd/system/
systemctl daemon-reload
runuser -u strata -- env STRATA_DATA="$DATA" python3 "$APP/vps/strata.py" init
systemctl enable --now strata-web.service strata-collect.timer strata-backup.timer
systemctl start --no-block strata-collect.service
printf '\nSTRATA installed. Site is private on 127.0.0.1:8080. Use an SSH tunnel.\nRun: sudo strata status\n'
