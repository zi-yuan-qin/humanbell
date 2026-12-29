"""PyInstaller entry point. Run without arguments to open your local inbox."""

from multiprocessing import freeze_support

from humanbell.cli import main

if __name__ == "__main__":
    freeze_support()
    raise SystemExit(main())
