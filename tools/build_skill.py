"""Pack a self-contained agent skill. Never overwrite a local installation."""

import argparse
import os
import shutil
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def assemble(folder: Path) -> Path:
    target = folder / "humanbell"
    shutil.copytree(
        ROOT / "skills/humanbell",
        target,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "vendor"),
    )
    vendor = target / "scripts/vendor/humanbell"
    vendor.mkdir(parents=True)
    for file in (ROOT / "humanbell").glob("*.py"):
        shutil.copyfile(file, vendor / file.name)
    shutil.copytree(ROOT / "humanbell/web", vendor / "web")
    shutil.copyfile(ROOT / "LICENSE", target / "LICENSE")
    return target


def install(skill: Path, destination: Path) -> None:
    out = destination / "humanbell"
    destination.mkdir(parents=True, exist_ok=True)
    if out.exists() or out.is_symlink():
        raise SystemExit(f"{out} already exists. No files changed.")
    with tempfile.TemporaryDirectory(dir=destination, prefix="hb-stage-") as stage:
        temporary = Path(stage) / "humanbell"
        shutil.copytree(skill, temporary)
        temporary.rename(out)
    print("Installed", out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "dist/HumanBell-Skill.zip")
    parser.add_argument("--install", action="store_true", help="Also install the new skill locally")
    parser.add_argument(
        "--skills-dir",
        type=Path,
        default=Path(os.getenv("CODEX_HOME", Path.home() / ".codex")) / "skills",
    )
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.out.parent) as folder:
        skill = assemble(Path(folder))
        with zipfile.ZipFile(args.out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for path in sorted(skill.rglob("*")):
                if path.is_file():
                    z.write(path, path.relative_to(folder).as_posix())
        print("Packaged", args.out)
        if args.install:
            install(skill, args.skills_dir)


if __name__ == "__main__":
    main()
