"""One editable article plan, rendered without a browser, remote fonts, cookies or login."""

import base64
import hashlib
import re
from html import escape

from .corpus import dump
from .poster import load_art
from .review import check


def tokens(text):
    if text.count("**") % 2:
        raise ValueError("加粗标记没有成对出现")
    return [{"text": t, "bold": bool(i % 2)} for i, t in enumerate(text.split("**")) if t]


def plain(block):
    return "".join(t["text"] for t in block.get("runs", []))


def add_pictures(plan, art, insertions):
    """Place user-selected files after unique text anchors. Never take paths from model prose."""
    pictures = {"hero": art} if art else {}
    slots = {}
    for i, insertion in enumerate(insertions or (), start=1):
        anchor = insertion["after"].strip()
        alt = insertion["alt"].strip()
        if not anchor or not alt:
            raise ValueError("请给每张图指定相邻段落和图片说明")
        matches = [
            idx for idx, block in enumerate(plan["blocks"])
            if block["type"] in ("section", "subheading", "paragraph", "quote", "fact", "bullet")
            and plain(block).strip() == anchor
        ]
        if len(matches) != 1:
            raise ValueError("配图位置不存在或匹配多次，请重新选段落")
        key = f"inline{i:02}"
        pictures[key] = load_art(insertion["path"])
        slots.setdefault(matches[0], []).append(dict(type="image", asset=key, alt=alt))
    if not slots:
        return pictures
    pieces = []
    for idx, block in enumerate(plan["blocks"]):
        pieces.append(block)
        for b in slots.get(idx, []):
            url = pictures[b["asset"]]
            mime, encoded = url.split(",", 1)
            ext = "png" if mime.startswith("data:image/png") else "jpg"
            binary = base64.b64decode(encoded, validate=True)
            plan["assets"][b["asset"]] = dict(
                path=f"素材/正文图-{b['asset'][6:]}.{ext}",
                bytes=len(binary), mime=mime[5:].split(";")[0],
                sha256=hashlib.sha256(binary).hexdigest(),
            )
            pieces.append(b)
    for i, block in enumerate(pieces, 1):
        block["id"] = f"b{i:02}"
    plan["blocks"] = pieces
    return pictures


def build(facts, copy, md, theme=None, art=None):
    result = check(facts, copy)
    if result["errors"]:
        raise ValueError("；".join(result["errors"]))
    if theme is not None and not isinstance(theme, dict):
        raise ValueError("主题须为对象")
    theme = theme or {}
    colors = {
        k: theme.get(k, v)
        for k, v in {"ink": "#004457", "accent": "#BD3516", "paper": "#FFF1D0"}.items()
    }
    if any(
        not isinstance(v, str) or not re.fullmatch(r"#[a-fA-F0-9]{6}", v) for v in colors.values()
    ):
        raise ValueError("请为版面设置六位十六进制颜色")
    divider = theme.get("divider", "line")
    if divider not in ("line", "ginkgo"):
        raise ValueError("分隔符应为 line 或 ginkgo")
    main, sep, tail = md.strip().rpartition("\n\n---\n\n")
    if not sep or not main.startswith("# "):
        raise ValueError("缺少标题或独立尾标")
    short = facts.get("display_title") or re.split("[丨|｜]", copy["title"], 1)[-1].strip()
    if not short:
        short = copy["title"]
    plan = dict(
        schema="sqtp.layout.v1",
        event_id=facts["event_id"],
        account=facts["account"],
        mode=facts["mode"],
        demo=bool(facts.get("demo")),
        title=copy["title"],
        summary=copy["summary"],
        palette=colors,
        typography=dict(
            font="default",
            size=15,
            spacing=2,
            line_height=1.6,
            margin=10,
            paragraph_gap=8,
            footer=dict(size=12, spacing=1, line_height=1.6, color="#A0A0A0", align="left"),
        ),
        divider=divider,
        assets={},
        blocks=[],
    )

    def add(kind, s="", **kw):
        row = dict(id=f"b{len(plan['blocks']) + 1:02}", type=kind, **kw)
        if s:
            row["runs"] = tokens(s)
        plan["blocks"].append(row)

    add("title", short)
    if art:
        data = base64.b64decode(art.split(",")[1], validate=True)
        mime = art[5:].split(";")[0]
        plan["assets"]["hero"] = dict(
            sha256=hashlib.sha256(data).hexdigest(),
            mime=mime,
            bytes=len(data),
            path="素材/主视觉." + ("png" if mime == "image/png" else "jpg"),
        )
        add("image", asset="hero", alt=facts["name"] + "主题插画")
    entries = {
        facts[k]: label
        for k, label in [("date", "时间"), ("place", "地点"), ("signup", "报名")]
        if facts.get(k) and (k != "signup" or facts["mode"] == "预告")
    }
    count = 0
    for line in main.split("\n")[1:]:
        line = line.strip()
        if not line:
            continue
        if re.match(r"^(?:\|.*\||:?-{2,}:?\s*\||#{4,}\s|#\s|~~~)", line) or re.search(
            r"\[.+?\]\(", line
        ):
            raise ValueError(
                "请改用自然段、二三级标题、引用、加粗或列表，不要使用表格、嵌套主标题或链接标记"
            )
        if line == "---":
            add("rule")
        elif m := re.fullmatch(r"(##|###)\s+(.+)", line):
            if m[1] == "##":
                count += 1
            add("section" if m[1] == "##" else "subheading", m[2], section=count)
        elif line.startswith("> "):
            add("quote", line[2:])
        elif line.startswith(("- ", "* ")):
            add("bullet", line[2:])
        else:
            bare = line.replace("**", "")
            value = next(
                (
                    v
                    for v, label in entries.items()
                    if bare == v or re.sub(r"^" + label + r"[：:\s]+", "", bare) == v
                ),
                None,
            )
            if value:
                add("fact", value, label=entries[value])
            else:
                add("paragraph", line)
    if plan["blocks"][-1]["type"] != "rule":
        add("rule")
    for row in tail.splitlines():
        if row.strip():
            add("credit", row.strip())
    content = "\n".join(plain(b) for b in plan["blocks"] if b["type"] not in ("credit", "title"))
    for target in [facts["name"], *entries, *facts.get("required", [])]:
        if target not in content:
            raise ValueError("排版后未能逐字保留已确认内容「" + target + "」")
    return plan


def markdown(plan):
    out = []
    credits = []
    for b in plan["blocks"]:
        t = b["type"]
        text = "".join(
            ("**" + r["text"] + "**" if r["bold"] else r["text"]) for r in b.get("runs", [])
        )
        if t == "title":
            out.append("# **" + plain(b) + "**")
        if t == "section":
            out.append("## **" + plain(b) + "**")
        if t == "subheading":
            out.append("### **" + plain(b) + "**")
        if t == "paragraph":
            out.append(text)
        if t == "fact":
            out.append("**" + b["label"] + "**　" + text)
        if t == "quote":
            out.append("> " + text)
        if t == "bullet":
            out.append("- " + text)
        if t == "rule":
            out.append("---")
        if t == "credit":
            credits.append(text)
    out.append("  \n".join(credits))
    return "\n\n".join(out) + "\n"


def html_page(plan, art, divider_image=None):
    """Local, self-contained reference. No script, tracker or external resource dependency."""
    c = plan["palette"]
    ink, rust, paper = c["ink"], c["accent"], c["paper"]
    ty = plan["typography"]
    foot = ty["footer"]
    base = f"font-size:{ty['size']}px;line-height:{ty['line_height']};letter-spacing:{ty['spacing']}px;text-align:justify;color:#3E3E3E;overflow-wrap:anywhere;"
    parts = []
    mode = {"预告": "活动预告", "回顾": "活动回顾", "通知": "通知"}[plan["mode"]]
    badge = "模拟活动 · 非真实通知" if plan["demo"] else "待审核"
    parts.append(
        f'<section style="display:flex;align-items:center;justify-content:space-between;font-size:12px;letter-spacing:1px;color:{ink};padding:5px 0 9px;border-bottom:2px solid {ink}"><b>{escape(plan["account"])}　/　{mode}</b><span style="color:{rust}">{badge}</span></section>'
    )
    blocks = plan["blocks"]
    for i, b in enumerate(blocks):
        kind = b["type"]
        text = "".join(
            f'<strong style="color:{ink}">{escape(r["text"])}</strong>'
            if r["bold"]
            else escape(r["text"])
            for r in b.get("runs", [])
        )
        attr = f'id="{b["id"]}" data-kind="{kind}"'
        if kind == "title":
            parts.append(
                f'<h1 {attr} style="margin:18px 0 14px;color:{ink};font-size:clamp(22px,6vw,27px);text-align:left;line-height:1.42;letter-spacing:1px;text-wrap:balance">{text}</h1>'
            )
        elif kind == "image":
            src = art[b["asset"]] if isinstance(art, dict) else art
            parts.append(
                f'<p {attr} style="margin:12px 0 18px;text-align:center"><img alt="{escape(b["alt"])}" src="{src}" style="max-width:100%;width:100%;height:auto;display:block;margin:0 auto"></p>'
            )
        elif kind == "section":
            n = b["section"]
            parts.append(
                f'<h2 {attr} style="margin:23px 0 12px;line-height:1.5;letter-spacing:1px;color:{ink};font-size:19px;text-align:left"><span style="display:inline-block;border-bottom:2px solid {rust};color:{rust};font-size:15px;letter-spacing:1px;margin-right:12px;vertical-align:2px">{n:02}</span>{text}</h2>'
            )
        elif kind == "subheading":
            parts.append(
                f'<h3 {attr} style="margin:14px 0 8px;font-size:16px;line-height:1.6;color:{ink}">{text}</h3>'
            )
        elif kind == "quote":
            parts.append(
                f'<blockquote {attr} style="margin:12px 0;padding:8px 12px;border-left:3px solid {rust};background:{paper};color:{ink};text-align:left">{text}</blockquote>'
            )
        elif kind == "fact":
            if blocks[i - 1]["type"] != "fact":
                parts.append(
                    f'<section style="background:{paper};border-top:2px solid {ink};padding:8px 12px;margin:0 0 15px">'
                )
            line = f"border-bottom:1px solid {ink}30;" if blocks[i + 1]["type"] == "fact" else ""
            parts.append(
                f'<p {attr} style="margin:0;padding:8px 0;line-height:1.6;text-align:left;letter-spacing:1px;{line}"><b style="color:{rust};margin-right:12px">{b["label"]}</b>{text}</p>'
            )
            if blocks[i + 1]["type"] != "fact":
                parts.append("</section>")
        elif kind == "rule" and divider_image:
            data = base64.b64encode(divider_image).decode("ascii")
            parts.append(
                f'<section {attr} aria-hidden="true" style="margin:20px 0 12px"><img src="data:image/png;base64,{data}" alt="" style="width:100%;display:block;height:auto"></section>'
            )
        elif kind == "rule":
            parts.append(
                f'<section {attr} aria-hidden="true" style="margin:24px 0 15px;display:flex;align-items:center;height:5px"><span style="height:2px;background:{ink};flex:auto"></span><span style="height:5px;background:{rust};width:8%;margin:0 0 0 5px"></span></section>'
            )
        elif kind == "credit":
            parts.append(
                f'<p {attr} style="font-size:{foot["size"]}px;color:{foot["color"]};text-align:{foot["align"]};line-height:{foot["line_height"]};letter-spacing:{foot["spacing"]}px;margin:0 0 3px">{text}</p>'
            )
        else:
            bullet = "•　" if kind == "bullet" else ""
            parts.append(
                f'<p {attr} style="{base}margin:0 0 {ty["paragraph_gap"]}px">{bullet}{text}</p>'
            )
    return (
        '<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'; img-src data:\">"
        f"<title>{escape(plan['title'])}</title>"
        '<style>*{box-sizing:border-box}body{margin:0;background:#F2F1EE;font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}'
        "article{background:white;max-width:410px;margin:20px auto;padding:18px 10px 24px}@media(max-width:460px){article{max-width:none;margin:0 auto}}"
        "@media print{article{max-width:100%;margin:0}body{background:white}p,section{break-inside:avoid}h1,h2,h3{break-after:avoid}}</style>"
        f'</head><body><article style="{base}">' + "\n".join(parts) + "</article></body></html>\n"
    )


def export(folder, facts, copy, source, theme=None, art_path=None, *, insertions=()):
    from .word import document, ornament

    art = load_art(art_path) if art_path else None
    plan = build(facts, copy, source, theme, art)
    pictures = add_pictures(plan, art, insertions)
    divider_image = ornament(plan["palette"]["ink"], plan["palette"]["accent"], plan["divider"])
    if divider_image:
        plan["assets"]["divider"] = dict(
            sha256=hashlib.sha256(divider_image).hexdigest(),
            mime="image/png",
            bytes=len(divider_image),
            path="素材/分隔图.png",
        )
        for block in plan["blocks"]:
            if block["type"] == "rule":
                block["asset"] = "divider"
    for name, asset in plan["assets"].items():
        dest = folder / asset["path"]
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(
            divider_image
            if name == "divider"
            else base64.b64decode(pictures[name].split(",")[1], validate=True)
        )
    dump(folder / "版式.json", plan)
    (folder / "秀米正文.md").write_text(markdown(plan), encoding="utf8")
    (folder / "图文预览.html").write_text(html_page(plan, pictures, divider_image), encoding="utf8")
    word = folder / ("秀米带图稿.docx" if pictures else "秀米文字稿.docx")
    document(plan, pictures, word, divider_image)
    return plan
