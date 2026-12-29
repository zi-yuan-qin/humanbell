"""Build the portable Windows app from a clean venv with PyInstaller and the MCP extra."""

import argparse
import importlib.metadata as packages
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WELCOME = """HumanBell · 叮你一下

1. 解压后双击 HumanBell.exe。保留启动窗口，浏览器会打开本机收件箱。
2. 初次使用点「先试试互动演示」。要收到提醒，请在页面里点「开启提醒」。
3. 需要真正接入 AI，任选一种方式。
   • 安装同一版本的 HumanBell-Skill.zip。将里面的 humanbell 目录放入
     %USERPROFILE%\\.codex\\skills\\ 并重新打开会话。在对话中使用 $humanbell。
   • 在支持 MCP 的本机智能体中，将命令指向 HumanBell.exe 的绝对路径，参数是 mcp。
4. 回到收件箱，把提示词复制给 AI，再加上想做的那件事。
5. 按 Ctrl+C 停止收件箱。回复存于当前用户的 %LOCALAPPDATA%\\HumanBell。
   查看记录可以清除已结束请求。不使用时删除解压目录即可卸载程序。

程序没有数字签名。可使用同一发行页上的校验值核对文件，或审阅源码后自行构建。
链接和任务只供本人使用，请不要转发。请勿输入密钥、密码或验证码。

HumanBell · Your local inbox

Extract and run HumanBell.exe. Keep its terminal open. Try the interactive demo
or install the companion skill. For stdio MCP use the absolute path to the EXE
as the command and mcp as the only argument. Turn on alerts in your browser
if desired. Ctrl+C stops the server. This portable app is unsigned.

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
        z.write(ROOT / "LICENSE", "LICENSE")
        z.writestr("START.txt", WELCOME.encode("utf-8-sig"))
        z.writestr("THIRD_PARTY_NOTICES.txt", notices().encode("utf-8-sig"))
    print("Packaged", app.name, app.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
