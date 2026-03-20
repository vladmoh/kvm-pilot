#!/bin/sh
set -eu

KVM_HOST="${KVM_HOST:-192.168.68.62}"
REMOTE_HOST="root@${KVM_HOST}"
REMOTE_DIR="/opt/kvm-pilot"

log() {
    printf '%s\n' "$1"
}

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

log 'Running pytest'
export PYTHONPATH='src'
set +e
output=\$(pytest -vv 2>&1)
status=\$?
set -e
printf '%s\n' \"\$output\"

case \"\$output\" in
  *'collected 0 items'*)
    log 'No tests were collected.'
    ;;
esac

exit \$status
"
