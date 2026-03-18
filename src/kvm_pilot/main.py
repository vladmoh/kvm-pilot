from __future__ import annotations

import argparse
from pathlib import Path

from .config import Settings
from .kvmd_client import KVMDClient
from .logging_setup import configure_logging
from .macro_runner import MacroRunner
from .mouse_controller import MouseController
from .template_renderer import TemplateRenderer
from .typing_engine import TypingEngine


def build_runner(settings: Settings) -> MacroRunner:
    client = KVMDClient(
        base_url=settings.kvmd_base_url,
        username=settings.kvmd_username,
        password=settings.kvmd_password,
        verify_ssl=settings.kvmd_verify_ssl,
        timeout=settings.kvmd_timeout,
    )
    typing_engine = TypingEngine(
        chars_per_minute=settings.chars_per_minute,
        random_delay_ratio=settings.random_delay_ratio,
        space_pause_multiplier=settings.space_pause_multiplier,
        punctuation_pause_multiplier=settings.punctuation_pause_multiplier,
    )
    mouse_controller = MouseController(client=client)
    template_renderer = TemplateRenderer()
    return MacroRunner(
        client=client,
        typing_engine=typing_engine,
        mouse_controller=mouse_controller,
        template_renderer=template_renderer,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="kvm-pilot")
    parser.add_argument("--verbose", action="store_true")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Run a YAML macro file")
    run_parser.add_argument("macro_path", type=Path)

    return parser.parse_args()


def main() -> int:
    args = parse_args()
    configure_logging(verbose=args.verbose)
    settings = Settings.from_env()
    runner = build_runner(settings)

    if args.command == "run":
        runner.run_macro(args.macro_path)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
