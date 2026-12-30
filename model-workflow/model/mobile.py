"""Offline, mobile-first design proof. Word import estimates stay independent."""
import base64
import json
import hashlib
import re
from html import escape
from pathlib import Path

from . import publication
from .corpus import read

HERE = Path(__file__).parent
CSS = (HERE / "mobile.css").read_text(encoding="utf8")
CSS_UNITS = {"size":"px","tracking":"px","inset":"px","gap":"px","indent":"em","figureInset":"px",
             "heading":"px","caption":"px","creditSize":"px","creditInset":"px","creditTracking":"px"}
FONTS = {"default":"var(--mobile-sans)", "sans":"var(--mobile-sans)",
         "serif":"'Songti SC','STSong','SimSun',serif"}


def styles(plan):
    p = publication.resolve(plan["reader"])
    rules = [f"--m-{k}:{p[k]}{CSS_UNITS.get(k,'')}" for k in
             [*CSS_UNITS,"alignment","leading","color","before","after","creditAlign","creditLeading","creditColor"]]
    rules.append("--m-font:"+FONTS[p["font"]])
    for k in ("ink","paper","accent"):
        color = plan["palette"][k]
        if not re.fullmatch("#[0-9a-fA-F]{6}", color):
            raise ValueError("请检查主题颜色")
        rules.append(f"--m-{k}:{color}")
    return ";".join(rules)


# Keep short quotes, counts and clock ranges together, while still allowing
# the browser to wrap a very long account name on a narrow screen.
UNIT = re.compile(r'(“[^”\n]{1,16}”|《[^》\n]{1,12}》|\d{1,2}[:：]\d\d(?:\s*[-–—~至]\s*\d{1,2}[:：]\d\d)?|'
                  r'\d{1,4}\s*(?:名|人|轮|个|月|日|年|分钟|小时|点)|（(?:星期|周)[一二三四五六日]）)')


def inline(row):
    def render_run(r):
        # On narrow columns the place can wrap between the building and the
        # room. Avoid splitting a floor or a short room name across lines.
        location = None
        if row.get("label") == "地点" and len(row["runs"]) == 1:
            from .layout import room_parts
            location = room_parts(r["text"])
        parts = ["",location[0],"",location[1],""] if location else UNIT.split(r["text"])
        content = "".join(f'<span class="m-unit">{escape(s)}</span>' if i%2 else escape(s)
                          for i,s in enumerate(parts))
        return "<strong>"+content+"</strong>" if r["bold"] else content
    return "".join(render_run(r) for r in row.get("runs", [])).replace("\n","<br>")


def short_passage(row):
    """Follow a two-line Word pause without modifying the source runs.

    Word's clause splitter already measures digit groups, Latin letters and
    spaces separately. Counting the raw string rejects lines like ‘6 人一桌’
    even if the whole first clause easily fits. Don't split a quoted phrase
    or turn ordinary body copy into three or more short display lines.
    """
    text=publication.plain(row)
    if row.get("type")=="fact" and row.get("label")=="报名" and len(text)>=13:
        from .word import phone_runs
        runs=phone_runs(row)
        if runs!=row["runs"]:
            return dict(row,runs=runs)
    if row.get("reading") or row.get("type") not in ("paragraph","quote") or not 16<=len(text)<=30:
        return row
    from .word import phone_runs
    from .layout import phrase_pause, scene_lines
    runs=phone_runs(row)
    broken="".join(r["text"] for r in runs)
    pair=broken.split("\n")
    if len(pair)==2 and broken==phrase_pause(text):
        return dict(row,runs=runs)
    if row.get("type")=="quote":
        return row
    if (len(pair)==2 and min(map(len,pair))>=6 and pair[0].endswith(("，","。","！","？","；"))
            and (max(map(len,pair))<=15 or broken==scene_lines(text))):
        return dict(row,runs=runs)
    return row


def plain_short_subtitle(row):
    """Split a two-part event name at the em dashes, never inside a word."""
    from .layout import balance_short
    name = publication.plain(row)
    return "——" in name and "\n——" in balance_short(name)


def repeats_masthead(title, rows, index):
    """Suppress only an immediate duplicate. Word still needs the event name in its body."""
    item = rows[index]
    if item.get("reading") != "subject" or item["type"] != "paragraph":
        return False
    name = publication.plain(item).strip()
    if not name or (name != title.strip() and not re.fullmatch(
            r"(?:活动)?(?:预告|回顾|通知|招新|招募)[丨｜|][ ]*"+re.escape(name),title.strip())):
        return False
    # Once the reader has started reading, a name belongs with its event
    # details. Only cover art, fixed headers and warnings may intervene.
    return all(b.get("reading") in ("notice","brand") or
               (b["type"]=="image" and b.get("asset")=="hero") for b in rows[:index])


def render(plan, images, *, skeleton=False):
    key = plan["edition"]
    if key not in publication.EDITIONS:
        raise ValueError("手机试读版式不存在")
    status = "试稿" if plan["demo"] else "待审核"
    title, account = escape(plan["title"]), escape(plan["account"])
    raw = [b for b in plan["blocks"] if b.get("reading") != "metadata"]
    elements = [f'<article class="m-article" data-edition="{key}" style="{escape(styles(plan))}">',
                f'<div data-masthead class="m-head"><h1>{title}</h1><div><span>{status}</span><b>{account}</b></div></div>']
    group = ""
    first_section = True
    def close():
        nonlocal group
        if group:
            elements.append("</div>")
            group = ""
    for i,b in enumerate(raw):
        kind = b["type"]
        prev = raw[i-1]["type"] if i else ""
        after = raw[i+1]["type"] if i+1 < len(raw) else ""
        role = b.get("reading","")
        text = inline(short_passage(b))
        if role == "subject" and plain_short_subtitle(b):
            text = text.replace("——", "<br>——", 1)
        elif role == "lead" and key == "letter":
            # Keep a short question with its subject rather than leaving a
            # pronoun dangling before the line break.
            from .layout import scene_lines
            parts = scene_lines(publication.plain(b)).split("\n")
            if len(parts) == 2 and len(b["runs"]) == 1:
                text = "<br>".join(inline({"runs":[dict(b["runs"][0],text=s)]}) for s in parts)
        attr = f'id="{escape(b["id"])}" data-kind="{escape(kind)}"'
        if role:
            attr += f' data-reading="{escape(role)}"'
        if role=="subject" and repeats_masthead(plan["title"],raw,i):
            # The offline DOCX emitter reads data-kind nodes even when hidden.
            attr += ' data-masthead-repeat hidden'
        if kind in ("section", "rule", "credit") or role == "brand" or b.get("asset") == "hero":
            close()
        if kind == "section":
            first_section = False
        if b.get("asset"):
            alt = escape(b.get("alt", "配图"))
            src = "" if skeleton else ' src="'+escape(images[b["asset"]])+'"'
            img = f'<img alt="{alt}"{src}>'
        if kind == "image":
            asset = escape(b["asset"])
            if i and prev != "image" and role != "brand":
                attr += ' data-before'
            if after and after != "caption" and role != "brand":
                attr += ' data-after'
            elements.append(f'<figure {attr} data-asset="{asset}">{img}</figure>')
        elif kind == "section":
            if b.get("band"):
                elements.append(f'<h2 {attr} data-band="{escape(publication.plain(b))}" data-asset="{escape(b["asset"])}">{img}</h2>')
            else:
                elements.append(f'<h2 {attr} data-n="{b["section"]:02}">{text}</h2>')
            # A single border around the whole passage, never nested templates.
            if after and after not in ("section","rule","credit","image"):
                group = "passage"
                elements.append('<div class="m-passage">')
        elif kind == "rule":
            elements.append(f'<div {attr}></div>')
        elif kind == "credit":
            label, sep, value = publication.plain(b).partition("丨")
            credit = ("org" if not sep or label in ("组织名称","主办单位") else
                      "picture" if label in ("图片","摄影","配图") else "name")
            if credit == "org" and label not in ("组织名称","主办单位"):
                value = publication.plain(b)
            elements.append(f'<p {attr} data-credit="{credit}" data-value="{escape(value)}">{text}</p>')
        elif kind == "fact":
            if len(publication.plain(b)) >= 36:
                attr += " data-detail"
            if group == "facts" or prev == "fact":
                attr += " data-continued"
            if not group and first_section:
                elements.append('<div class="m-facts">')
                group = "facts"
            elements.append(f'<div {attr}><b>{escape(b["label"])}</b><span>{text}</span></div>')
            if after != "fact" and group == "facts":
                close()
        elif kind == "subheading":
            elements.append(f'<h3 {attr}>{text}</h3>')
        else:
            elements.append(f'<p {attr}>{text}</p>')
    close()
    elements.append("</article>")
    article = "".join(elements)
    if skeleton:
        return article
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';img-src data:;style-src 'unsafe-inline';base-uri 'none'">
<title>{title} · 手机试读</title><style>body{{margin:0;background:white}}.m-article{{max-width:480px;margin:auto}}{CSS}</style></head>
<body>{article}</body></html>'''


def json_safe(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",",":")).replace("<",r"\u003c").replace(">",r"\u003e").replace("&",r"\u0026")


def word_fields(plan):
    """Reuse the native text runs. Avoid embedding project paths, model requests and private facts."""
    from .word import compact_facts, phone_runs

    blocks = [b for b in plan["blocks"] if b.get("reading") != "metadata"]
    rows = {}
    linked = compact_facts(blocks)
    for index, b in enumerate(blocks):
        if b["type"] in ("image", "credit", "ornament", "rule"):
            continue
        record = dict(runs=[dict(text=r["text"], bold=bool(r.get("bold"))) for r in phone_runs(b)])
        if b["type"] == "fact":
            record.update(label=b["label"], keep=index in linked,
                          whole=len(publication.plain(b)) <= 120)
        rows[b["id"]] = record
    old = any("往期活动" in publication.plain(b) or "历史活动" in publication.plain(b) for b in blocks)
    return dict(rows=rows, ink=plan["palette"]["ink"], accent=plan["palette"]["accent"],
                title=plan["title"], summary=plan["summary"], archive=old, letter=plan["edition"]=="letter",
                compact=len(blocks)>20 or (len(blocks)>=16 and any(b.get("role")=="balanced" for b in blocks)))


def edition_data(root, plan, report, assets, label=None, links=None):
    for asset in plan["assets"].values():
        file = root/asset["path"]
        if not file.resolve().is_relative_to(root.resolve()) or asset["mime"] not in ("image/jpeg","image/png"):
            raise ValueError("请使用本地校验过的版式素材")
        sha = asset["sha256"]
        if sha not in assets:
            src = file.read_bytes()
            if hashlib.sha256(src).hexdigest() != sha:
                raise ValueError("图片已变动，请重新导出")
            assets[sha] = "data:"+asset["mime"]+";base64,"+base64.b64encode(src).decode("ascii")
    return dict(label=label or publication.EDITIONS[plan["edition"]][0], article=render(plan,None,skeleton=True),
                edition=plan["edition"], profile=plan["reader"], report=report, wordFields=word_fields(plan),
                creditSlots=plan.get("creditSlots"), omitBlankCredits=plan.get("omitBlankCredits", False),
                media={k:v["sha256"] for k,v in plan["assets"].items()}, links=links or {},
                hint=publication.EDITIONS[plan["edition"]][1], summary=plan["summary"], account=plan["account"])


def book_html(pages, assets, *, served=False):
    data = dict(pages=pages, assets=assets, catalog=publication.catalog(), units=CSS_UNITS, fonts=FONTS)
    template = (HERE / "phone.html").read_text(encoding="utf8")
    # The local Word checker is also directly openable as HTML. Reuse its
    # self-contained ZIP writer, even when this book is sent as one offline file.
    common = (HERE/"word_preview.html").read_text(encoding="utf8")
    archive = re.search(r'<script id="zipStore">(.+?)</script>', common, re.S)
    if not archive:
        raise ValueError("缺少离线打包模块")
    from . import word_preview
    bridge = "\n".join((HERE/name).read_text(encoding="utf8") for name in
                       ("trial_in_reader.js", "proof_channel.js"))
    offline = word_preview.blank_page().replace("</body>", "<script>"+bridge+"</script></body>")
    portable = "'use strict';\n" + archive[1] + "\n" + "\n;\n".join(
        (HERE/name).read_text(encoding="utf8") for name in ("portable_word.js","portable_check.js"))
    values = {"STYLE":CSS+"\n"+(HERE/"reader_editor.css").read_text(encoding="utf8"),
              "EDITOR":(HERE/"reader_editor.js").read_text(encoding="utf8"),
              "SCRIPT":portable + "\n;\n" + (HERE/"phone.js").read_text(encoding="utf8"),
              "PROOF":json_safe(offline), "DATA":json_safe(data)}
    page = re.sub(r"\{\{(STYLE|EDITOR|SCRIPT|DATA|PROOF)\}\}", lambda m:values[m[1]], template)
    return page.replace("connect-src 'none'", "connect-src 'self'", 1) if served else page


def write_book(dest, pages, assets):
    dest.write_text(book_html(pages,assets), encoding="utf8")


def write_studio(root, plan, report):
    assets = {}
    page = edition_data(root, plan, report, assets)
    if (root/"秀米排版稿.docx").is_file():
        page["links"].update(styled="秀米排版稿.docx",proof="Word导入预览.html",
                             light="秀米轻量稿.docx",
                             word="秀米带图稿.docx" if (root/"秀米带图稿.docx").is_file() else "秀米文字稿.docx")
    write_book(root/"手机试读.html", [page], assets)


def served_collection(root, ids):
    """Only expose existing publications in this workspace, never caller-supplied paths."""
    from .studio import checksum
    if not 1 <= len(ids) <= 8 or len(ids) != len(set(ids)):
        raise ValueError("请选择 1 至 8 份不同的试读稿")
    pages,assets = [],{}
    for uid in ids:
        if not re.fullmatch("[0-9a-f]{32}", uid):
            raise ValueError("无效的版本号")
        folder = root / uid
        if folder.resolve().parent != root.resolve() or folder.is_symlink():
            raise ValueError("请使用本地原稿")
        project = read(folder/"project.json")
        plan = read(folder/"版式.json")
        if (project["id"] != uid or "reader" not in plan
                or checksum(plan) != read(folder/"审核.json")["layout"]["hash"]):
            raise ValueError("原稿已变动或缺少投稿格式，请选择完整的手机试读版本")
        links = {k:"/out/"+uid+"/"+("lite" if k=="light" else k) for k in ("proof","word","light","styled")
                 if ("lite" if k=="light" else k) in project["available"]}
        links["project"] = uid
        label = project.get("sampleLabel") or (publication.EDITIONS[plan["edition"]][0]+" · "+plan["reader"]["name"])
        if sum(len(v) for v in assets.values())+sum(a["bytes"]*4/3 for a in plan["assets"].values()
                if a["sha256"] not in assets) > 66_000_000:
            raise ValueError("所选版本的图片较大，请减少对照稿数量或分别试读")
        pages.append(edition_data(folder, plan, read(folder/"投稿核对.json"), assets, label, links))
    return book_html(pages,assets,served=True)


def collection(folders, dest):
    """Build a shareable comparison. Image bytes are deduplicated across reflows."""
    assets, pages = {}, []
    for title,folder in folders:
        plan = read(folder/"版式.json")
        report = read(folder/"投稿核对.json")
        links = {}
        for key,name in [("word","秀米带图稿.docx"),("word","秀米文字稿.docx"),("light","秀米轻量稿.docx"),("proof","Word导入预览.html"),("styled","秀米排版稿.docx")]:
            if (folder/name).is_file() and folder.resolve().is_relative_to(dest.parent.resolve()):
                links[key] = (folder/name).resolve().relative_to(dest.parent.resolve()).as_posix()
        pages.append(edition_data(folder,plan,report,assets,title,links))
    write_book(dest,pages,assets)
