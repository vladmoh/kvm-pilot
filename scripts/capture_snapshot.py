import sys

from screen_scribe.cli import main


if __name__ == "__main__":
    sys.argv = [sys.argv[0], "capture", *sys.argv[1:]]
    raise SystemExit(main())
