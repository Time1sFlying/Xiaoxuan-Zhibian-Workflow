"""One editable article plan, rendered without a browser, remote fonts, cookies or login."""

import base64
import hashlib
import re
from html import escape
from pathlib import Path

from . import decoration, editorial
from .corpus import dump
from .poster import load_art
from .review import check


def tokens(text):
    if text.count("**") % 2:
        raise ValueError("加粗标记没有成对出现")
    return [{"text": t, "bold": bool(i % 2)} for i, t in enumerate(text.split("**")) if t]


def plain(block):
    return "".join(t["text"] for t in block.get("runs", []))


PROFILES = {
    "record": ("班级纪实", 14, 2, 2, 12, "right", "#BAB4B4"),
    "field": ("实践图记", 14, 1.8, 1, 11, "right", "#A0A0A0"),
    "club": ("社团招新", 16, 1.8, 1, 12, "left", "#A0A0A0"),
    "campus": ("校园简报", 15, 1.6, 2, 12, "left", "#A0A0A0"),
}
LAYOUTS = {"classic": "基础图文", "journal": "社团手记", "brief": "活动速览", "invite": "社团邀约",
           **{key: values[0] for key, values in PROFILES.items()}}
READER_CSS = Path(__file__).with_name("reader_styles.css").read_text(encoding="utf8")


def choose_layout(value, facts):
    if value == "auto":
        if re.search("班会|班级活动|班团", facts["name"]):
            return "record"
        if facts["mode"] == "回顾" and re.search("走访|参访|社会实践|调研|研学|采风", facts["name"]):
            return "field"
        if re.search("招新|纳新|招募新|社团开放日", facts["name"]):
            return "club"
        if facts["mode"] == "通知":
            return "brief"
        if (facts["mode"] == "预告" and facts.get("signup") and
                not re.search("待确认|待定|待核实|待补充", facts["signup"]) and
                (re.search(r"观星|观月|赏月|夜游|读书会|画展|写生", facts["name"])
                 or editorial.workshop(facts))):
            return "invite"
        if facts["mode"] == "回顾" or re.search(
            r"手作|体验|漫步|夜游|音乐|心理|团辅|团体辅导|摄影|观星|读书|沙龙|放映|桌游|茶会", facts["name"]
        ):
            return "journal"
        return "brief" if facts["mode"] == "预告" else "classic"
    if not isinstance(value, str) or value not in LAYOUTS:
        raise ValueError("请选择已有的正文版式")
    return value


def arrange(plan, *, signup=False, event_name=None):
    """Move whole, recognizable sections only. Never summarize or slice user text."""
    blocks = plan["blocks"]
    style = plan["layout"]
    hero = blocks[1] if len(blocks) > 1 and blocks[1]["type"] == "image" else None
    if style not in ("journal", "brief", "club", "invite"):
        return
    start = 2 if hero else 1
    # A historical/closed status must remain visible above registration details.
    while (start < len(blocks) and blocks[start]["type"] == "paragraph"
           and re.search("往期|试稿|测试稿|报名已|已截止|已结束|已取消|活动延期", plain(blocks[start]))
           and len(plain(blocks[start])) <= 48):
        start += 1
    at = start
    if style in ("journal", "club", "invite") and hero:
        for row in blocks[start:start + 2]:
            if row["type"] not in ("paragraph", "quote") or len(plain(row)) > 70:
                break
            at += 1
    if style == "invite":
        # Keep the opening and the hero together, ahead of the first section.
        while start < len(blocks) and blocks[start]["type"] in ("paragraph", "quote"):
            start += 1
    elif style == "brief":
        while (start < len(blocks) and blocks[start]["type"] == "paragraph"
               and re.search("试排|请勿发布", plain(blocks[start]))):
            start += 1
        at = start
    if style == "brief" or (style == "invite" and plan["mode"] == "预告"):
        # Only a complete date/place group may jump ahead of the lead. Preserve
        # notes on eligibility / deadlines, and never detach a heading from its body.
        for i in range(start, len(blocks)):
            b = blocks[i]
            if style == "invite" and b["type"] in ("rule", "credit"):
                break
            if b["type"] != "section":
                continue
            title = plain(b).strip()
            if not (style == "invite" and title == event_name) and not re.fullmatch(
                r"(?:怎么参加|如何报名|时间与地点|关键信息|(?:活动|报名|参与|实用|基本)(?:信息|详情|须知|指南|方式|安排|时间地点|一览|速览))[：:]?",
                title
            ):
                continue
            end = i + 1
            while end < len(blocks) and blocks[end]["type"] not in ("section", "rule", "credit"):
                end += 1
            chunk = blocks[i:end]
            labels = [r["label"] for r in chunk if r["type"] == "fact"]
            required = {"时间", "地点"}
            if signup and style == "invite":
                required.add("报名")
            if not required.issubset(labels) or sum(len(plain(r)) for r in chunk) > 500:
                continue
            if style == "invite" and (len(set(labels)) != len(labels) or
                                      any(row["type"] == "fact" for row in blocks[start:i] + blocks[end:])):
                continue
            if style == "invite" and any(
                re.search("待确认|待定|待核实|待补充", plain(r)) for r in chunk if r["type"] == "fact"
            ):
                continue
            blocks[start:end] = chunk + blocks[start:i]
            if style == "brief":
                at += len(chunk)
            plan["frontloaded"] = True
            break
    if hero and at > 2:
        blocks.insert(at - 1, blocks.pop(1))
    section = 0
    for i, b in enumerate(blocks, 1):
        if b["type"] == "section":
            section += 1
        if "section" in b:
            b["section"] = section
        b["id"] = f"b{i:02}"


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
        caption = insertion.get("caption", "").strip()
        if caption and (re.search(r"[\r\n<>]|\*\*|\]\(", caption) or len(caption)>120):
            raise ValueError("请使用不超过 120 字的纯文本图注")
        slots.setdefault(matches[0], []).append((dict(type="image", asset=key, alt=alt), caption))
    if not slots:
        return pictures
    pieces = []
    for idx, block in enumerate(plan["blocks"]):
        pieces.append(block)
        for b, caption in slots.get(idx, []):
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
            if caption:
                pieces.append(dict(type="caption", runs=tokens(caption)))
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
        layout=choose_layout(theme.get("layout", "classic"), facts),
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

    if plan["layout"] in PROFILES:
        _, size, leading, tracking, credit, align, color = PROFILES[plan["layout"]]
        plan["typography"].update(size=size, line_height=leading, spacing=tracking)
        plan["typography"]["footer"].update(
            size=credit, align=align, color=color, line_height=leading, spacing=min(2, tracking)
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
        for k, label in [("date", "时间"), ("place", "地点"), ("signup", "报名"), *editorial.EXTRA.items()]
        if facts.get(k) and (k in ("date", "place") or
                             (facts["mode"] == "预告" and (k == "signup" or facts[k] in facts.get("required", []))))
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
    arrange(plan, signup=bool(facts.get("signup")), event_name=facts["name"])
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
        if t == "caption":
            out.append(plain(b))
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


def html_page(plan, art, divider_image=None, *, skeleton=False):
    """Local, self-contained reference. No script, tracker or external resource dependency."""
    c = plan["palette"]
    ink, rust, paper = c["ink"], c["accent"], c["paper"]
    ty = plan["typography"]
    foot = ty["footer"]
    journal = plan.get("layout") in ("journal", "invite")
    brief = plan.get("layout") == "brief"
    profile = plan.get("layout")
    reader_attr = f' data-reader="{profile}"' if profile in PROFILES else ""
    if plan.get("decoration"):
        reader_attr += ' data-illustrated'
    heading_style = ("text-align:center;font-weight:650;letter-spacing:2px" if journal
                     else "text-align:left;font-weight:700;letter-spacing:1px")
    base = f"font-size:{ty['size']}px;line-height:{ty['line_height']};letter-spacing:{ty['spacing']}px;text-align:justify;color:#3E3E3E;overflow-wrap:anywhere;"
    parts = []
    mode = {"预告": "活动预告", "回顾": "活动回顾", "通知": "通知"}[plan["mode"]]
    badge = "测试稿，请勿发布" if plan["demo"] else "待审核"
    parts.append(
        f'<section data-masthead style="display:flex;align-items:center;gap:4px 10px;flex-wrap:wrap;justify-content:space-between;font-size:12px;letter-spacing:1px;color:{ink};padding:5px 0 9px;border-bottom:2px solid {ink}"><b>{escape(plan["account"])}　/　{mode}</b><span style="color:{rust};white-space:nowrap">{badge}</span></section>'
    )
    blocks = plan["blocks"]
    lead = True
    before_section = True
    for i, b in enumerate(blocks):
        kind = b["type"]
        text = "".join(
            f'<strong style="color:{ink}">{escape(r["text"])}</strong>'
            if r["bold"]
            else escape(r["text"])
            for r in b.get("runs", [])
        )
        attr = f'id="{b["id"]}" data-kind="{kind}"'
        if kind == "image" and b.get("asset") == "hero":
            attr += " data-hero"
        if kind == "section":
            before_section = False
        if kind == "paragraph" and before_section:
            if len(plain(b)) <= 36:
                attr += " data-short"
            if lead and len(plain(b)) > 26:
                attr += " data-lead"
                lead = False
        if plan.get("decoration") and before_section and kind == "paragraph" and len(plain(b)) <= 28:
            attr += ' data-opening'
        if kind == "title":
            title_style = ("text-align:center;font-family:Songti SC,STSong,serif;font-weight:700"
                           if journal else "text-align:left")
            parts.append(
                f'<h1 {attr} style="margin:18px 0 14px;color:{ink};font-size:25px;{title_style};line-height:1.42;letter-spacing:1px;text-wrap:balance">{text}</h1>'
            )
        elif kind in ("image", "ornament"):
            src = "" if skeleton else (art[b["asset"]] if isinstance(art, dict) else art)
            margin = "20px 0 4px" if kind == "ornament" else "14px 0 20px"
            parts.append(
                f'<p {attr} style="margin:{margin};text-align:center"><img alt="{escape(b["alt"])}" src="{src}" style="max-width:100%;width:100%;height:auto;display:block;margin:0 auto"></p>'
            )
        elif kind == "caption":
            parts.append(f'<p {attr} style="text-align:center;margin:-7px 10px 18px;color:#888;font-size:12px;letter-spacing:1px">{text}</p>')
        elif kind == "section":
            n = b["section"]
            space = 4 if blocks[i - 1]["type"] == "ornament" else 23
            number = f'<span style="display:inline-block;border-bottom:2px solid {rust};color:{rust};font-size:15px;letter-spacing:1px;margin-right:12px;vertical-align:2px">{n:02}</span>'
            if journal:
                number = f'<span style="color:{rust};font:italic 18px Georgia,serif;margin-right:10px">{n:02}.</span>'
            if brief:
                number = f'<span style="display:inline-block;background:{ink};color:white;font:600 14px/24px Arial;padding:0 6px;margin-right:10px;vertical-align:2px">{n:02}</span>'
            if plan.get("decoration"):
                number = ""
                heading_style = "text-align:center;font-weight:600;letter-spacing:1px"
            parts.append(
                f'<h2 {attr} style="margin:{space}px 0 14px;line-height:1.5;color:{ink};font-size:19px;{heading_style}">{number}{text}</h2>'
            )
        elif kind == "subheading":
            parts.append(
                f'<h3 {attr} style="margin:14px 0 8px;font-size:16px;line-height:1.6;color:{ink}">{text}</h3>'
            )
        elif kind == "quote":
            quote_style = (f"text-align:center;font-family:Songti SC,STSong,serif;font-size:17px;line-height:1.85;border-block:1px solid {ink}55"
                           if journal else f"border-left:3px solid {rust};text-align:left")
            parts.append(
                f'<blockquote {attr} style="margin:14px 0;padding:12px 14px;{quote_style};background:{paper};color:{ink}">{text}</blockquote>'
            )
        elif kind == "fact":
            if blocks[i - 1]["type"] != "fact":
                parts.append(
                    f'<section data-info style="background:{paper};border-top:2px solid {ink};padding:8px 12px;margin:0 0 15px">'
                )
            line = f"border-bottom:1px solid {ink}30;" if blocks[i + 1]["type"] == "fact" else ""
            parts.append(
                f'<p {attr} style="margin:0;padding:8px 0;line-height:1.6;text-align:left;letter-spacing:1px;{line}"><b style="color:{rust};margin-right:12px">{b["label"]}</b>{text}</p>'
            )
            if blocks[i + 1]["type"] != "fact":
                parts.append("</section>")
        elif kind == "rule" and divider_image:
            data = "" if skeleton else base64.b64encode(divider_image).decode("ascii")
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
            intro = journal and i <= 3 and len(plain(b)) <= 70 and kind == "paragraph"
            intro_style = "text-align:center;line-height:1.9;letter-spacing:1px;" if intro else ""
            parts.append(
                f'<p {attr} style="{base}{intro_style}margin:0 0 {ty["paragraph_gap"]}px">{bullet}{text}</p>'
            )
    if skeleton:
        # Only the renderer builds this template. No HTML from Word or a saved project
        # is inserted. Images are bound in order to the DOCX blobs in the offline viewer.
        body = "\n".join(parts).replace(' src=""', '').replace(' src="data:image/png;base64,"', '')
        return f'<article{reader_attr} style="{base}">{body}</article>'
    return (
        '<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'; img-src data:\">"
        f"<title>{escape(plan['title'])}</title>"
        '<style>*{box-sizing:border-box}body{margin:0;background:#F2F1EE;font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}'
        "article{background:white;max-width:410px;margin:20px auto;padding:18px 10px 24px}@media(max-width:460px){article{max-width:none;margin:0 auto}}"
        "@media print{article{max-width:100%;margin:0}body{background:white}p,section{break-inside:avoid}h1,h2,h3{break-after:avoid}}</style>"
        f'<style>{READER_CSS}</style></head><body><article{reader_attr} style="{base}">' + "\n".join(parts) + "</article></body></html>\n"
    )


def export(folder, facts, copy, source, theme=None, art_path=None, *, insertions=(), notices=None):
    from .word import alternate_document, document, light_document, ornament

    art = load_art(art_path) if art_path else None
    plan = build(facts, copy, source, theme, art)
    pictures = add_pictures(plan, art, insertions)
    marks = decoration.apply((theme or {}).get("decoration", "original"), facts, plan, ornament, notices)
    images = decoration.with_marks(pictures, marks)
    divider_image = marks.get("divider")
    for name, asset in plan["assets"].items():
        dest = folder / asset["path"]
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(marks[name] if name in marks else
                         base64.b64decode(images[name].split(",")[1], validate=True))
    dump(folder / "版式.json", plan)
    (folder / "秀米正文.md").write_text(markdown(plan), encoding="utf8")
    (folder / "图文预览.html").write_text(html_page(plan, images, divider_image), encoding="utf8")
    word = folder / ("秀米带图稿.docx" if pictures else "秀米文字稿.docx")
    document(plan, images, word, divider_image)
    if plan.get("decoration"):
        try:
            issue = alternate_document(plan, pictures, word)
        except Exception as exc:
            issue = f"分节对照稿生成失败，已保留原稿（{type(exc).__name__}）"
        if issue and notices is not None:
            notices.append(issue)
    try:
        light_document(plan, images, folder)
    except Exception as exc:
        # An optional image conversion must never discard a complete primary export.
        if notices is None:
            import warnings
            warnings.warn(f"轻量 Word 生成失败，已保留原稿（{type(exc).__name__}）", stacklevel=2)
        else:
            notices.append(f"轻量 Word 生成失败，已保留原稿（{type(exc).__name__}）")
    return plan
