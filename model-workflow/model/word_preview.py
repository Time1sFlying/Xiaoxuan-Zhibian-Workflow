"""Bundle a real DOCX and the offline reader as one shareable HTML file."""

from argparse import ArgumentParser
from base64 import b64encode
from pathlib import Path
from struct import unpack
from zipfile import BadZipFile, ZipFile

TEMPLATE = Path(__file__).with_suffix(".html")
MAX_BYTES = 50 * 1024 * 1024


def template():
    css = TEMPLATE.with_name("reader_styles.css").read_text(encoding="utf-8")
    page = TEMPLATE.read_text(encoding="utf-8").replace('@import url("reader_styles.css");', css)
    page = page.replace("style-src 'unsafe-inline' 'self'", "style-src 'unsafe-inline'")
    slots = ("{{DOCX_NAME}}", "{{DOCX_DATA}}", "{{COVER_DATA}}", "{{DESIGN_BODY}}")
    if any(page.count(tag) != 1 for tag in slots):
        raise ValueError("预览模板缺少文件位置")
    return page


def blank_page():
    page = template()
    for tag in ("{{DOCX_NAME}}", "{{DOCX_DATA}}", "{{COVER_DATA}}", "{{DESIGN_BODY}}"):
        page = page.replace(tag, "")
    return page


def write_preview(word, dest, *, cover=None, plan=None):
    word, dest = Path(word), Path(dest)
    if word.suffix.lower() != ".docx" or dest.suffix.lower() != ".html":
        raise ValueError("输入文件应为 .docx，输出文件应为 .html")
    if dest.resolve() in (word.resolve(), TEMPLATE.resolve()) or (
        cover and dest.resolve() == Path(cover).resolve()
    ):
        raise ValueError("输出路径不能覆盖原稿或预览模板")
    if word.stat().st_size > MAX_BYTES:
        raise ValueError("Word 文件超过 50 MB，请先压缩配图")
    try:
        with ZipFile(word) as package:
            if "word/document.xml" not in package.namelist():
                raise ValueError("找不到 Word 正文")
    except BadZipFile as exc:
        raise ValueError("请使用未加密的 .docx 文件") from exc
    # Base64-encode both fields so no part of an untrusted name becomes HTML.
    page = template()
    cover_data = ""
    if cover:
        cover = Path(cover)
        if cover.stat().st_size > 16 * 1024 * 1024:
            raise ValueError("拼接封面超过 16 MB，请先压缩")
        raw = cover.read_bytes()
        if len(raw) < 24 or not raw.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("拼接封面应为 PNG")
        w, h = unpack(">II", raw[16:24])
        if not h or abs(w / h - 3.35) > 0.005 or w * h > 48000000:
            raise ValueError("请使用左横右方的 3.35 比 1 拼接封面")
        cover_data = b64encode(raw).decode("ascii")
    page = page.replace("{{COVER_DATA}}", cover_data)
    page = page.replace("{{DOCX_NAME}}", b64encode(word.name.encode()).decode("ascii"))
    page = page.replace("{{DOCX_DATA}}", b64encode(word.read_bytes()).decode("ascii"))
    design = ""
    if plan is not None:
        from .layout import html_page
        design = html_page(plan, None, "divider" in plan["assets"], skeleton=True)
    page = page.replace("{{DESIGN_BODY}}", design)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(page, encoding="utf-8")
    return dest


def main():
    parser = ArgumentParser(description="生成含原稿的离线图文预览页")
    parser.add_argument("word", type=Path, nargs="?")
    parser.add_argument("--blank", type=Path, metavar="HTML", help="导出不含任何稿件的离线工具")
    parser.add_argument("dest", type=Path, nargs="?")
    parser.add_argument("--cover", type=Path, help="左横右方的拼接封面 PNG")
    args = parser.parse_args()
    try:
        if args.blank:
            if (args.word or args.dest or args.cover or args.blank.suffix.lower() != ".html"
                    or args.blank.resolve() == TEMPLATE.resolve()):
                parser.error("请单独提供 --blank 新文件名.html")
            args.blank.parent.mkdir(parents=True, exist_ok=True)
            args.blank.write_text(blank_page(), encoding="utf-8")
            print(args.blank)
            return
        if not args.word:
            parser.error("请提供 .docx 文件或 --blank 输出文件名.html")
        print(write_preview(args.word, args.dest or args.word.with_suffix(".预览.html"), cover=args.cover))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
