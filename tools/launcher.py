"""PyInstaller entry point. Run without arguments to open your local inbox."""

import sys
from multiprocessing import freeze_support

from humanbell.cli import main

if __name__ == "__main__":
    freeze_support()
    if sys.argv[1:] == ["--desktop-pipe"] and not sys.stdin.isatty():
        from humanbell.core import Store
        from humanbell.desktop import run

        run(Store())
        raise SystemExit(0)
    raise SystemExit(main())
