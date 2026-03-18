import sys

from screen_scribe.cli import main


if __name__ == "__main__":
    sys.argv = [sys.argv[0], "run", *sys.argv[1:]]
    raise SystemExit(main())
