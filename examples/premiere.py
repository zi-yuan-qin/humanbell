"""Two real desktop handoffs produce a local, editable opening title.

This example plays the role of an agent using deterministic templates. It
uses the same inbox as the skill, never submits an answer and needs no API key.
"""

import argparse
import base64
import html
import sys
import uuid
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from humanbell import projects
from humanbell.core import ACTIVE, Store

NAME = "给视频做一张会响的片头"
TITLES = ["换 AI 调用我", "叮，轮到你了"]
ASSETS = Path(__file__).resolve().parents[1] / "humanbell/web"
STEPS = [
    {"id": "lines", "owner": "ai", "title": "写两句片头"},
    {"id": "pick", "owner": "human", "title": "定一句标题", "after": ["lines"]},
    {"id": "media", "owner": "ai", "title": "准备铃铛和音效", "after": ["lines"]},
    {"id": "layout", "owner": "ai", "title": "排版片头", "after": ["media", "pick"]},
    {"id": "sound", "owner": "human", "title": "听感偏好", "after": ["layout"]},
    {"id": "export", "owner": "ai", "title": "输出独立网页", "after": ["sound"]},
]


def asset(name):
    return base64.b64encode((ASSETS / name).read_bytes()).decode("ascii")


def compose(title, chime):
    """Interpolate user content into an escaped text node only."""
    safe = html.escape(title)
    audio = f'<audio src="data:audio/wav;base64,{asset("ding.wav")}"></audio>' if chime else ""
    return f"""<!doctype html>
<html lang="zh-CN"><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:;
media-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'">
<title>HumanBell · 片头</title>
<style>
*{{box-sizing:border-box}}
body{{display:grid;place-items:center;margin:0;min-height:100svh;background:#1f2023}}
button{{background:linear-gradient(#fffaf0 30%,#ffc07f);color:#232425;border:0;
font:700 1rem system-ui;cursor:pointer;width:min(100vw,76svh);min-height:min(100svh,133vw);
padding:8% 6%;border-radius:1.5rem;overflow-wrap:anywhere}}
strong{{display:block;font-size:clamp(1.5rem,6vmin,5rem);letter-spacing:-.03em}}
img{{display:block;width:68%;height:auto;margin:5% auto}}
small{{font-size:max(.85rem,2vmin);opacity:.76}}
@media (prefers-reduced-motion:no-preference){{
.play img{{animation:ring .55s ease-out}}
@keyframes ring{{20%{{transform:translateY(4%) rotate(4deg)}}50%{{transform:translateY(-7%)
rotate(-7deg)}}78%{{transform:rotate(3deg)}}}}
}}
</style>
<button type="button"><strong>{safe}</strong>
<img alt="小铃铛" src="data:image/webp;base64,{asset("mascot.webp")}">
<small>HumanBell · 点一下{"听听" if chime else "试试"}</small></button>
{audio}
<script>
const b=document.querySelector('button'),a=document.querySelector('audio')
b.onclick=()=>{{
  b.classList.remove('play')
  void b.offsetWidth
  b.classList.add('play')
  if(a){{a.currentTime=0;a.play().catch(()=>{{}})}}
}}
</script></html>"""


def write_once(path, text):
    try:
        with path.open("x", encoding="utf-8", newline="\n") as file:
            file.write(text)
    except FileExistsError:
        if path.is_symlink() or path.read_bytes() != text.encode("utf-8"):
            raise SystemExit(
                f"Existing file changed. Choose another output directory: {path}"
            ) from None


def run(store, directory, resume=None, timeout=120):
    if resume:
        plan = projects.status(store, resume)
        if plan["name"] != NAME or [s["id"] for s in plan["steps"]] != [s["id"] for s in STEPS]:
            raise SystemExit("Unknown example project.")
    else:
        if not store.is_online():
            raise SystemExit("先打开 HumanBell.Desktop.exe 或本机网页收件箱。")
        plan = projects.start(
            store, NAME, "输出一张可以点开的片头卡，不联网。", STEPS, "premiere-" + uuid.uuid4().hex
        )
    pid = plan["id"]
    print("续接命令 / Resume: python examples/premiere.py --resume", pid, flush=True)
    path = directory / f"HumanBell-{pid}.html"
    while plan["status"] == "active":
        nodes = {n["id"]: n for n in plan["steps"]}
        ready = plan["ready_ai"]
        if plan["blocked"]:
            print("这次先停在这里。保留已完成的内容。")
            projects.cancel(store, pid)
            return
        if "lines" in ready:
            projects.record(store, pid, "lines", " / ".join(TITLES))
        elif plan["ready_human"]:
            sid = plan["ready_human"][0]
            pick = sid == "pick"
            if not store.is_online():
                print("收件箱不在线，稍后可用上面的命令继续。")
                return
            store.create(
                "片头用哪一句？" if pick else "片头这声「叮」留吗？",
                "本机模板示例。只生成个人预览，不对外发布。",
                "也可以写下自己的标题。" if pick else "点「留着」才会加入提示音。",
                "我来排标题。" if pick else "我来生成一张可点击的片头。",
                options=TITLES if pick else ["留着", "去掉"],
                context="两句都写好了。" if pick else "标题已排好，点开文件即可预览。",
                project_id=pid,
                step_id=sid,
                request_key=f"premiere-{pid}-{sid}",
                seconds=10,
            )
        elif "media" in ready:
            # This branch is independent of the person's choice.
            sizes = [len(asset(file)) for file in ("mascot.webp", "ding.wav")]
            projects.record(store, pid, "media", f"铃铛与音效已编码，共 {sum(sizes)} 个字符。")
        elif "pick" in plan["needs_follow_up"]:
            title = nodes["pick"]["human_reply"]
            compose(title, False)
            store.finish(nodes["pick"]["call_id"], "标题已放进片头。")
        elif "layout" in ready:
            title = nodes["pick"]["human_reply"]
            draft = compose(title, False)
            projects.record(store, pid, "layout", f"已排版，静音预览长 {len(draft)} 个字符。")
        elif "sound" in plan["needs_follow_up"] or "export" in ready:
            chime = nodes["sound"]["human_reply"] == "留着"
            write_once(path, compose(nodes["pick"]["human_reply"], chime))
            if "export" in ready:
                projects.record(store, pid, "export", path.name)
            else:
                store.finish(
                    nodes["sound"]["call_id"],
                    ("有声" if chime else "静音") + "片头已保存，终端里有路径。",
                )
        else:
            waiting = next((n for n in nodes.values() if n["state"] in ACTIVE), None)
            if not waiting:
                raise SystemExit("No actionable step.")
            reply = store.collect(waiting["call_id"], timeout)
            if reply["status"] in ACTIVE:
                print("先保留这一步。回复后，可用上面的命令继续。")
                return
        plan = projects.status(store, pid, collect=True)
    if plan["status"] == "completed":
        print("片头已完成", path if path.is_file() else "请查看上次运行目录。")
        return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resume", metavar="ID")
    args = parser.parse_args()
    try:
        run(Store(), Path.cwd(), args.resume)
    except KeyboardInterrupt:
        print("\n已停止等待，原请求保留。")
