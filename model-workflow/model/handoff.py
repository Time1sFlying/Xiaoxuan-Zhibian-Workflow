"""Local index of a finished export. Relative links only. No scripts or remote assets."""

from base64 import b64encode
from html import escape
from pathlib import Path
from urllib.parse import quote

from .corpus import read
from .decoration import ALTERNATE, LABELS
from .word_preview import LIGHT_WORD, OTHER_WORD

CSS = """
*{box-sizing:border-box}
:root{--ink:#003f4d;--text:#21393e;--paper:#f1f6f5;--line:#c9dbd9;--accent:#ac3517}
body{margin:0;background:var(--paper);color:var(--text);font:15px/1.65 -apple-system,'PingFang SC','Microsoft YaHei',sans-serif;overflow-wrap:anywhere}
main{max-width:1100px;margin:auto;padding:24px 38px 46px}
header,.label,.screenhead,.tabs,.actions,.pictures,.assets{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
header,.screenhead{justify-content:space-between}
header{padding-bottom:16px;border-bottom:1px solid var(--line)}
.label{font-size:18px;font-weight:650;color:var(--ink)}
.label b{font-size:14px;font-weight:400;border-left:1px solid #aac3c2;padding-left:12px}
.status{font-size:13px;color:var(--accent);font-weight:600}
.tabs{gap:22px;padding:16px 0 0}
input{position:absolute;width:1px;height:1px;overflow:hidden;opacity:0}
label{display:inline-block;cursor:pointer;color:#49676a;padding:2px 0 5px;border-bottom:3px solid transparent}
label:hover,a:hover{color:var(--accent)}
a{color:var(--ink);text-decoration-thickness:1px;text-underline-offset:4px}
a:focus-visible{outline:3px solid var(--accent);outline-offset:5px}
.proof{display:none;grid-template-columns:minmax(0,1fr) 390px;gap:clamp(35px,6vw,84px);margin-top:23px}
.copy{padding-top:20px}
h1{font-size:clamp(29px,3.05vw,40px);line-height:1.35;letter-spacing:.01em;margin:0 0 14px;color:var(--ink);text-wrap:balance}
.summary{font-size:16px;margin:0 0 24px;color:#3b5c5f;text-wrap:balance}
.actions a{background:var(--ink);color:white;text-decoration:none;padding:10px 16px;font-size:14px;font-weight:600;border-radius:4px;border:1px solid var(--ink)}
.actions a+a{background:transparent;color:var(--ink)}
.actions a:hover{background:var(--accent);color:#fff;border-color:var(--accent)}
.hint{font-size:13px;line-height:1.7;margin:12px 0 18px;color:#50676b}
details{border-top:1px solid var(--line);padding:12px 0;font-size:14px}
summary{cursor:pointer;color:var(--ink);font-weight:600}
details ul{padding-left:20px;margin:8px 0}
.screenhead{font-size:13px;padding:0 0 9px;color:#435d62}
iframe{display:block;width:100%;height:clamp(495px,calc(100vh - 206px),785px);border:0;background:white;box-shadow:0 6px 28px #123d4412}
.assetblock{border-top:1px solid var(--line);padding-top:16px}
.assetblock h2{margin:0 0 10px;font-size:15px;color:var(--ink)}
.assets{display:grid;grid-template-columns:88px minmax(0,1fr);gap:16px;align-items:start}
.pictures{gap:9px 14px;font-size:13px}
.pictures .choices{display:flex;align-items:center;gap:5px 14px;flex-wrap:wrap;flex:0 0 100%}
.pictures img,.poster{width:100%;display:block}
.pictures .wide{display:block;width:min(317px,100%)}
.files{display:flex;flex-wrap:wrap;gap:18px;font-size:13px;padding-top:16px}
@media(max-width:890px){main{padding:20px}.proof{grid-template-columns:minmax(0,1fr) minmax(318px,43%);gap:30px}h1{font-size:28px}.actions a{padding:8px 10px}}
@media(max-width:735px){main{padding:17px 16px 38px}.label{font-size:16px}.label b{font-size:13px}.tabs{gap:6px 15px;font-size:14px}.proof{display:none;grid-template-columns:1fr;margin-top:12px;gap:24px}.copy{padding-top:8px}.status{font-size:12px}h1{font-size:26px}.summary{margin-bottom:16px}.screen{grid-row:2}iframe{height:78vh;min-height:440px}.assets{grid-template-columns:78px auto}.screenhead{font-weight:600}.files{gap:14px}}
"""


def link(path, text, *, download=False):
    attr = "download" if download else 'target="_blank" rel="noopener"'
    return f'<a href="{quote(path.as_posix())}" {attr}>{escape(text)}</a>'


def art_links(folder, prefix, heading):
    if not (folder / prefix / "海报.svg").is_file():
        return ""
    png = (folder / prefix / "双图封面.png").is_file()
    fmt = ".png" if png else ".svg"
    poster = quote((prefix / ("海报" + fmt)).as_posix())
    duo = quote((prefix / ("双图封面.png" if png else "横封面.svg")).as_posix())
    links = [link(prefix / ("海报" + fmt), "海报")]
    if png:
        links.extend(
            [link(prefix / "海报.svg", "可编辑海报"), link(prefix / "双图封面.png", "拼接双图")]
        )
    for base, title in [("横封面", "横图"), ("方封面", "方图"), ("秀米居中裁切封面", "居中版")]:
        links.append(link(prefix / (base + fmt), title))
    return f"""<div class="assetblock"><h2>{escape(heading)}</h2><div class="assets">
    <a href="{poster}" target="_blank" rel="noopener"><img class="poster" loading="lazy" src="{poster}" alt="打开海报"></a>
    <div class="pictures"><a href="{duo}" class="wide" target="_blank" rel="noopener"><img loading="lazy" src="{duo}" alt="打开封面"></a><div class="choices">{"".join(links)}</div></div></div></div>"""


def write_index(root, items, poster_dir=None):
    """Each item contains a tab label and a path relative to the output root."""
    root = Path(root)
    controls = []
    tabs = []
    panels = []
    styles = []
    gallery = (
        art_links(root, Path(poster_dir), "预告海报与封面" if len(items) > 1 else "海报与封面")
        if poster_dir
        else ""
    )
    for i, (name, directory) in enumerate(items):
        rel = Path(directory)
        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError("预览只接受包内文件")
        d = root / rel
        plan = read(d / "版式.json")
        report = read(d / "审核.json")
        copy = read(d / "稿件.json")
        checked = " checked" if i == 0 else ""
        controls.append(f'<input type="radio" name="proof" id="r{i}"{checked}>')
        tabs.append(f'<label for="r{i}">{escape(name)}</label>')
        styles.append(
            f"#r{i}:checked ~ .proof.p{i}{{display:grid}}#r{i}:checked ~ .tabs label[for=r{i}]{{color:var(--ink);font-weight:700;border-color:var(--accent)}}#r{i}:focus-visible ~ .tabs label[for=r{i}]{{outline:2px solid var(--accent);outline-offset:3px}}"
        )
        title = escape(plan["title"])
        summary = escape(plan["summary"])
        art = any(b["type"] == "image" for b in plan["blocks"])
        word = rel / ("秀米带图稿.docx" if art else "秀米文字稿.docx")
        buttons = link(word, "下载带图 Word" if art else "下载 Word", download=True)
        if (d / OTHER_WORD).is_file() and plan.get("decoration"):
            primary = plan["decoration"]["style"]
            buttons = link(word, "下载" + LABELS[primary] + "版", download=True)
            buttons += link(rel / OTHER_WORD, "下载" + LABELS[ALTERNATE[primary]] + "版", download=True)
        if (d / "秀米排版稿.docx").is_file():
            buttons = link(rel / "秀米排版稿.docx", "下载秀米排版稿", download=True) + buttons
        light = (d / LIGHT_WORD).is_file()
        if light:
            buttons += link(rel / LIGHT_WORD, "下载轻量 Word", download=True)
        # A file:// link to .md can open as text in Edge instead of downloading.
        encoded = b64encode((d / "秀米正文.md").read_bytes()).decode("ascii")
        buttons += f'<a href="data:text/markdown;charset=utf-8;base64,{encoded}" download="秀米正文.md">下载 Markdown</a>'
        extra = [
            link(rel / "标题摘要.txt", "标题和摘要"),
            link(rel / "审核.json", "审核记录"),
            link(rel / "版式.json", "版式数据"),
        ]
        if (d / "手机试读.html").is_file():
            buttons = link(rel / "手机试读.html", "手机试读与调格式") + buttons
            extra += [link(rel / "投稿格式.json", "下载投稿格式", download=True),
                      link(rel / "投稿核对.json", "投稿核对")]
        if (d / "改动记录.diff").exists():
            extra.append(link(rel / "改动记录.diff", "改稿差异"))
        for asset, info in plan["assets"].items():
            label = {"hero": "主图", "divider": "分隔图"}.get(asset, Path(info["path"]).stem)
            extra.append(link(rel / info["path"], label))
        options = "".join(f"<li>{escape(s)}</li>" for s in copy.get("title_options", []))
        notices = "".join(f"<li>{escape(w)}</li>" for w in report["warnings"] + report["manual"])
        alert = ""
        if report.get("asset_notice"):
            alert = f'<p class="status" role="status">{escape(report["asset_notice"])}</p>'
        preview = rel / "图文预览.html"
        estimate = rel / "Word导入预览.html"
        estimate_link = link(estimate, "看 Word 导入预估") if (root / estimate).is_file() else ""
        tip = "轻量稿用文字分隔。图片如显示为灰框，可从离线预览页逐张下载补图。" if light else "请核对文字和图位。"
        panels.append(f"""<section class="proof p{i}"><div class="copy">
        <h1>{title}</h1><p class="summary">{summary}</p><div class="actions">{buttons}</div>
        {alert}<p class="hint">秀米新建图文，选「更多 → 导入 Word/Excel/Markdown」。{tip}Markdown 需另配图。导入后填标题、摘要和封面，复核字号与署名。</p>
        <details><summary>备选标题</summary><ul>{options}</ul></details>
        <details><summary>审核提醒与文件</summary><ul>{notices}</ul><div class="files">{"".join(extra)}</div></details>
        {gallery}</div>
        <div class="screen"><div class="screenhead"><span>本地设计稿</span>{link(preview, "单独打开")}{estimate_link}</div>
        <iframe title="{escape(name)}正文" loading="lazy" src="{quote(preview.as_posix())}"></iframe>
        <p class="hint">秀米可能重设颜色、间距和尾标样式。请以导入后的手机预览为准。</p></div></section>""")
    heading = escape(plan["account"])
    badge = "测试稿，请勿发布" if plan.get("demo") else "待人工审核"
    content = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; frame-src 'self' file:; img-src 'self' file:; style-src 'unsafe-inline'">
    <title>{heading} · 稿件预览</title><style>{CSS}{"".join(styles)}</style></head>
    <body><main><header><div class="label">校宣智编<b>{heading}</b></div><span class="status">{badge}</span></header>
    {"".join(controls)}<div class="tabs">{"".join(tabs)}</div>{"".join(panels)}</main></body></html>"""
    (root / "打开预览.html").write_text(content, encoding="utf8")
