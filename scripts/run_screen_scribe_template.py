from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

from screen_scribe.config import ScreenScribeSettings
from screen_scribe.editor_controller import EditorController
from screen_scribe.kvmd_client import ScreenScribeKVMDClient
from screen_scribe.typing_engine import TypingEngine


LOGGER = logging.getLogger("screen_scribe.template_runner")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="run_screen_scribe_template")
    parser.add_argument("template_path", help="Path to template text file, or '-' to read from stdin")
    parser.add_argument("--countdown", type=int, default=5)
    parser.add_argument("--alt-tab", action="store_true")
    parser.add_argument("--save", action="store_true")
    parser.add_argument("--save-filename")
    parser.add_argument("--debug", action="store_true")
    return parser.parse_args()


def load_template(template_path: str) -> str:
    if template_path == "-":
        return sys.stdin.read()
    return Path(template_path).read_text(encoding="utf-8")


def countdown(seconds: int) -> None:
    for remaining in range(seconds, 0, -1):
        LOGGER.info("countdown remaining=%s", remaining)
        time.sleep(1)


def main() -> int:
    args = parse_args()
    logging.basicConfig(level=logging.DEBUG if args.debug else logging.INFO, format="%(levelname)s:%(name)s:%(message)s")
    settings = ScreenScribeSettings.from_env()
    text = load_template(args.template_path)

    kvmd_client = ScreenScribeKVMDClient(
        base_url=settings.kvmd_base_url,
        username=settings.kvmd_username,
        password=settings.kvmd_password,
        verify_tls=settings.kvmd_verify_tls,
    )
    typing_engine = TypingEngine(kvmd_client=kvmd_client, settings=settings)
    editor = EditorController(typing_engine=typing_engine)

    LOGGER.info("verifying_kvmd")
    kvmd_client.get_info()
    kvmd_client.get_hid_state()

    LOGGER.info("countdown_start seconds=%s", args.countdown)
    countdown(args.countdown)

    if args.alt_tab:
        LOGGER.info("alt_tab")
        typing_engine.send_shortcut(["AltLeft", "Tab"])
        time.sleep(0.75)

    LOGGER.info("open_new_file")
    editor.open_new_file()
    time.sleep(settings.screen_scribe_post_action_delay_ms / 1000.0)

    LOGGER.info("type_template chars=%s", len(text))
    editor.type_template(text)

    if args.save:
        LOGGER.info("save_file filename=%s", args.save_filename)
        editor.save_file(args.save_filename)

    LOGGER.info("completed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
