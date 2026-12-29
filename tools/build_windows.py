"""Build the portable Windows app from a clean venv with PyInstaller and the MCP extra."""

import argparse
import importlib.metadata as packages
import subprocess
import sys
import zipfile
from pathlib import Path

from build_desktop import compile_widget

ROOT = Path(__file__).resolve().parents[1]
WELCOME = """HumanBell · 有些事，得你出面

1. 完整解压，双击 HumanBell.Desktop.exe。请把它与 HumanBell.exe 放在同一个目录。
   推荐 Windows 10/11 x64，需要 .NET Framework 4.8。桌面版无需浏览器和 Python。
2. 连接同一台电脑、同一账户下的 AI，任选一种方式。
   • 解压同版 HumanBell-Skill.zip，把 humanbell 文件夹放入 %USERPROFILE%\\.codex\\skills\\
     并新开一段对话。使用 $humanbell 时，自带的命令行助手需要 Python 3.10+。
   • 在支持 MCP 的本机智能体里，用 HumanBell.exe 的绝对路径作为命令，参数是 mcp。
3. 让 AI 先做准备，再把需要你出面的整件事交给桌面铃铛。比如
   用 $humanbell 筹备一场 30 人分享会。你写流程，准备谈话提纲，我去谈场地。
   有报价后你更新预算、拟回信。先不下订。
4. 打开「带上提纲」，可复制或扫码带走 AI 另备的简版。右键铃铛可查看记录和设置。
   打开「写记录」记进展、等对方回信、请 AI 帮忙。只有「交结果」会交回这一环。
   拖文件只会填入路径。发送后 AI 可能读取对应文件。请勿填写密钥和无关个人资料。
   AI 已停时请复制续接指令到原对话。铃铛本身不会启动 AI，也不会代你联系他人。
5. 本机数据在 %LOCALAPPDATA%\\HumanBell。历史记录是明文，已结束的记录可以删除。
   现场任务的未发送桌面草稿由 Windows 当前用户保护。两个程序均未签名。
   HumanBell.exe 是命令行引擎，单独双击会打开可选的浏览器收件箱。

HumanBell · Work that needs a person

Extract both programs. Run HumanBell.Desktop.exe on Windows x64 with .NET
Framework 4.8. For local MCP use HumanBell.exe with one argument, mcp.
The alternative Skill uses a Python 3.10+ helper. Ask the agent to prepare a
brief and use humancall for real conversations or fieldwork. Bring back notes
and request advice while you work. Only Deliver hands the outcome back.
Use the resume prompt if the AI session stopped. Dropped files add paths only.
History is local plaintext. Windows protects unsent desktop field notes for
the current user. Both apps are unsigned. Keep secrets out of all requests.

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
