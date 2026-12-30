"""Generate an ordinary, self-contained Word file for the native document importer."""

import base64
import re
import subprocess
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.image.image import Image as WordImage
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image, ImageOps

from .layout import (balance_short, credit_lines, join_steps, narrow_lines, paragraph_pause,
                     phrase_pause, plain, reading_lines, room_parts, scene_lines)
from . import decoration, word_preview
from .visual import LIBRARY
from .word_preview import LIGHT_WORD

COMPACT_FROM = 150_000


def compact_picture(raw):
    """Size a second Word copy for phones. Never recrop or overwrite an asset."""
    if len(raw) < COMPACT_FROM:
        return raw
    with Image.open(BytesIO(raw)) as image:
        if image.width * image.height > 48_000_000 or getattr(image, "is_animated", False):
            return raw
        oriented = ImageOps.exif_transpose(image)
        oriented.thumbnail((1080, 1800), Image.Resampling.LANCZOS)
        out = BytesIO()
        if "A" in oriented.getbands() or "transparency" in oriented.info:
            # Do not give transparent illustrations an opaque or black background.
            oriented.save(out, "PNG", optimize=True)
        else:
            oriented.convert("RGB").save(out, "JPEG", quality=88, optimize=True)
        packed = out.getvalue()
        return packed if len(packed) < len(raw) else raw


def light_document(plan, images, folder):
    """Write the optional second DOCX only after rendering has succeeded."""
    has_marks = any(b["type"] in ("rule", "ornament") for b in plan["blocks"])
    # A text-only, short reader can still benefit from graphic headings.
    styled = False
    if plan.get("reader") and plan["reader"].get("xiumiStyle")!="off" and not has_marks:
        styled = any(b["type"] in ("section","subheading","fact") for b in plan["blocks"])
    if not (has_marks or styled) and not any(a["bytes"] >= COMPACT_FROM for a in plan["assets"].values()):
        return
    stream = BytesIO()
    document(plan, images, stream, light=True)
    if not (has_marks or styled) and stream.tell() >= (folder / "秀米带图稿.docx").stat().st_size:
        return
    _atomic_word(folder / LIGHT_WORD, stream)


def _atomic_word(target, stream):
    pending = target.with_suffix(".part")
    try:
        pending.write_bytes(stream.getbuffer())
        pending.replace(target)
    finally:
        pending.unlink(missing_ok=True)


def alternate_document(plan, pictures, word):
    """Keep the same body and inline photos. Repaint only the section marks."""
    limit = word_preview.MAX_COMPANION_BYTES
    if word.stat().st_size > limit:
        return "Word 超过 8 MB，未生成分节对照稿。可在创作中心用原稿重排。"
    selected = plan["decoration"]
    alternate = dict(selected, style=decoration.ALTERNATE[selected["style"]])
    marks = decoration.paint(alternate, plan["palette"], ornament)
    if not marks:
        return "另一套分节图无法绘制，已保留原稿。"
    stream = BytesIO()
    document(plan, decoration.with_marks(pictures, marks), stream, marks["divider"])
    if stream.tell() > limit:
        return "分节对照稿超过 8 MB，已保留原稿。可在创作中心单独重排。"
    _atomic_word(word.parent / word_preview.OTHER_WORD, stream)


@lru_cache(maxsize=16)
def ornament(ink, accent, divider):
    if divider == "trail-scene-0" and (LIBRARY/"folio-back.png").is_file():
        return (LIBRARY/"folio-back.png").read_bytes()
    try:
        process = subprocess.run(
            ["node", str(Path(__file__).with_name("ornament.cjs")), ink, accent, divider],
            capture_output=True,
            timeout=20,
        )
    except FileNotFoundError:
        return None
    if process.returncode == 2:
        return None
    if process.returncode or not process.stdout.startswith(b"\x89PNG"):
        raise ValueError("分隔图绘制失败，请核实主题和 sharp 安装")
    return process.stdout


def style_run(run, color, bold=False, size=None):
    run.bold = bold
    run.font.color.rgb = RGBColor.from_string(color.lstrip("#"))
    if size:
        run.font.size = Pt(size)


def line(paragraph, color, side="bottom"):
    border = OxmlElement("w:pBdr")
    rule = OxmlElement("w:" + side)
    for k, v in dict(val="single", sz="10", space="4", color=color.lstrip("#")).items():
        rule.set(qn("w:" + k), v)
    border.append(rule)
    paragraph._p.get_or_add_pPr().append(border)


def picture(p, data, inches, description):
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.line_spacing = 1.0
    # Word cannot split a picture over pages. Leave room for a heading and caption.
    image = WordImage.from_blob(data)
    width = min(inches, 7.3 * image.px_width / image.px_height)
    frame = p.add_run().add_picture(
        BytesIO(data), width=Inches(width), height=Inches(width * image.px_height / image.px_width)
    )
    frame._inline.docPr.set("descr", description)


def compact_facts(blocks):
    """Join short runs of logistics even when a subject line replaces a heading."""
    links = set()
    start = 0
    while start < len(blocks):
        if blocks[start]["type"] != "fact":
            start += 1
            continue
        stop = start + 1
        while stop < len(blocks) and blocks[stop]["type"] == "fact":
            stop += 1
        group = blocks[start:stop]
        if len(group) <= 6 and sum(len(plain(row)) for row in group) <= 210:
            links.update(range(start, stop - 1))
        start = stop
    return links


def document(plan, art, dest, divider_image=None, *, light=False):
    if "reader" in plan:
        plan = dict(plan, blocks=[b for b in plan["blocks"] if b.get("reading") != "metadata"])
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Inches(8.5)
    sec.page_height = Inches(11)
    sec.left_margin = sec.right_margin = Inches(1.15 if plan.get("decoration") else 0.95)
    sec.top_margin = sec.bottom_margin = Inches(0.62)
    doc.core_properties.title = plan["title"]
    doc.core_properties.subject = plan["summary"]
    if any("往期活动" in plain(b) or "历史活动" in plain(b) for b in plan["blocks"]):
        doc.core_properties.keywords = "历史活动"
    doc.core_properties.author = "校宣智编"
    doc.core_properties.comments = ""
    palette = plan["palette"]
    ink, rust = palette["ink"], palette["accent"]
    decorated = bool(plan.get("decoration"))
    journal = plan.get("layout") in ("journal", "club", "invite", "story")
    story = plan.get("layout") == "story"
    before_section = True
    ty = plan["typography"]
    # Preserve a complete credit block when a short article has many small paragraphs.
    balanced = any(row.get("role") == "balanced" for row in plan["blocks"])
    compact = len(plan["blocks"]) > 20 or (balanced and len(plan["blocks"]) >= 16)
    art_width = 3.35 if compact else 4.05
    if compact:
        sec.top_margin = sec.bottom_margin = Inches(0.5)
    if balanced and not story:
        sec.page_width, sec.page_height = Inches(8.27), Inches(11.69)
    if story:
        sec.page_width, sec.page_height = Inches(8.27), Inches(11.69)
        sec.left_margin = sec.right_margin = Inches(1.37)
        art_width = 3.9 if compact else 4.35
    if "reader" in plan:
        # Match the edges of illustrations, banners and text. A4 also gives
        # short articles a little more room for their closing credits.
        sec.page_width, sec.page_height = Inches(8.27), Inches(11.69)
        sec.top_margin = sec.bottom_margin = Inches(.50 if compact else .55)
        sec.left_margin = sec.right_margin = (sec.page_width - Inches(5.4)) // 2
        compat = doc.settings.element.find(qn("w:compat"))
        if compat is not None and compat.find(qn("w:doNotExpandShiftReturn")) is None:
            compat.insert(0, OxmlElement("w:doNotExpandShiftReturn"))
    text = "#3E3E3E"
    for name, size, color, before, after in [
        ("Normal", ty["size"] * 0.75, text, 0, 3 if compact else 5),
        ("Title", 19, ink, 0, 6),
        ("Heading 2", 14, ink, 7, 4),
        ("Heading 3", 12, ink, 6, 3),
    ]:
        s = doc.styles[name]
        s.font.name = "Times New Roman"
        s.font.size = Pt(size)
        s.font.bold = name != "Normal"
        s.font.color.rgb = RGBColor.from_string(color[1:])
        s.paragraph_format.space_after = Pt(after)
        s.paragraph_format.space_before = Pt(before)
        s.paragraph_format.line_spacing = 1.14
        fonts = s.element.get_or_add_rPr().rFonts
        for a in list(fonts.attrib):
            if "theme" in a.lower():
                del fonts.attrib[a]
        fonts.set(qn("w:eastAsia"), "Songti SC" if story and name == "Title" else "PingFang SC")
        for n in s.element.xpath("./w:pPr/w:pBdr/w:bottom"):
            n.set(qn("w:val"), "nil")
    # Keep a compact event-information section together without forcing page breaks.
    blocks = plan["blocks"]
    keep = compact_facts(blocks) if "reader" in plan else set()
    for start, block in enumerate(blocks):
        if block["type"] != "section":
            continue
        stop = start + 1
        while stop < len(blocks) and blocks[stop]["type"] in ("fact", "paragraph", "bullet"):
            stop += 1
        group = blocks[start + 1:stop]
        length = sum(len(plain(row)) for row in group)
        if story and any(row["type"] == "fact" for row in group):
            # Keep the ornament, notice, title and logistics together on paper.
            # Hard page breaks could introduce another text box after import.
            last_fact = max(i for i,row in enumerate(group) if row["type"] == "fact")
            if last_fact <= 8 and sum(len(plain(row)) for row in group[:last_fact+1]) <= 395:
                keep.update(range(start + 1, start + 1 + last_fact))
        if ((len(group) <= 6 and length <= 320 and sum(row["type"] == "fact" for row in group) >= 2)
                or (decorated and len(group) <= 4 and length <= 125)):
            keep.update(range(start + 1, stop - 1))
    # Bind a short lead-in to its illustration and editable caption on the printed page.
    for i, block in enumerate(blocks[:-1]):
        if "reader" in plan:
            # A short, bold paragraph can be an editable subhead. Never
            # strand it at the page bottom, or let just a rule and one
            # signature start a new sheet. No extra blank lines in Xiumi.
            if (block["type"] == "paragraph" and not block.get("reading")
                    and 0 < len(plain(block)) <= 24 and all(r.get("bold") for r in block["runs"])
                    and blocks[i+1]["type"] in ("paragraph","quote")):
                keep.add(i)
            if (block["type"] in ("fact","paragraph") and len(plain(block)) <= 160
                    and blocks[i+1]["type"] == "rule" and i+2 < len(blocks)
                    and blocks[i+2]["type"] == "credit"):
                keep.add(i)
        if (block["type"] in ("paragraph", "quote") and len(plain(block)) <= 28
                and blocks[i+1]["type"] == "image" and blocks[i+1].get("asset") != "hero"):
            keep.add(i)
        if (decorated and (block["type"] == "paragraph" or (balanced and block["type"] == "fact"))
                and len(plain(block)) <= 85
                and blocks[i+1]["type"] == "rule" and i+2 < len(blocks)
                and blocks[i+2]["type"] == "credit"):
            keep.add(i)
    for index, b in enumerate(blocks):
        t = b["type"]
        if b.get("band") and not light:
            p = doc.add_paragraph()
            picture(p, base64.b64decode(art[b["asset"]].split(",")[1], validate=True),
                    5.4, "插画题签 · " + b["alt"])
            p.paragraph_format.keep_with_next = True
        elif t == "title":
            p = doc.add_heading(reading_lines(b, plain(b)), level=0)
            if journal or decorated:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.keep_with_next = True
        elif light and t in ("ornament", "rule"):
            # A short, editable separator never turns into a square image placeholder.
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(2)
            style_run(p.add_run("·　·　·" if t == "ornament" else "——"), ink, size=10)
        elif t in ("image", "ornament"):
            p = doc.add_paragraph()
            src = art[b["asset"]] if isinstance(art, dict) else art
            width = 4.05 if t == "ornament" else art_width
            if "reader" in plan:
                width = 5.4 - (0 if b.get("reading") == "brand" else plan["reader"]["figureInset"] / 48)
            raw = base64.b64decode(src.split(",")[1], validate=True)
            picture(p, compact_picture(raw) if light else raw, width, b["alt"])
            if index + 1 < len(blocks) and blocks[index + 1]["type"] == "caption":
                p.paragraph_format.keep_with_next = True
                p.paragraph_format.space_after = Pt(3)
            if t == "ornament":
                p.paragraph_format.keep_with_next = True
                p.paragraph_format.space_after = Pt(0)
        elif t in ("section", "subheading"):
            # Mixed-size leading runs are treated as ordinary text by Xiumi's Word importer.
            before_section = False
            prefix = f"{b['section']:02}　" if t == "section" and not decorated and "reader" not in plan else ""
            p = doc.add_heading(prefix + plain(b), level=2 if t == "section" else 3)
            if index and blocks[index - 1]["type"] == "ornament":
                p.paragraph_format.space_before = Pt(2)
            if (journal or decorated) and t == "section":
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif t == "rule":
            p = doc.add_paragraph()
            if divider_image:
                picture(p, divider_image, 4.05, "分隔线")
            else:
                line(p, ink)
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(3)
        elif t == "caption":
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            style_run(p.add_run(plain(b)), "#888888", size=9)
            p.paragraph_format.space_after = Pt(6)
        elif t == "credit":
            p = doc.add_paragraph()
            if ty["footer"]["align"] == "right":
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            elif ty["footer"]["align"] == "center":
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            credit = credit_lines(plain(b)) if "reader" in plan else plain(b)
            style_run(p.add_run(credit), ty["footer"]["color"], size=ty["footer"]["size"] * 0.75)
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.line_spacing = 1.05
            p.paragraph_format.keep_with_next = b is not plan["blocks"][-1]
        else:
            p = doc.add_paragraph()
            if index in keep:
                p.paragraph_format.keep_with_next = True
            if t == "fact":
                style_run(p.add_run(b["label"] + "　"), rust, True)
                p.paragraph_format.space_after = Pt(3)
                if story:
                    indent = Pt((len(b["label"]) + 1) * ty["size"] * .75)
                    p.paragraph_format.left_indent = indent
                    p.paragraph_format.first_line_indent = -indent
                    p.paragraph_format.space_after = Pt(9)
                    p.paragraph_format.keep_together = True
            if t == "quote":
                p.paragraph_format.left_indent = Pt(10)
                line(p, rust, "left")
            if t in ("fact", "quote") and plan.get("layout") in ("journal", "brief"):
                shade = OxmlElement("w:shd")
                shade.set(qn("w:fill"), palette["paper"][1:])
                p._p.get_or_add_pPr().append(shade)
            if story and t == "paragraph":
                if b.get("role") in ("notice", "intro", "finale"):
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                if b.get("role") in ("intro","scene","finale"):
                    p.paragraph_format.line_spacing = Pt(18)
                    if b["role"] == "scene" and len(plain(b)) <= 72:
                        # Keep the story column and illustration edges on a common grid.
                        extra = (sec.page_width - sec.left_margin - sec.right_margin - Inches(art_width)) // 2
                        p.paragraph_format.left_indent = p.paragraph_format.right_indent = max(0, extra)
                if b.get("role") == "finale" and index:
                    doc.paragraphs[-2].paragraph_format.keep_with_next = True
                p.paragraph_format.keep_together = True
                p.paragraph_format.space_after = Pt(7)
            elif t == "paragraph" and (
                (decorated and before_section and (len(plain(b)) <= 28 or b.get("role") == "balanced")) or
                (not decorated and journal and index <= 3 and len(plain(b)) <= 70)
            ):
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            if t == "bullet":
                p.add_run("•　")
            content_runs = phone_runs(b) if "reader" in plan else b["runs"]
            for r in content_runs:
                content = r["text"]
                if "reader" not in plan and (story or b.get("role") == "balanced"):
                    content = reading_lines(b, content)
                style_run(
                    p.add_run(content), ink if r["bold"] or t == "quote" else text, r["bold"]
                )
        if "reader" in plan:
            apply_format(plan, index, p, light)
    doc.save(dest)


def phone_runs(row):
    """Add only soft breaks to the displayed runs. Keep literal text and bold ranges intact."""
    text = plain(row)
    target = text
    if row["type"] == "fact" and row["label"] == "时间":
        target = reading_lines(row, text)
    elif row["type"] == "fact" and row.get("label") == "地点" and len(text)>=13:
        address = room_parts(text)
        # The fact label and its ideographic space take up three places.
        if address and len(address[0])<=12:
            target = "\n".join(address)
    elif row["type"]=="fact" and row.get("label")=="对象":
        named=re.fullmatch(r"([\u4e00-\u9fff]{2,8}大学)([\u4e00-\u9fff]{1,8}学院(?:全体)?(?:学生|师生|同学|本科生|研究生))",text)
        if named and len(text)>=13 and len(named[2])<=15:
            target="\n".join(named.groups())
    elif row["type"] == "fact" and row.get("label") == "报名":
        # Keep the application and the admission condition on separate lines.
        # Do not cut a URL, account name or the middle of a sentence.
        pair = re.fullmatch(r"([^。！？\n]{19,23}。)((?:收到|确认|入选|请凭|凭|报名成功|结果)[^。！？\n]{4,11}。)", text)
        if pair and re.fullmatch(r"[\u4e00-\u9fff，。；、]+", text):
            target = "\n".join(pair.groups())
        elif len(text)<36:
            target=join_steps(text)
        elif (36<=len(text)<=160 and not re.search(r"[\n<>@/]|https?:|www\.",text,re.I)):
            # Reuse the original long-registration layout only if it gives
            # short, whole clauses. A semicolon inside a quotation is data.
            candidate=reading_lines(row,text)
            rows=candidate.split("\n")
            if (2<=len(rows)<=6 and all(5<=len(part)<=28 for part in rows)
                    and not any(mark in candidate and (candidate.count(mark)!=candidate.count(end)
                                   or any(mark in part and part.count(mark)!=part.count(end) for part in rows))
                                for mark,end in (("“","”"),("（","）"),("《","》"),("「","」")))
                    and all(part.endswith(("。","！","？","，","；","公众号","发布的")) for part in rows[:-1])):
                target=candidate
    elif row.get("reading") == "subject" and "——" in text:
        target = balance_short(text)
    elif row.get("reading")=="subject" and len(text)>=15:
        from .layout import title_lines
        target = title_lines(text)
    elif row["type"] in ("paragraph","quote") and row.get("reading") != "notice":
        # A long opening clause may leave its last character by itself at
        # 320 px. Split only at an explicit subject and punctuation boundary.
        turn = re.fullmatch(
            r"([\u4e00-\u9fff]{3,9}(?:老师|学长|同学|社员|学姐|志愿者|指导员))"
            r"((?:会|将|可以|要|负责)[\u4e00-\u9fff]{5,12}，)([\u4e00-\u9fff]{7,13}。)", text)
        options = re.fullmatch(r"([^“”\n]{2,8}“[^“”\n]{2,9}”)((?:或|或者)“[^“”\n]{3,10}”[。！？])", text)
        if options and len(text) >= 20 and max(map(len,options.groups()))<=15:
            target = "\n".join(options.groups())
        elif 29 <= len(text) <= 33 and turn:
            target = "\n".join(turn.groups())
        elif 16 <= len(text) <= 26 or 32 <= len(text) <= 46:
            candidate = scene_lines(text)
            if candidate.count("\n") in (1,2):
                target = candidate
            elif candidate.count("\n") >= 3 and row["type"] == "paragraph":
                # Don't turn prose into a stack of short one-liners. Isolate only
                # a final clause when the previous clauses can form a full pair.
                head, _, tail = candidate.rpartition("\n")
                head = head.replace("\n","")
                if 32 <= len(head) <= 36 and 8 <= len(tail) <= 15:
                    target = head+"\n"+tail
        if target == text and row.get("reading") not in ("subject","notice","metadata"):
            target=phrase_pause(text)
        if target == text and row["type"] == "paragraph":
            target = paragraph_pause(text)
        if target==text and row.get("reading") not in ("subject","notice","metadata"):
            target = narrow_lines(text)
    if target == text or target.replace("\n","") != text:
        return row["runs"]
    spans, pos, cuts = [], 0, set()
    for c in target:
        if c == "\n":
            cuts.add(pos)
        else:
            pos += 1
    pos = 0
    for run in row["runs"]:
        content = "".join(("\n" if pos+i in cuts else "")+c for i,c in enumerate(run["text"]))
        spans.append(dict(run,text=content))
        pos += len(run["text"])
    return spans


def apply_format(plan, index, p, light):
    """Express the design in native OOXML, independent of what a later importer retains."""
    profile = plan["reader"]
    rows = plan["blocks"]
    row = rows[index]
    kind = row["type"]
    pf = p.paragraph_format
    role = row.get("reading")
    after = rows[index+1]["type"] if index+1 < len(rows) else ""
    before = rows[index-1]["type"] if index else ""
    if kind == "rule":
        for border in p._p.xpath("./w:pPr/w:pBdr/w:bottom"):
            border.set(qn("w:color"), "CDD3DA")
            border.set(qn("w:sz"), "5")
        return
    line_h = profile["size"] * profile["leading"] * .75
    if kind == "image":
        if role == "brand":
            pf.space_before = Pt(12 if index else 0)
            pf.space_after = Pt(0 if index else 7.5)
            pf.keep_with_next = index == 0
            return
        pf.space_before = Pt(line_h * profile["before"] if index and before != "image" else 0)
        pf.space_after = Pt(3 if after == "caption" else line_h * profile["after"] if after else 0)
        return
    if row.get("band") and not light:
        pf.space_before, pf.space_after = Pt(12), Pt(7)
        return
    size, tracking = profile["size"], profile["tracking"]
    align = profile["alignment"] if kind == "paragraph" else "left"
    leading = profile["leading"]
    color = profile["color"]
    inset = profile["inset"]
    space = profile["gap"] * .75 if after != "image" else 0
    pf.space_before = Pt(0)
    if kind == "credit":
        color = profile["creditColor"]
        align, leading = profile["creditAlign"], profile["creditLeading"]
        size, tracking = profile["creditSize"], profile["creditTracking"]
        inset = profile["creditInset"]
        space = 0
    elif kind in ("section", "subheading"):
        size = profile["heading"] if kind == "section" else max(profile["heading"]-2, profile["size"])
        color, leading = plan["palette"]["ink"], 1.3
        pf.space_before = Pt(9)
        space = 5
        pf.keep_with_next = True
    elif kind == "caption":
        size, align, color = profile["caption"], "center", "#737780"
        space = line_h * profile["after"]
        leading = 1.5
    elif role == "notice":
        size, color, leading = profile["caption"], "#786248", 1.5
        space = 5 if after != "image" else 0
    elif role == "subject":
        color = plan["palette"]["ink"]
        align = "left"
        pf.keep_with_next = True
        for run in p.runs:
            run.bold = True
    elif role == "lead":
        color = plan["palette"]["ink"]
        align = "center" if plan["edition"] == "letter" else "left"
        space = 3 if after != "image" else 0
    elif kind == "fact":
        space = 3 if after == "fact" else space
        if len(plain(row)) <= 120:
            pf.keep_together = True
    elif kind == "quote":
        color = plan["palette"]["ink"]
        inset += 9
    elif kind == "paragraph" and not role:
        pf.first_line_indent = Pt(profile["indent"] * profile["size"] * .75)
    # Readers that ignore the compat flag may stretch ten characters across
    # the whole column. Left-align only the short lines we explicitly broke.
    if align == "justify" and "\n" in p.text:
        align = "left"
    pf.space_after = Pt(space)
    pf.left_indent = pf.right_indent = Pt(inset * .75)
    pf.line_spacing = float(leading)
    # CJK document grids can round every extra line up to another full row.
    snap = OxmlElement("w:snapToGrid")
    snap.set(qn("w:val"), "0")
    p._p.get_or_add_pPr().append(snap)
    pf.widow_control = True
    p.alignment = {"center": WD_ALIGN_PARAGRAPH.CENTER, "right": WD_ALIGN_PARAGRAPH.RIGHT,
                   "justify": WD_ALIGN_PARAGRAPH.JUSTIFY, "left": WD_ALIGN_PARAGRAPH.LEFT}[align]
    for i,run in enumerate(p.runs):
        # Word uses half-points. Store the nearest one and keep exact px in the profile.
        run.font.size = Pt(int(size * 1.5 + .5) / 2)
        ink = plan["palette"]["ink"]
        if kind == "fact" and i == 0:
            ink = plan["palette"]["accent"]
        run.font.color.rgb = RGBColor.from_string((ink if run.bold and not role else color)[1:])
        prop = run._r.get_or_add_rPr()
        node = OxmlElement("w:spacing")
        node.set(qn("w:val"), str(int(tracking * 15 + .5)))
        prop.append(node)
        if profile["font"] != "default":
            prop.get_or_add_rFonts().set(qn("w:eastAsia"),
                                         "Songti SC" if profile["font"] == "serif" else "PingFang SC")
