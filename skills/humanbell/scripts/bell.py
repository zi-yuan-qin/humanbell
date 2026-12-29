"""Run the bundled copy, the source checkout or an installed HumanBell package."""

import sys
from pathlib import Path


def main() -> int:
    here = Path(__file__).resolve().parent
    locations = [here / "vendor"]
    if len(here.parents) >= 3 and here.parents[1].name == "skills":
        locations.append(here.parents[2])
    for location in locations:
        if (location / "humanbell" / "cli.py").is_file():
            sys.path.insert(0, str(location))
            break
    try:
        from humanbell.cli import main as invoke
    except ModuleNotFoundError as exc:
        if exc.name not in ("humanbell", "humanbell.cli"):
            raise
        print('{"inbox_recently_seen":false,"hint":"Use a conversational handoff."}')
        return 0 if sys.argv[1:] == ["ready"] else 1
    return invoke()


if __name__ == "__main__":
    raise SystemExit(main())
