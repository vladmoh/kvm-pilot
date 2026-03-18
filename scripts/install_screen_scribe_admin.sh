#!/bin/sh
set -eu

REMOTE_HOST="root@192.168.1.116"
REMOTE_GLWEB_DIR="/usr/share/kvmd/glweb"
REMOTE_EXTRAS_DIR="/usr/share/kvmd/extras/screen-scribe"
REMOTE_SETTINGS_PATH="/etc/kvmd/user/screen-scribe-settings.json"
LOCAL_WEB_DIR="web/screen_scribe"
REMOTE_INDEX_PATH="${REMOTE_GLWEB_DIR}/index.html"
REMOTE_BACKUP_PATH="${REMOTE_GLWEB_DIR}/index.html.screen_scribe.bak"
REMOTE_BRIDGE_TAG='<script src="./screen-scribe-bridge.js"></script>'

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
if grep -Fq '${REMOTE_BRIDGE_TAG}' '${REMOTE_INDEX_PATH}'; then
    printf '%s\n' 'Launcher tag already present'
else
    python3 - <<'PY'
from pathlib import Path
path = Path('${REMOTE_INDEX_PATH}')
bridge_tag = '${REMOTE_BRIDGE_TAG}'
text = path.read_text(encoding='utf-8')
if bridge_tag not in text:
    text = text.replace('</body>', f'  {bridge_tag}\n</body>')
    path.write_text(text, encoding='utf-8')
PY
    printf '%s\n' 'Launcher tag added'
fi
nginx -t -c /etc/kvmd/nginx-kvmd.conf
kill -HUP \$(cat /run/kvmd/nginx.pid)
"

log "Screen Scribe admin page installed"
log "Open https://192.168.1.116/#/ and use the Screen Scribe launcher button"
