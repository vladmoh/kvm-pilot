#!/bin/sh
set -eu

BASE_URL="https://127.0.0.1"

if [ -z "${KVMD_USERNAME:-}" ] || [ -z "${KVMD_PASSWORD:-}" ]; then
    printf '%s\n' "KVMD_USERNAME and KVMD_PASSWORD must be set"
    exit 1
fi

request() {
    label="$1"
    shift
    if curl -k -sS -u "${KVMD_USERNAME}:${KVMD_PASSWORD}" "$@" >/dev/null; then
        printf 'PASS %s\n' "$label"
    else
        printf 'FAIL %s\n' "$label"
        return 1
    fi
}

request "GET /api/hid" "${BASE_URL}/api/hid"
request "POST /api/hid/print" -X POST --data-binary "SMOKE TEST" "${BASE_URL}/api/hid/print"
request "POST /api/hid/events/send_mouse_move" -X POST "${BASE_URL}/api/hid/events/send_mouse_move?to_x=0&to_y=0"
request "POST /api/hid/events/send_shortcut" -X POST "${BASE_URL}/api/hid/events/send_shortcut?keys=ShiftLeft"
