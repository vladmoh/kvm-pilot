#!/bin/sh
set -eu

KVM_HOST="${KVM_HOST:-192.168.68.62}"
REMOTE_HOST="root@${KVM_HOST}"
REMOTE_GLWEB_DIR="/usr/share/kvmd/glweb"
REMOTE_EXTRAS_DIR="/usr/share/kvmd/extras/hover-scanner"
REMOTE_INDEX_PATH="${REMOTE_GLWEB_DIR}/index.html"
REMOTE_BACKUP_PATH="${REMOTE_GLWEB_DIR}/index.html.hover_scanner.bak"
REMOTE_BRIDGE_TAG='<script src="./hover-scanner-bridge.js"></script>'
REMOTE_SETTINGS_PATH="/etc/kvmd/user/hover-scanner-settings.json"
REMOTE_ENV_PATH="/etc/kvmd/user/hover-scanner.env"
REMOTE_DIR="/opt/kvm-pilot"
LOCAL_WEB_DIR="web/hover_scanner"

log() {
    printf '%s\n' "$1"
}

log "Copying Hover Scanner admin assets to ${REMOTE_HOST}:${REMOTE_GLWEB_DIR}"
scp "${LOCAL_WEB_DIR}/index.html" "${REMOTE_HOST}:${REMOTE_GLWEB_DIR}/hover-scanner.html"
scp "${LOCAL_WEB_DIR}/hover-scanner.css" "${REMOTE_HOST}:${REMOTE_GLWEB_DIR}/hover-scanner.css"
scp "${LOCAL_WEB_DIR}/hover-scanner.js" "${REMOTE_HOST}:${REMOTE_GLWEB_DIR}/hover-scanner.js"
scp "${LOCAL_WEB_DIR}/hover-scanner-bridge.js" "${REMOTE_HOST}:${REMOTE_GLWEB_DIR}/hover-scanner-bridge.js"
ssh "${REMOTE_HOST}" "mkdir -p '${REMOTE_EXTRAS_DIR}'"
scp "${LOCAL_WEB_DIR}/nginx.ctx-server.conf" "${REMOTE_HOST}:${REMOTE_EXTRAS_DIR}/nginx.ctx-server.conf"

log "Updating Hover Scanner backend assets"
ssh "${REMOTE_HOST}" "
set -eu
mkdir -p '/etc/kvmd/user'
if [ ! -f '${REMOTE_SETTINGS_PATH}' ]; then
    printf '%s\n' '{}' > '${REMOTE_SETTINGS_PATH}'
fi
if [ ! -f '${REMOTE_BACKUP_PATH}' ]; then
    cp '${REMOTE_INDEX_PATH}' '${REMOTE_BACKUP_PATH}'
fi
python3 - <<'PY'
from pathlib import Path
path = Path('${REMOTE_INDEX_PATH}')
bridge_tag = '${REMOTE_BRIDGE_TAG}'
text = path.read_text(encoding='utf-8')
if bridge_tag in text:
    text = text.replace(f'  {bridge_tag}\n', '')
    text = text.replace(bridge_tag, '')
    path.write_text(text, encoding='utf-8')
PY
if [ -n \"${KVMD_PASSWORD:-}\" ]; then
    cat >'${REMOTE_ENV_PATH}' <<EOF
export KVMD_BASE_URL='https://127.0.0.1'
export KVMD_USERNAME='admin'
export KVMD_PASSWORD='${KVMD_PASSWORD}'
export KVMD_VERIFY_TLS='false'
EOF
fi
nginx -t -c /etc/kvmd/nginx-kvmd.conf
kill -HUP \$(cat /run/kvmd/nginx.pid)
cd '${REMOTE_DIR}'
if [ -f /run/hover-scanner-controller.pid ] && kill -0 \$(cat /run/hover-scanner-controller.pid) 2>/dev/null; then
    kill \$(cat /run/hover-scanner-controller.pid) || true
    sleep 1
fi
nohup sh -c '. \"${REMOTE_ENV_PATH}\" 2>/dev/null || true; exec env PYTHONPATH=\"${REMOTE_DIR}/src\" python3 -m hover_scanner.control_server' >/tmp/hover-scanner-controller.log 2>&1 &
echo \$! >/run/hover-scanner-controller.pid
"

log "Hover Scanner admin page installed"
log "Hover Scanner backend installed"
