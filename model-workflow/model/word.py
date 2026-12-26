"""Generate an ordinary, self-contained Word file for the native document importer."""

import base64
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

from .layout import plain
from . import decoration, word_preview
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
    if not has_marks and not any(a["bytes"] >= COMPACT_FROM for a in plan["assets"].values()):
        return
    stream = BytesIO()
    document(plan, images, stream, light=True)
    if not has_marks and stream.tell() >= (folder / "秀米带图稿.docx").stat().st_size:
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


def document(plan, art, dest, divider_image=None, *, light=False):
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
    journal = plan.get("layout") in ("journal", "club", "invite")
    before_section = True
    ty = plan["typography"]
    # Preserve a complete credit block when a short article has many small paragraphs.
    compact = len(plan["blocks"]) > 20
    art_width = 3.35 if compact else 4.05
    if compact:
        sec.top_margin = sec.bottom_margin = Inches(0.5)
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
        fonts.set(qn("w:eastAsia"), "PingFang SC")
        for n in s.element.xpath("./w:pPr/w:pBdr/w:bottom"):
            n.set(qn("w:val"), "nil")
    # Keep a compact event-information section together without forcing page breaks.
    blocks = plan["blocks"]
    keep = set()
    for start, block in enumerate(blocks):
        if block["type"] != "section":
            continue
        stop = start + 1
        while stop < len(blocks) and blocks[stop]["type"] in ("fact", "paragraph", "bullet"):
            stop += 1
        group = blocks[start + 1:stop]
        length = sum(len(plain(row)) for row in group)
        if ((len(group) <= 6 and length <= 320 and sum(row["type"] == "fact" for row in group) >= 2)
                or (decorated and len(group) <= 4 and length <= 125)):
            keep.update(range(start + 1, stop - 1))
    # Bind a short lead-in to its illustration and editable caption on the printed page.
    for i, block in enumerate(blocks[:-1]):
        if (block["type"] in ("paragraph", "quote") and len(plain(block)) <= 28
                and blocks[i+1]["type"] == "image" and blocks[i+1].get("asset") != "hero"):
            keep.add(i)
        if (decorated and block["type"] == "paragraph" and len(plain(block)) <= 85
                and blocks[i+1]["type"] == "rule" and i+2 < len(blocks)
                and blocks[i+2]["type"] == "credit"):
            keep.add(i)
    for index, b in enumerate(blocks):
        t = b["type"]
        if t == "title":
            p = doc.add_heading(plain(b), level=0)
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
            prefix = f"{b['section']:02}　" if t == "section" and not decorated else ""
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
            style_run(p.add_run(plain(b)), ty["footer"]["color"], size=ty["footer"]["size"] * 0.75)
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
            if t == "quote":
                p.paragraph_format.left_indent = Pt(10)
                line(p, rust, "left")
            if t in ("fact", "quote") and plan.get("layout") in ("journal", "brief"):
                shade = OxmlElement("w:shd")
                shade.set(qn("w:fill"), palette["paper"][1:])
                p._p.get_or_add_pPr().append(shade)
            if t == "paragraph" and (
                (decorated and before_section and len(plain(b)) <= 28) or
                (not decorated and journal and index <= 3 and len(plain(b)) <= 70)
            ):
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            if t == "bullet":
                p.add_run("•　")
            for r in b["runs"]:
                style_run(
                    p.add_run(r["text"]), ink if r["bold"] or t == "quote" else text, r["bold"]
                )
    doc.save(dest)
