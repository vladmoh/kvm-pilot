# kvm-pilot / screen-scribe

This repository now contains two related tools for KVMD-compatible KVM devices:

- `kvm-pilot`: deterministic macro and template typing helpers
- `screen-scribe`: a safe Python 3.12 prototype that captures a snapshot, analyzes the visible editor area, plans a bounded workflow, and keeps the CLI in dry-run by default

## screen-scribe purpose

`screen-scribe` is intended for legitimate coding assistance, demo workflows, and UI testing.
It does not implement fake-presence logic, deceptive user simulation, or anti-detection behavior.
Execution is deterministic, explicit, bounded, and reviewable.

## Supported workflow

1. Capture a fresh KVMD snapshot
2. Build a strict prompt from the visible screen only
3. Analyze the image with a vision-capable model
4. Derive a bounded local workflow plan
5. Default to dry-run output in the CLI
6. Optionally execute the plan through KVMD HID actions
7. Optionally save with `Ctrl+S` when explicitly enabled

## Architecture

- [src/screen_scribe/config.py](C:\Users\taa32\kvm-pilot\src\screen_scribe\config.py): typed settings with optional `.env` loading
- [src/screen_scribe/models.py](C:\Users\taa32\kvm-pilot\src\screen_scribe\models.py): validated dataclasses for snapshots, analysis, planning, and execution
- [src/screen_scribe/kvmd_client.py](C:\Users\taa32\kvm-pilot\src\screen_scribe\kvmd_client.py): the only module that knows raw KVMD endpoints
- [src/screen_scribe/snapshot_monitor.py](C:\Users\taa32\kvm-pilot\src\screen_scribe\snapshot_monitor.py): snapshot capture, hashing, and debug image saving
- [src/screen_scribe/prompt_builder.py](C:\Users\taa32\kvm-pilot\src\screen_scribe\prompt_builder.py): strict visible-only prompt builder
- [src/screen_scribe/vision_analyzer.py](C:\Users\taa32\kvm-pilot\src\screen_scribe\vision_analyzer.py): OpenAI vision call and strict JSON parsing
- [src/screen_scribe/ai_planner.py](C:\Users\taa32\kvm-pilot\src\screen_scribe\ai_planner.py): bounded local workflow planning and safety filtering
- [src/screen_scribe/typing_engine.py](C:\Users\taa32\kvm-pilot\src\screen_scribe\typing_engine.py): deterministic HID typing primitives
- [src/screen_scribe/editor_controller.py](C:\Users\taa32\kvm-pilot\src\screen_scribe\editor_controller.py): high-level editor actions
- [src/screen_scribe/workflow_runner.py](C:\Users\taa32\kvm-pilot\src\screen_scribe\workflow_runner.py): end-to-end orchestration with dry-run default
- [src/screen_scribe/cli.py](C:\Users\taa32\kvm-pilot\src\screen_scribe\cli.py): CLI

## Configuration

Copy `.env.example` to `.env` and set at minimum:

- `KVMD_BASE_URL`
- `KVMD_USERNAME`
- `KVMD_PASSWORD`
- `KVMD_VERIFY_TLS`
- `OPENAI_API_KEY`
- `OPENAI_MODEL`

Important `screen-scribe` settings:

- `SCREEN_SCRIBE_DRY_RUN=true`
- `SCREEN_SCRIBE_ENABLE_SAVE=false`
- `SCREEN_SCRIBE_CONFIDENCE_THRESHOLD=0.8`
- `SCREEN_SCRIBE_REQUIRE_HIGH_CONFIDENCE=true`
- `SCREEN_SCRIBE_MAX_CHARS_PER_RUN=4000`
- `SCREEN_SCRIBE_MAX_CHARS_PER_PRINT_CALL=256`
- `SCREEN_SCRIBE_TYPING_DELAY_MS=4`
- `SCREEN_SCRIBE_POST_ACTION_DELAY_MS=75`
- `SCREEN_SCRIBE_WORDS_PER_MINUTE=80`

## Setup

```bash
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -e .[dev]
```

## CLI usage

Dry-run is the safe default:

```bash
screen-scribe run --output-json
```

Capture only:

```bash
screen-scribe capture --snapshot-path debug/screen-scribe/latest.jpg --output-json
```

Analyze an existing snapshot:

```bash
screen-scribe analyze --snapshot-path debug/screen-scribe/latest.jpg --output-json
```

Plan only:

```bash
screen-scribe plan --mode new-file --output-json
```

Execute explicitly:

```bash
screen-scribe run --execute --save --mode new-file --output-json
```

Helper script wrappers:

```bash
python scripts/smoke_test_kvmd.py smoke-test
python scripts/capture_snapshot.py --snapshot-path debug/screen-scribe/latest.jpg --output-json
python scripts/run_screen_scribe.py --output-json
```

## Deployment to device with SCP/SSH

The repository already includes POSIX shell helpers for the KVM host:

```bash
sh scripts/deploy.sh
sh scripts/test_remote.sh
```

For a remote `screen-scribe` run over SSH after deployment:

```bash
export KVM_HOST='192.168.68.62'
ssh "root@${KVM_HOST}"
cd /opt/kvm-pilot
. .venv/bin/activate
export PYTHONPATH=src
python3 -m screen_scribe.cli run --output-json
```

## Dry-run example

Typical dry-run behavior:

- capture a snapshot
- produce an analysis result
- derive a local bounded plan
- print structured JSON result
- do not type or save anything

## Troubleshooting

- TLS / self-signed certs:
  Use `KVMD_VERIFY_TLS=false` when talking to local self-signed KVMD HTTPS endpoints.
- Stuck modifiers and HID reset:
  `typing_engine.safe_reset()` releases tracked modifiers and calls `/api/hid/reset`.
- Unreadable snapshots:
  Use `capture --snapshot-path ...` and inspect the saved image in `SCREEN_SCRIBE_DEBUG_DIR`.
- Keymap mismatch:
  Set `KVMD_KEYMAP` to a matching layout and verify `GET /api/hid/keymaps`.
- Low-confidence detection:
  Keep dry-run enabled, lower the threshold only intentionally, and review warnings in the JSON output.
- Editor focus issues:
  `focus_editor()` is keyboard-first and conservative; if needed, extend it explicitly instead of adding hidden behavior.
- Save dialog assumptions:
  Save is disabled unless both `--save` and `SCREEN_SCRIBE_ENABLE_SAVE=true` are set. If a save dialog appears, the controller can type the suggested filename before pressing Enter.

## Tests

Run all tests:

```bash
pytest -vv
```

The repository includes tests for:

- model validation
- prompt builder contract
- vision analyzer parsing and repair logic
- planner safety filters
- typing chunking
- editor controller actions
- workflow runner dry-run and execution flow
- mocked KVMD client request formatting

## GLKVM admin companion page

The live GLKVM admin site on the KVM host is served from `/usr/share/kvmd/glweb` as a compiled SPA bundle. Study copies pulled from the device are stored under [study/remote_kvmd_glweb/index.html](C:\Users\taa32\kvm-pilot\study\remote_kvmd_glweb\index.html) and the adjacent bundle files for reference.

To add a maintainable Screen Scribe entrypoint without editing the minified SPA internals, this repository includes a companion admin page and a small launcher script:

- [web/screen_scribe/index.html](C:\Users\taa32\kvm-pilot\web\screen_scribe\index.html)
- [web/screen_scribe/screen-scribe.css](C:\Users\taa32\kvm-pilot\web\screen_scribe\screen-scribe.css)
- [web/screen_scribe/screen-scribe.js](C:\Users\taa32\kvm-pilot\web\screen_scribe\screen-scribe.js)
- [web/screen_scribe/screen-scribe-bridge.js](C:\Users\taa32\kvm-pilot\web\screen_scribe\screen-scribe-bridge.js)

Install it onto the KVM web root:

```bash
sh scripts/install_screen_scribe_admin.sh
```

That script:

- copies the Screen Scribe page assets into `/usr/share/kvmd/glweb`
- patches `/usr/share/kvmd/glweb/index.html` once to inject a launcher button
- preserves the original page as `/usr/share/kvmd/glweb/index.html.screen_scribe.bak`

Open the standard admin console:

```text
https://${KVM_HOST}/#/
```

Then use the floating `Screen Scribe` launcher. The companion page runs in the authenticated browser session and calls the existing KVMD HID and snapshot APIs directly.

Stored browser settings:

- OpenAI API key
- OpenAI model
- KVMD keymap
- preferred insertion mode
- words per minute
- typing delay
- post-action delay
- max characters
- confidence threshold
- suggested filename override
- template override text

Behavior:

- `Generate From Current Screen` waits 5 seconds, captures the current screen, and fills `Template Override`
- `Run Screen Scribe` is enabled only when `Template Override` has text
- the browser page types exactly the current override text; it does not regenerate during run
- execution starts after a 5 second countdown so you can switch apps
- a run lock prevents parallel launches from duplicate clicks or multiple tabs
- the browser page no longer exposes separate high-confidence, save, execute, or loop toggles
- typing uses chunked per-line KVMD `/api/hid/print` calls with WPM-based pacing

## Large template benchmark

The repository includes a benchmark-sized template based on the `InputDeviceController` example:

- [input/benchmark_large_template.py](C:\Users\taa32\kvm-pilot\input\benchmark_large_template.py)

It is over 10 KB and is used to verify the Screen Scribe typing path at the target `80` WPM in:

- [tests/test_screen_scribe_typing_engine.py](C:\Users\taa32\kvm-pilot\tests\test_screen_scribe_typing_engine.py)

Run the benchmark-oriented typing test locally:

```bash
pytest tests/test_screen_scribe_typing_engine.py -q
```

Run the same large template on the KVM from Git Bash:

```bash
cat input/benchmark_large_template.py | ssh "root@${KVM_HOST}" "cd /opt/kvm-pilot && . .venv/bin/activate && export PYTHONPATH=src && export KVMD_BASE_URL='https://127.0.0.1' && export KVMD_USERNAME='admin' && export KVMD_PASSWORD='$KVMD_PASSWORD' && export KVMD_VERIFY_TLS='false' && export KVMD_KEYMAP='en-us' && export SCREEN_SCRIBE_WORDS_PER_MINUTE='80' && export SCREEN_SCRIBE_TYPING_DELAY_MS='4' && python3 scripts/run_screen_scribe_template.py - --countdown 0 --alt-tab"
```

## Hover Scanner

`hover_scanner` is a local KVMD hover-discovery tool. It moves the mouse over a configurable grid, captures snapshots, diffs them with Pillow, and saves discoveries when the visible UI changes enough to suggest a hover tooltip or other hidden element.

Core pieces:

- [src/hover_scanner/kvmd_client.py](C:\Users\taa32\kvm-pilot\src\hover_scanner\kvmd_client.py)
- [src/hover_scanner/image_diff.py](C:\Users\taa32\kvm-pilot\src\hover_scanner\image_diff.py)
- [src/hover_scanner/scanner.py](C:\Users\taa32\kvm-pilot\src\hover_scanner\scanner.py)
- [src/hover_scanner/control_server.py](C:\Users\taa32\kvm-pilot\src\hover_scanner\control_server.py)
- [web/hover_scanner/index.html](C:\Users\taa32\kvm-pilot\web\hover_scanner\index.html)

Run locally once:

```bash
hover-scanner scan-once
```

Run the lightweight control API:

```bash
hover-scanner-control
```

Install the Hover Scanner admin page and controller on the KVM:

```bash
sh scripts/deploy.sh
sh scripts/install_hover_scanner_admin.sh
```

The KVM-side controller API exposes:

- `GET /api/hover-scanner/process`
- `GET /api/hover-scanner/health`
- `GET /api/hover-scanner/status`
- `GET /api/hover-scanner/settings`
- `PUT /api/hover-scanner/settings`
- `POST /api/hover-scanner/start`
- `POST /api/hover-scanner/stop`
