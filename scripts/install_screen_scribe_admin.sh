#!/bin/sh
set -eu

KVM_HOST="${KVM_HOST:-192.168.68.62}"
REMOTE_HOST="root@${KVM_HOST}"
REMOTE_GLWEB_DIR="/usr/share/kvmd/glweb"
REMOTE_EXTRAS_DIR="/usr/share/kvmd/extras/screen-scribe"
REMOTE_SETTINGS_PATH="/etc/kvmd/user/screen-scribe-settings.json"
REMOTE_ENV_PATH="/etc/kvmd/user/screen-scribe.env"
REMOTE_DIR="/opt/kvm-pilot"
LOCAL_WEB_DIR="web/screen_scribe"
REMOTE_INDEX_PATH="${REMOTE_GLWEB_DIR}/index.html"
REMOTE_BACKUP_PATH="${REMOTE_GLWEB_DIR}/index.html.screen_scribe.bak"
REMOTE_BRIDGE_TAG='<script src="./screen-scribe-bridge.js"></script>'
REMOTE_HOVER_BRIDGE_TAG='<script src="./hover-scanner-bridge.js"></script>'

log() {
    printf '%s\n' "$1"
}

if [ ! -f "${LOCAL_WEB_DIR}/index.html" ]; then
    log "Missing ${LOCAL_WEB_DIR}/index.html"
    exit 1
fi

log "Copying Screen Scribe admin assets to ${REMOTE_HOST}:${REMOTE_GLWEB_DIR}"
scp "${LOCAL_WEB_DIR}/index.html" "${REMOTE_HOST}:${REMOTE_GLWEB_DIR}/screen-scribe.html"
scp "${LOCAL_WEB_DIR}/screen-scribe.css" "${REMOTE_HOST}:${REMOTE_GLWEB_DIR}/screen-scribe.css"
scp "${LOCAL_WEB_DIR}/screen-scribe.js" "${REMOTE_HOST}:${REMOTE_GLWEB_DIR}/screen-scribe.js"
scp "${LOCAL_WEB_DIR}/screen-scribe-bridge.js" "${REMOTE_HOST}:${REMOTE_GLWEB_DIR}/screen-scribe-bridge.js"
ssh "${REMOTE_HOST}" "mkdir -p '${REMOTE_EXTRAS_DIR}'"
scp "${LOCAL_WEB_DIR}/nginx.ctx-server.conf" "${REMOTE_HOST}:${REMOTE_EXTRAS_DIR}/nginx.ctx-server.conf"

log "Patching GLKVM index.html to add the Screen Scribe launcher"
ssh "${REMOTE_HOST}" "
set -eu
mkdir -p '/etc/kvmd/user'
if [ ! -f '${REMOTE_SETTINGS_PATH}' ]; then
    printf '%s\n' '{}' > '${REMOTE_SETTINGS_PATH}'
fi
if [ ! -f '${REMOTE_BACKUP_PATH}' ]; then
    cp '${REMOTE_INDEX_PATH}' '${REMOTE_BACKUP_PATH}'
fi
if [ -n \"${KVMD_PASSWORD:-}\" ] || [ -n \"${OPENAI_API_KEY:-}\" ]; then
    cat >'${REMOTE_ENV_PATH}' <<EOF
export KVMD_BASE_URL='https://127.0.0.1'
export KVMD_USERNAME='admin'
export KVMD_PASSWORD='${KVMD_PASSWORD:-}'
export KVMD_VERIFY_TLS='false'
export OPENAI_API_KEY='${OPENAI_API_KEY:-}'
EOF
fi
python3 - <<'PY'
from pathlib import Path
path = Path('${REMOTE_INDEX_PATH}')
bridge_tag = '${REMOTE_BRIDGE_TAG}'
hover_bridge_tag = '${REMOTE_HOVER_BRIDGE_TAG}'
text = path.read_text(encoding='utf-8')
updated = text
if bridge_tag not in text:
    updated = updated.replace('</body>', f'  {bridge_tag}\n</body>')
if hover_bridge_tag in text:
    updated = updated.replace(f'  {hover_bridge_tag}\n', '')
    updated = updated.replace(hover_bridge_tag, '')
if updated != text:
    path.write_text(updated, encoding='utf-8')
PY
nginx -t -c /etc/kvmd/nginx-kvmd.conf
kill -HUP \$(cat /run/kvmd/nginx.pid)
cd '${REMOTE_DIR}'
if [ -f /run/screen-scribe-controller.pid ] && kill -0 \$(cat /run/screen-scribe-controller.pid) 2>/dev/null; then
    kill \$(cat /run/screen-scribe-controller.pid) || true
    sleep 1
fi
nohup sh -c '. \"${REMOTE_ENV_PATH}\" 2>/dev/null || true; exec env PYTHONPATH=\"${REMOTE_DIR}/src\" python3 -m screen_scribe.control_server' >/tmp/screen-scribe-controller.log 2>&1 &
echo \$! >/run/screen-scribe-controller.pid
"

log "Screen Scribe admin page installed"
log "Open https://${KVM_HOST}/#/ and use the Screen Scribe launcher button"
