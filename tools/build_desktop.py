"""Build the small native WPF shell. Only the Windows toolchain is needed."""

import argparse
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / "desktop"


def compile_widget(target: Path, proof: bool = False) -> Path:
    target = target.resolve()
    target.mkdir(exist_ok=True, parents=True)
    name = "HumanBell.RenderTests.exe" if proof else "HumanBell.Desktop.exe"
    exe = target / name
    fx = (
        Path(os.environ["PROGRAMFILES(X86)"])
        / "Reference Assemblies/Microsoft/Framework/.NETFramework/v4.8"
    )
    if not (fx / "PresentationFramework.dll").is_file():
        raise SystemExit("Install the .NET Framework 4.8 Developer Pack.")
    dotnet = shutil.which("dotnet")
    if not dotnet:
        raise SystemExit("Install a .NET SDK (8.0 or later).")
    sdk_list = subprocess.check_output([dotnet, "--list-sdks"], text=True).splitlines()
    sdks = [(v, Path(folder.strip("[]"))) for v, folder in (r.split(" ", 1) for r in sdk_list)]
    compilers = [p / v / "Roslyn/bincore/csc.dll" for v, p in sdks if int(v.split(".")[0]) >= 8]
    if not compilers:
        raise SystemExit("Install a .NET SDK (8.0 or later).")
    files = sorted(DESKTOP.glob("*.cs"))
    refs = (
        "mscorlib",
        "System",
        "System.Core",
        "System.Drawing",
        "System.Xaml",
        "System.Security",
        "System.Windows.Forms",
        "System.Web.Extensions",
        "System.Xml",
        "PresentationCore",
        "PresentationFramework",
        "WindowsBase",
    )
    common = [
        dotnet,
        str(compilers[-1]),
        "/nologo",
        "/noconfig",
        "/nostdlib+",
        "/deterministic+",
        "/utf8output",
        "/langversion:10",
        "/codepage:65001",
        "/optimize+",
        "/warn:4",
        "/target:exe" if proof else "/target:winexe",
        "/platform:x64",
        "/out:" + str(exe),
        "/win32manifest:" + str(DESKTOP / "app.manifest"),
        "/win32icon:" + str(ROOT / "tools/humanbell.ico"),
        *["/reference:" + str(fx / (ref + ".dll")) for ref in refs],
    ]
    for asset in ("poses.png",):
        common.append("/resource:" + str(DESKTOP / asset) + "," + asset)
    common.append("/resource:" + str(ROOT / "humanbell/web/ding.wav") + ",ding.wav")
    if proof:
        common += ["/define:RENDER_TESTS", "/main:HumanBell.RenderTests"]
        files.append(ROOT / "tests/RenderTests.cs")
    subprocess.run([*common, *map(str, files)], check=True, cwd=ROOT)
    print("Native WPF", name, exe.stat().st_size, "bytes")
    return exe


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    parser.add_argument("--test", action="store_true", help="Build the in-memory layout tests.")
    args = parser.parse_args()
    compile_widget(args.out, args.test)
