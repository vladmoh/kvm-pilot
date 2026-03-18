Build a complete Python 3.12 prototype called "screen-scribe" for a KVMD-compatible KVM device.
this will be added to the existing repo to reuse the existing packages and scripts.

Purpose:
Create a safe, deterministic prototype for legitimate coding assistance, demo workflows, and UI testing.

The prototype workflow must be:

1. Capture a snapshot from KVMD
2. Analyze the visible code/editor area
3. Detect the programming language
4. Generate a new code template in the same language with similar visible style/logic
5. Open a new file or move to a blank area
6. Type the generated code through KVMD HID with certain predefined rate of typing with random pauses added especially between words
7. Save the file with Ctrl+S

Important safety and behavior constraints:
- Do NOT implement fake-presence logic
- Do NOT implement deceptive user simulation
- Do NOT implement anti-detection behavior
- Keep keyboard/mouse behavior deterministic, explicit, bounded, and reviewable
- Favor safety, logging, dry-run support, and testability

Optional editing features are allowed only if deterministic and explicit:
- cursor navigation
- selection
- copy
- paste
- replace selection
- save
- key sequences

Current environment:
- Device: GL.iNet KVM Comet (GL-RM1)
- KVMD version: 4.82
- Linux on device
- Python 3.12.5
- armv7l
- KVMD API over local HTTPS
- SSH access available
- connected Windows PC via HDMI and USB-C HID
- deployment by SSH/SCP

Known working endpoints:
- GET /api/info
- GET /api/hid
- POST /api/hid/print
- POST /api/hid/events/send_mouse_move
- GET /api/streamer/snapshot

Support and test these additional KVMD/PiKVM-style endpoints:
- GET /api/hid/keymaps
- GET /api/streamer
- POST /api/hid/events/send_shortcut
- POST /api/hid/events/send_key
- POST /api/hid/events/send_mouse_button
- POST /api/hid/events/send_mouse_relative
- POST /api/hid/events/send_mouse_wheel
- POST /api/hid/reset

Project goals:
- implement a full working prototype
- isolate endpoint knowledge inside one client module
- isolate prompt-building and AI analysis from execution logic
- support dry-run mode by default
- support structured JSON logs
- support robust tests and helper scripts
- produce readable, modular, production-style code

Technical architecture requirements:

Use this project layout:

- README.md
- pyproject.toml
- .env.example
- src/screen_scribe/__init__.py
- src/screen_scribe/config.py
- src/screen_scribe/models.py
- src/screen_scribe/kvmd_client.py
- src/screen_scribe/snapshot_monitor.py
- src/screen_scribe/prompt_builder.py
- src/screen_scribe/vision_analyzer.py
- src/screen_scribe/ai_planner.py
- src/screen_scribe/typing_engine.py
- src/screen_scribe/editor_controller.py
- src/screen_scribe/workflow_runner.py
- src/screen_scribe/cli.py
- tests/test_models.py
- tests/test_prompt_builder.py
- tests/test_vision_analyzer.py
- tests/test_ai_planner.py
- tests/test_typing_engine.py
- tests/test_editor_controller.py
- tests/test_workflow_runner.py
- tests/test_kvmd_client_mock.py
- scripts/smoke_test_kvmd.py
- scripts/capture_snapshot.py
- scripts/run_screen_scribe.py

Implementation requirements by module:

1) config.py
Create a typed settings layer that loads environment variables and optional .env.
Include:
- KVMD_BASE_URL
- KVMD_USERNAME
- KVMD_PASSWORD
- KVMD_VERIFY_TLS
- KVMD_KEYMAP
- OPENAI_API_KEY
- OPENAI_MODEL
- SCREEN_SCRIBE_DRY_RUN
- SCREEN_SCRIBE_MAX_CHARS_PER_RUN
- SCREEN_SCRIBE_MAX_CHARS_PER_PRINT_CALL
- SCREEN_SCRIBE_MAX_STEPS
- SCREEN_SCRIBE_CONFIDENCE_THRESHOLD
- SCREEN_SCRIBE_REQUIRE_HIGH_CONFIDENCE
- SCREEN_SCRIBE_ENABLE_SAVE
- SCREEN_SCRIBE_DEFAULT_MODE
- SCREEN_SCRIBE_DEBUG_DIR
- SCREEN_SCRIBE_TYPING_DELAY_MS
- SCREEN_SCRIBE_POST_ACTION_DELAY_MS

2) models.py
Use pydantic or dataclasses with validation.
Define models for:
- SnapshotResult
- AnalysisRequest
- AnalysisResponse
- InsertionStrategy
- WorkflowAction
- WorkflowPlan
- ExecutionLogEntry
- ExecutionResult

AnalysisResponse must include:
- detected_language
- confidence
- inferred_file_type
- coding_style_notes
- visible_context_summary
- suggested_filename
- generation_rationale
- generated_template
- insertion_strategy
- optional_follow_up_actions
- warnings

Add validation:
- confidence must be between 0 and 1
- generated_template may be empty only for low-confidence/failure results
- workflow actions must come from an allowed enum

3) kvmd_client.py
This is the only module that knows raw KVMD endpoints.
Use requests or httpx.
Support self-signed HTTPS options.
Implement methods:
- get_info()
- get_hid_state()
- get_keymaps()
- get_streamer_state()
- capture_snapshot()
- print_text(text, keymap=None, limit=None, slow=False, delay=None)
- send_shortcut(keys)
- send_key(key, state=None, finish=False)
- send_mouse_move(to_x, to_y)
- send_mouse_relative(delta_x, delta_y)
- send_mouse_button(button, state=None)
- send_mouse_wheel(delta_x=0, delta_y=0)
- reset_hid()

Requirements:
- normalize response handling
- raise typed exceptions
- capture route, params, status code, and timing in debug logs
- do not leak endpoint strings anywhere else in the codebase

4) snapshot_monitor.py
Implement snapshot capture logic:
- fetch fresh snapshot bytes from kvmd_client
- validate non-empty image
- compute sha256 hash
- optionally save debug image to disk
- return SnapshotResult with timestamp, bytes, mime type, hash, width/height if detectable

5) prompt_builder.py
Create a strict prompt builder for snapshot analysis.
It must instruct the model to:
- analyze only what is visible on screen
- identify the likely programming language
- infer coding style and likely visible logic/context
- generate a new code template in the same language and similar visible style/logic
- recommend an insertion strategy
- return strict JSON only
- not assume hidden project state, hidden tabs, hidden files, or hidden context

The prompt must request a JSON object with:
- detected_language
- confidence
- inferred_file_type
- coding_style_notes
- visible_context_summary
- suggested_filename
- generation_rationale
- generated_template
- insertion_strategy
- optional_follow_up_actions
- warnings

6) vision_analyzer.py
Implement the OpenAI call that sends the snapshot plus the built prompt to a vision-capable model.
Requirements:
- accept image bytes and prompt
- request strict JSON output
- parse JSON safely
- validate against AnalysisResponse
- on parse failure, retry once with a repair prompt
- on low confidence, return a structured result, not an exception
- keep AI logic isolated from execution logic

7) ai_planner.py
Convert AnalysisResponse into a bounded local WorkflowPlan.
Allowed action types:
- open_new_file
- focus_editor
- move_to_blank_area
- type_template
- save_file
- key_sequence
- select_with_shift
- replace_selection
- copy_selection
- paste_clipboard
- no_op

Planner rules:
- never execute raw model-provided HTTP calls
- never execute shell commands from model output
- enforce max chars typed
- enforce max step count
- enforce confidence threshold
- reject unsupported actions
- normalize insertion modes into local workflow steps

Support insertion modes:
- new_file_then_type
- move_to_blank_area_then_type
- replace_selection
- append_here

8) typing_engine.py
Implement deterministic low-level execution using kvmd_client.
Features:
- type_text_chunked(text)
- send_shortcut(keys)
- send_key_sequence(sequence)
- press_key(key)
- release_key(key)
- safe_reset()

Requirements:
- normalize line endings before typing
- chunk text to configured limits
- support explicit fixed delays only
- never randomize behavior
- ensure modifiers are released on failure
- log all actions

9) editor_controller.py
Build high-level editor actions on top of typing_engine.
Implement:
- open_new_file() using Ctrl+N
- focus_editor() as no-op or optional click if explicitly configured
- move_to_blank_area() using explicit key sequences only
- type_template(text)
- save_file(filename=None) using Ctrl+S and optionally typing filename
- key_sequence(keys)
- select_with_shift(direction, count)
- replace_selection(text)
- copy_selection()
- paste_clipboard()

Rules:
- keyboard-first
- no human-like behavior
- no fake activity
- add periodic mouse movement activity (not to simulate human - for demo purposes only)
- all actions bounded and logged

10) workflow_runner.py
Orchestrate the full workflow:
- preflight checks
- capture snapshot
- build prompt
- analyze image
- derive workflow plan locally
- present dry-run summary by default
- optionally execute plan
- return structured ExecutionResult

Behavior:
- dry-run must be default
- save action must be disabled unless explicitly enabled by config or CLI flag
- if confidence below threshold and high confidence is required, stop before execution
- on execution failure, attempt HID reset and return structured error info

11) cli.py
Provide a CLI with commands:
- smoke-test
- capture
- analyze
- plan
- run

Flags:
- --dry-run
- --execute
- --debug
- --mode new-file|blank-area|replace-selection|append
- --save
- --output-json
- --snapshot-path
- --max-chars
- --confidence-threshold

12) scripts
Implement:
- scripts/smoke_test_kvmd.py
  - verifies auth and core endpoints
  - prints concise pass/fail report
- scripts/capture_snapshot.py
  - captures snapshot and saves to disk
- scripts/run_screen_scribe.py
  - runs full flow from capture to analysis to planning to optional execution

13) tests
Write meaningful tests, not placeholders.
Include:
- model validation tests
- prompt builder contract tests
- vision analyzer parse/repair tests with mocked OpenAI responses
- ai planner safety filter tests
- typing chunking tests
- editor controller action tests using mocked typing engine
- workflow runner tests with mocked analyzer and mocked KVMD client
- mock KVMD API tests for client methods
- at least one low-confidence detection fixture
- at least one invalid-model-output fixture

14) README.md
Write a complete README covering:
- project purpose
- safety constraints
- supported workflow
- architecture
- configuration
- deployment to device with SCP/SSH
- example CLI usage
- dry-run example
- troubleshooting:
  - TLS/self-signed certs
  - stuck modifiers and HID reset
  - unreadable snapshots
  - keymap mismatch
  - low-confidence detection
  - editor focus issues
  - save dialog assumptions

Detailed behavior requirements:

A. Snapshot analysis contract
The model should return strict JSON shaped like:

{
  "detected_language": "python",
  "confidence": 0.92,
  "inferred_file_type": ".py",
  "coding_style_notes": ["snake_case naming", "utility functions"],
  "visible_context_summary": "Visible code looks like a Python utility script.",
  "suggested_filename": "new_template.py",
  "generation_rationale": "Generated a small utility-style template matching the visible style.",
  "generated_template": "from __future__ import annotations\\n\\n...",
  "insertion_strategy": {
    "mode": "new_file_then_type",
    "preferred_actions": ["open_new_file", "type_template", "save_file"]
  },
  "optional_follow_up_actions": [
    {
      "action": "save_file",
      "filename": "new_template.py"
    }
  ],
  "warnings": []
}

B. Confidence policy
- if confidence >= threshold: plan may execute
- if confidence < threshold and dry-run: show plan only
- if confidence < threshold and execute requested: stop with structured explanation unless override is explicitly enabled

C. Deterministic workflow modes
Support these:
- new_file_then_type:
  - Ctrl+N
  - type generated template
  - optional Ctrl+S
- move_to_blank_area_then_type:
  - explicit key navigation to blank area
  - type template
  - optional Ctrl+S
- replace_selection:
  - replace current selected region with generated template
  - optional Ctrl+S
- append_here:
  - type template at current caret position
  - optional Ctrl+S

D. Logging
Log every step in structured JSON form.
Include:
- timestamp
- action type
- parameters
- outcome
- duration_ms
- snapshot hash if relevant
- confidence if relevant

E. Error handling
- typed exceptions for KVMD failures
- typed exceptions for analyzer failures
- structured failure results
- HID reset on abort/failure where appropriate
- clear human-readable CLI output plus machine-readable JSON option

F. Quality expectations
- production-style Python
- type hints throughout
- clear docstrings
- clean module boundaries
- no TODO-only stubs in core flow
- code should be runnable with practical defaults

Deliverables:
- complete Python package
- tests
- CLI
- helper scripts
- README
- .env.example
- high-quality modular implementation

Now implement the full project.

