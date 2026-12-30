"""Bundle a real DOCX and the offline reader as one shareable HTML file."""

from argparse import ArgumentParser
from base64 import b64encode
from io import BytesIO
import json
from pathlib import Path
from struct import unpack, unpack_from
from zipfile import BadZipFile, ZipFile

TEMPLATE = Path(__file__).with_suffix(".html")
OTHER_WORD = "秀米分节对照稿.docx"
LIGHT_WORD = "秀米轻量稿.docx"
MAX_BYTES = 50 * 1024 * 1024
MAX_COMPANION_BYTES = 8 * 1024 * 1024
SLOTS = ("{{DOCX_NAME}}", "{{DOCX_DATA}}", "{{LIGHT_NAME}}", "{{LIGHT_DATA}}",
         "{{OTHER_STYLE}}", "{{OTHER_DATA}}", "{{COVER_DATA}}", "{{DESIGN_BODY}}", "{{STYLES}}")


def template():
    css = TEMPLATE.with_name("reader_styles.css").read_text(encoding="utf-8")
    css += "\n" + TEMPLATE.with_name("mobile.css").read_text(encoding="utf-8")
    page = TEMPLATE.read_text(encoding="utf-8").replace('@import url("reader_styles.css");', css)
    page = page.replace("style-src 'unsafe-inline' 'self'", "style-src 'unsafe-inline'")
    if any(page.count(tag) != 1 for tag in SLOTS):
        raise ValueError("预览模板缺少文件位置")
    return page


def blank_page():
    page = template()
    for tag in SLOTS:
        page = page.replace(tag, "")
    return page


def _read_word(word, limit):
    if word is None:
        return "", b""
    word = Path(word)
    if word.suffix.lower() != ".docx":
        raise ValueError("输入文件应为 .docx")
    if word.stat().st_size > limit:
        raise ValueError(f"Word 文件超过 {limit // 1024 // 1024} MB，请先压缩配图")
    try:
        with ZipFile(word) as package:
            if "word/document.xml" not in package.namelist():
                raise ValueError("找不到 Word 正文")
    except BadZipFile as exc:
        raise ValueError("请使用未加密的 .docx 文件") from exc
    # Neither a filename nor any user-controlled document bytes become markup.
    return b64encode(word.name.encode()).decode("ascii"), word.read_bytes()


def _other_payload(primary, alternate):
    """Embed only changed bytes. Large identical compressed pictures reference the first File.

    ZIP headers, offsets, metadata and the central directory stay verbatim. No
    extraction or recompression is needed to download either original DOCX.
    """
    if not alternate:
        return ""

    def spans(data):
        with ZipFile(BytesIO(data)) as archive:
            for item in sorted(archive.infolist(), key=lambda i: i.header_offset):
                offset = item.header_offset
                if not item.filename.startswith("word/media/") or item.compress_size < 65536:
                    continue
                if offset < 0 or offset + 30 > len(data) or data[offset:offset+4] != b"PK\x03\x04":
                    continue
                # Local filename and extra fields follow the 30-byte ZIP local header.
                name, extra = unpack_from("<HH", data, offset + 26)
                start = offset + 30 + name + extra
                end = start + item.compress_size
                if end <= len(data):
                    yield item.filename, (start, end)

    saved = dict(spans(primary))
    chunks, cursor = [], 0
    for name, (start, end) in spans(alternate):
        if start < cursor or name not in saved:
            continue
        left, right = saved[name]
        if right - left == end - start and primary[left:right] == alternate[start:end]:
            chunks.extend([b64encode(alternate[cursor:start]).decode("ascii"), [left, right]])
            cursor = end
    chunks.append(b64encode(alternate[cursor:]).decode("ascii"))
    # Only base64 and integer pairs are emitted into the data script.
    return json.dumps(chunks, separators=(",", ":"))


def _style_payload(light_data, styles):
    """Each file reuses the same compact photographs. No arbitrary markup."""
    if not styles or not light_data:
        return ""
    packed = []
    for style in styles:
        item = {k: style[k] for k in ("key", "name", "desc", "ink", "accent", "paper", "reason", "marks")}
        item["continuation"] = style.get("continuation", [])
        item["parts"] = json.loads(_other_payload(light_data, style["data"]))
        packed.append(item)
    return json.dumps(packed, separators=(",", ":")).replace("<", "\\u003c")


def write_preview(word, dest, *, cover=None, plan=None, light=None, other=None, styles=None):
    word, dest = Path(word), Path(dest)
    if dest.suffix.lower() != ".html":
        raise ValueError("输出文件应为 .html")
    if any(src and dest.resolve() == Path(src).resolve() for src in (word, light, other, cover, TEMPLATE)):
        raise ValueError("输出路径不能覆盖原稿或预览模板")
    name, data = _read_word(word, MAX_BYTES)
    light_name, light_data = _read_word(light, MAX_COMPANION_BYTES)
    _, other_data = _read_word(other, MAX_COMPANION_BYTES)
    style = (plan or {}).get("decoration", {}).get("style", "")
    if other and style not in ("scene", "slim"):
        raise ValueError("分节对照需要配套的版式")
    page = template().replace("{{OTHER_STYLE}}", style if style in ("scene", "slim") else "")
    page = page.replace("{{OTHER_DATA}}", _other_payload(data, other_data))
    page = page.replace("{{STYLES}}", _style_payload(light_data, styles))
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
    page = page.replace("{{DOCX_NAME}}", name).replace("{{DOCX_DATA}}", b64encode(data).decode("ascii"))
    page = page.replace("{{LIGHT_NAME}}", light_name).replace("{{LIGHT_DATA}}", b64encode(light_data).decode("ascii"))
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
    parser.add_argument("--light", type=Path, help="配对的轻量 Word，可在离线页内切换（最多 8 MB）")
    args = parser.parse_args()
    try:
        if args.blank:
            if (args.word or args.dest or args.cover or args.light or args.blank.suffix.lower() != ".html"
                    or args.blank.resolve() == TEMPLATE.resolve()):
                parser.error("请单独提供 --blank 新文件名.html")
            args.blank.parent.mkdir(parents=True, exist_ok=True)
            args.blank.write_text(blank_page(), encoding="utf-8")
            print(args.blank)
            return
        if not args.word:
            parser.error("请提供 .docx 文件或 --blank 输出文件名.html")
        print(write_preview(args.word, args.dest or args.word.with_suffix(".预览.html"),
                            cover=args.cover, light=args.light))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
