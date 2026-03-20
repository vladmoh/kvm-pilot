#!/bin/sh
set -eu

KVM_HOST="${KVM_HOST:-192.168.68.62}"
REMOTE_HOST="root@${KVM_HOST}"
REMOTE_DIR="/opt/kvm-pilot"

log() {
    printf '%s\n' "$1"
}

log "Preparing remote directory on ${REMOTE_HOST}:${REMOTE_DIR}"
ssh "$REMOTE_HOST" "mkdir -p '$REMOTE_DIR'"

log "Copying project files to ${REMOTE_HOST}:${REMOTE_DIR}"
tar -cf - \
    src \
    macros \
    templates \
    examples \
    input \
    tests \
    web \
    scripts \
    README.md \
    requirements.txt \
    pyproject.toml | ssh "$REMOTE_HOST" "tar -xf - -C '$REMOTE_DIR'"

log "Deployment complete"
