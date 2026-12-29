"""Build a single-file, network-free demo from the local inbox frontend."""

import argparse
import base64
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "humanbell/web"


def build() -> str:
    def data(name: str) -> str:
        mime = "image/svg+xml" if name.endswith(".svg") else "image/webp"
        return f"data:{mime};base64," + base64.b64encode((WEB / name).read_bytes()).decode()

    resources = {name: data(name) for name in ("bell.svg", "mascot.webp", "off.webp", "on.webp")}
    html = (WEB / "index.html").read_text(encoding="utf8")
    html = html.replace('data-mode="local"', 'data-mode="demo"')
    html = html.replace('href="bell.svg"', f'href="{resources["bell.svg"]}"')
    html = html.replace(
        '<link rel="stylesheet" href="style.css">',
        "<style>" + (WEB / "style.css").read_text(encoding="utf8") + "</style>",
    )
    for js in ("model.js", "app.js"):
        html = html.replace(f'  <script src="{js}" defer></script>\n', "")
    script = "\n".join((WEB / src).read_text(encoding="utf8") for src in ("model.js", "app.js"))
    if "</script" in script.lower():
        raise ValueError("Unexpected script closing tag")
    body = "<script>window.HB_ASSETS=" + json.dumps(resources) + ";\n" + script + "</script>"
    security = (
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
        "img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
        "connect-src 'none'; form-action 'none'; base-uri 'none'\">"
    )
    html = html.replace('<meta charset="utf-8">', '<meta charset="utf-8">\n  ' + security)
    return html.replace("</body>", body + "\n</body>")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", nargs="?", type=Path, default=ROOT / "docs/index.html")
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(build(), encoding="utf8", newline="\n")
    print(args.out.name, args.out.stat().st_size, "bytes")
