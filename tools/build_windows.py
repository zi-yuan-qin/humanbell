"""Build the portable Windows app from a clean venv with PyInstaller and the MCP extra."""

import argparse
import importlib.metadata as packages
import subprocess
import sys
import zipfile
from pathlib import Path

from build_desktop import compile_widget

ROOT = Path(__file__).resolve().parents[1]
WELCOME = """HumanBell · 叮你一下

1. 完整解压，双击 HumanBell.Desktop.exe。请将它和 HumanBell.exe 放在同一个目录。
   推荐 Windows 10/11 x64，需要 .NET Framework 4.8。无需浏览器和 Python 即可使用桌面版。
2. 右下角的橙色小铃铛可以拖动，点击展开。收到任务时默认安静展开，不抢输入焦点。
   点选项直接回复，点铅笔自己写，点 ··· 看更多。右键铃铛查看记录、项目和设置。
3. 连接支持工具的 AI，任选一种方式。
   • 安装同一版本的 HumanBell-Skill.zip。将里面的 humanbell 目录放入
     %USERPROFILE%\\.codex\\skills\\ 并重新打开会话。在对话中使用 $humanbell。需 Python 3.10+。
   • 在支持 MCP 的本机智能体中，将命令指向 HumanBell.exe 的绝对路径，参数是 mcp。
4. 点击铃铛，把指令复制给 AI，加上自己的目标。复杂项目可以多次交接，支持并行步骤。
   拖文件到铃铛只会填入路径。自己写或拖入后点箭头确认，AI 可能读取相应文件。
   已结束的 AI 会话不会被唤醒。回到对话，使用项目页的「复制项目续接指令」。
5. 数据保存在 %LOCALAPPDATA%\\HumanBell，未加密。接力记录中可以清除已结束的记录。
   HumanBell.exe 是引擎，双击会打开可选的浏览器收件箱，命令行也使用这个文件。

程序没有数字签名。可使用同一发行页上的校验值核对文件，或审阅源码后自行构建。
链接和任务只供本人使用，请不要转发。请勿输入密钥、密码或验证码。

HumanBell · Your local inbox

Extract everything first. Start HumanBell.Desktop.exe and keep HumanBell.exe
beside it. Requires .NET Framework 4.8 on Windows x64. Click or drag the bell.
Tap an answer to send it or use the pencil to write. See more under ···.
Right-click the bell for projects, history and settings. Exit from the tray.
For stdio MCP use the absolute path to HumanBell.exe as the command and mcp
as the only argument. You can also install the companion skill. It needs
Python 3.10+ for its bundled helper. Run the agent on the same machine and
user account as the bell. Resume stopped agents using the project prompt.
All local history is unencrypted. Both portable programs are unsigned.

Source, example configurations and privacy notes
https://github.com/zi-yuan-qin/humanbell
"""


def notices() -> str:
    # Include license texts from the clean build environment, including build-time tools.
    python_license = Path(sys.base_prefix) / "LICENSE.txt"
    data = [
        "HumanBell Windows build · third-party notices",
        python_license.read_text(encoding="utf8"),
    ]
    for dist in sorted(packages.distributions(), key=lambda d: d.metadata["Name"].lower()):
        data.append(f"\n{'-' * 70}\n{dist.metadata['Name']} {dist.version}")
        docs = [
            p
            for p in dist.files or ()
            if ".dist-info/" in str(p)
            and (
                "/licenses/" in str(p).lower()
                or p.name.lower().startswith(("license", "copying", "notice"))
            )
        ]
        if docs:
            for path in docs:
                data.append(path.locate().read_text(encoding="utf8", errors="replace"))
        else:
            data.append(
                dist.metadata.get("License")
                or dist.metadata.get("License-Expression")
                or dist.metadata.get("Home-page")
                or str(dist.metadata.get_all("Project-URL"))
            )
    return "\n".join(data)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    if sys.platform != "win32":
        raise SystemExit("Build the Windows release on Windows.")
    target = args.out.resolve()
    target.mkdir(exist_ok=True, parents=True)
    widget = compile_widget(target)
    app = target / "HumanBell.exe"
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--onefile",
            "--clean",
            "--noconfirm",
            "--console",
            "--name",
            "HumanBell",
            "--icon",
            str(ROOT / "tools/humanbell.ico"),
            "--add-data",
            str(ROOT / "humanbell/web") + ";humanbell/web",
            "--paths",
            str(ROOT),
            "--distpath",
            str(target),
            "--workpath",
            str(target / "build"),
            "--specpath",
            str(target),
            str(ROOT / "tools/launcher.py"),
        ],
        check=True,
        cwd=ROOT,
    )
    subprocess.run([str(app), "--version"], check=True)
    with zipfile.ZipFile(target / "HumanBell-Windows-x64.zip", "w", zipfile.ZIP_DEFLATED) as z:
        z.write(app, app.name)
        z.write(widget, widget.name)
        z.write(ROOT / "LICENSE", "LICENSE")
        z.writestr("START.txt", WELCOME.encode("utf-8-sig"))
        z.writestr("THIRD_PARTY_NOTICES.txt", notices().encode("utf-8-sig"))
    print("Packaged", app.name, app.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
