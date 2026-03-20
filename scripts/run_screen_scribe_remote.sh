#!/bin/sh
set -eu

KVM_HOST="${KVM_HOST:-192.168.68.62}"
REMOTE_HOST="root@${KVM_HOST}"
REMOTE_DIR="/opt/kvm-pilot"
SCREEN_SCRIBE_ARGS="${SCREEN_SCRIBE_ARGS:-run --output-json}"

if [ "$#" -gt 0 ]; then
    case "$1" in
        smoke-test|capture|analyze|plan|run)
            SCREEN_SCRIBE_ARGS="$*"
            ;;
        -*)
            SCREEN_SCRIBE_ARGS="run $*"
            ;;
        *)
            SCREEN_SCRIBE_ARGS="$*"
            ;;
    esac
fi

log() {
    printf '%s\n' "$1"
}

if [ "${KVMD_PASSWORD:-}" ]; then
    ESCAPED_KVMD_PASSWORD=$(printf "%s" "$KVMD_PASSWORD" | sed "s/'/'\\\\''/g")
    REMOTE_KVMD_PASSWORD_EXPORT="export KVMD_PASSWORD='${ESCAPED_KVMD_PASSWORD}'"
else
    REMOTE_KVMD_PASSWORD_EXPORT=": # Set KVMD_PASSWORD in the local environment before running this script"
fi

if [ "${OPENAI_API_KEY:-}" ]; then
    ESCAPED_OPENAI_API_KEY=$(printf "%s" "$OPENAI_API_KEY" | sed "s/'/'\\\\''/g")
    REMOTE_OPENAI_API_KEY_EXPORT="export OPENAI_API_KEY='${ESCAPED_OPENAI_API_KEY}'"
else
    REMOTE_OPENAI_API_KEY_EXPORT=": # Set OPENAI_API_KEY in the local environment before running this script"
fi

if [ "${KVMD_KEYMAP:-}" ]; then
    ESCAPED_KVMD_KEYMAP=$(printf "%s" "$KVMD_KEYMAP" | sed "s/'/'\\\\''/g")
    REMOTE_KVMD_KEYMAP_EXPORT="export KVMD_KEYMAP='${ESCAPED_KVMD_KEYMAP}'"
else
    REMOTE_KVMD_KEYMAP_EXPORT="export KVMD_KEYMAP='en-us'"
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
export PYTHONPATH='src'
export KVMD_BASE_URL='https://127.0.0.1'
export KVMD_USERNAME='admin'
export KVMD_VERIFY_TLS='false'
$REMOTE_KVMD_PASSWORD_EXPORT
$REMOTE_OPENAI_API_KEY_EXPORT
$REMOTE_KVMD_KEYMAP_EXPORT

log 'Running screen_scribe'
python3 -m screen_scribe.cli $SCREEN_SCRIBE_ARGS
"
