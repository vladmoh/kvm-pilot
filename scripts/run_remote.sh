#!/bin/sh
set -eu

KVM_HOST="${KVM_HOST:-192.168.68.62}"
REMOTE_HOST="root@${KVM_HOST}"
REMOTE_DIR="/opt/kvm-pilot"
RUN_SMOKE_TEST="${RUN_SMOKE_TEST:-0}"
REMOTE_MACRO_PATH="${REMOTE_MACRO_PATH:-macros/demo.yaml}"

log() {
    printf '%s\n' "$1"
}

if [ "${KVMD_PASSWORD:-}" ]; then
    ESCAPED_PASSWORD=$(printf "%s" "$KVMD_PASSWORD" | sed "s/'/'\\\\''/g")
    REMOTE_PASSWORD_EXPORT="export KVMD_PASSWORD='${ESCAPED_PASSWORD}'"
else
    REMOTE_PASSWORD_EXPORT=": # Set KVMD_PASSWORD in the local environment before running this script"
fi

log "Connecting to ${REMOTE_HOST}"
ssh "$REMOTE_HOST" "
set -eu

log() {
    printf '%s\n' \"\$1\"
}

log 'Changing to project directory'
cd '$REMOTE_DIR'

if [ ! -d .venv ]; then
    log 'Creating virtual environment'
    python3 -m venv .venv
else
    log 'Using existing virtual environment'
fi

log 'Activating virtual environment'
. .venv/bin/activate

log 'Installing or updating project dependencies'
python3 -m pip install --upgrade pip
python3 -m pip install -e .[dev]

log 'Exporting runtime environment'
export KVMD_BASE_URL='https://127.0.0.1'
export KVMD_USERNAME='admin'
$REMOTE_PASSWORD_EXPORT
export KVMD_VERIFY_SSL='false'
export PYTHONPATH='src'

if [ '$RUN_SMOKE_TEST' = '1' ]; then
    log 'Running KVMD smoke test'
    sh scripts/smoke_kvmd_api.sh
fi

log 'Running macro'
python3 -m kvm_pilot.main --verbose run '$REMOTE_MACRO_PATH'
"
