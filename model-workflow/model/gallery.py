"""Choose an existing paragraph for a local photo group, preserving the original draft."""
import base64
import hashlib
import io
import re
from collections import Counter
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from .layout import plain


def places(plan):
    """The UI receives an opaque block id plus a short label, never a file path."""
    rows = [(row["id"], plain(row).strip()) for row in plan["blocks"]
            if row["type"] in ("section", "subheading", "paragraph", "quote", "fact", "bullet")]
    counts = Counter(t for _, t in rows)
    return {key: text for key, text in rows if text and counts[text] == 1}


def outgoing(plan):
    return [{"id": key, "label": text[:40] + ("…" if len(text) > 40 else "")}
            for key, text in places(plan).items()]


def entries(plan):
    """Pair each picture with the nearest preceding text block, excluding its own caption."""
    rows, anchor = plan["blocks"], None
    for i, row in enumerate(rows):
        if row["type"] in ("section", "subheading", "paragraph", "quote", "fact", "bullet"):
            anchor = row
        name = row.get("asset", "")
        if row["type"] != "image" or not name.startswith("inline"):
            continue
        if not re.fullmatch(r"inline[0-9]{2,4}", name) or anchor is None:
            raise ValueError("正文配图缺少可复用的位置")
        caption = plain(rows[i+1]) if i+1 < len(rows) and rows[i+1]["type"] == "caption" else ""
        yield row, anchor, caption


def existing(plan):
    return [dict(asset=row["asset"],after=anchor["id"],caption=caption)
            for row,anchor,caption in entries(plan)]


def caption_text(caption):
    if not isinstance(caption, str) or len(caption) > 120 or re.search(r"[\r\n<>]|\*\*|\]\(", caption):
        raise ValueError("图注请用不超过 120 字的单行纯文本")
    return caption.strip()


def restore(root, plan, edits=None):
    """Recover verified image bytes and exact paragraph anchors from a previous export."""
    rows, saved = list(entries(plan)), []
    if edits is not None and (not isinstance(edits,list) or len(edits)!=len(rows)):
        raise ValueError("请重新选择原有配图，数量与原稿不符")
    choices = places(plan)
    for i, (row,anchor,caption) in enumerate(rows):
        name = row["asset"]
        last = plain(anchor)
        if edits is not None:
            edit = edits[i]
            if not isinstance(edit,dict) or edit.get("asset") != name:
                raise ValueError("原有配图与所选稿件不匹配")
            if edit.get("remove") is True:
                continue
            key = edit.get("after")
            if not isinstance(key,str) or key not in choices:
                raise ValueError("请选择有效的配图位置")
            last, caption = choices[key], caption_text(edit.get("caption",""))
        asset = plan["assets"][name]
        ext = "png" if asset["mime"] == "image/png" else "jpg"
        path = root / "素材" / f"正文图-{name[6:]}.{ext}"
        if (not path.is_file() or not path.resolve().is_relative_to(root.resolve())
                or hashlib.sha256(path.read_bytes()).hexdigest() != asset["sha256"]):
            raise ValueError("正文配图缺失或已改动，请切换到完好的版本")
        saved.append(dict(path=path, alt=row["alt"], after=last, caption=caption))
    return saved


def open_photo(encoded):
    if not isinstance(encoded, str) or len(encoded) > 14_000_000:
        raise ValueError("请选择单张 10 MB 以内的照片")
    try:
        raw = base64.b64decode(encoded, validate=True)
        with Image.open(io.BytesIO(raw), formats=["PNG", "JPEG"]) as src:
            if src.width * src.height > 32_000_000:
                raise ValueError("请先缩小超过 3200 万像素的照片")
            # Keep the whole picture, normalize orientation and strip private metadata.
            src.thumbnail((1800, 1800), Image.Resampling.LANCZOS)
            photo = ImageOps.exif_transpose(src).convert("RGBA")
            bg = Image.new("RGB", photo.size, "white")
            bg.paste(photo, mask=photo.getchannel("A"))
            return bg
    except (Image.DecompressionBombError, OSError, UnidentifiedImageError, TypeError) as exc:
        raise ValueError("无法读取照片，请用完整的 PNG 或 JPEG 文件") from exc


def spread(photos):
    """Make two-up rows at a common height, with the same aspect ratio as each source."""
    rows = []
    for i in range(0, len(photos), 2):
        pair = photos[i:i+2]
        if len(pair) < 2:
            rows.append(pair[0])
            continue
        left, right = pair
        ratio = left.width / left.height + right.width / right.height
        height = min(1080, max(1, round(1584 / ratio)))
        widths = [max(1, round(height * pic.width / pic.height)) for pic in pair]
        row = Image.new("RGB", (sum(widths) + 16, height), "white")
        for pic, w, x in zip(pair, widths, [0, widths[0]+16]):
            row.paste(pic.resize((w, height), Image.Resampling.LANCZOS), (x, 0))
        rows.append(row)
    return rows


def additions(data, plan, work):
    if not data:
        return []
    if not isinstance(data, dict):
        raise ValueError("请选择配图和插入位置")
    anchor = data.get("after")
    if not isinstance(anchor, str) or anchor not in places(plan):
        raise ValueError("请在当前稿件中选择一个不重复的段落")
    sources = data.get("photos")
    if not isinstance(sources, list) or not 1 <= len(sources) <= 6:
        raise ValueError("一次可插入 1 到 6 张照片")
    caption = caption_text(data.get("caption", ""))
    photos = [open_photo(s) for s in sources]
    if data.get("pair") is True:
        photos = spread(photos)
    result = []
    for i, photo in enumerate(photos):
        path = Path(work) / f"gallery-{i}.jpg"
        photo.save(path, "JPEG", quality=92, optimize=True)
        result.append(dict(path=path, after=places(plan)[anchor], alt=f"活动配图 {i+1}",
                           caption=caption.strip() if i == len(photos)-1 else ""))
    return result
