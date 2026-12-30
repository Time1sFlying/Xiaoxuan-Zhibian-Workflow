"""Compose editable typography over an original, unmodified illustration."""

import argparse
import base64
import re
import subprocess
import unicodedata
from html import escape
from pathlib import Path

from .corpus import read
from .review import check


FIELDS = {
    "event": "活动名称", "tagline": "海报短句", "access": "报名方式或参与说明",
    "organization": "主办单位", "series": "系列名", "edition": "期号",
    "date": "活动时间", "location": "地点",
}


class LayoutError(ValueError):
    def __init__(self, name):
        self.field = name
        super().__init__(f"{FIELDS.get(name, name)}超出版面，请精简该项或选择仅导出推文")


def width(text):
    # Conservative em estimates, including full-width punctuation and wide Latin glyphs.
    return sum(0.8 if c.isascii() and c not in "WMwm@" else 1 for c in text)


def wrap(text, size, maxw, tracking=0):
    """Split only at render time. Keep punctuation, numbers and Latin words together."""
    lines = []
    start = 0
    while start < len(text):
        end = start
        used = 0
        while end < len(text):
            advance = size * width(text[end]) + (tracking if end > start else 0)
            if used + advance > maxw:
                break
            used += advance
            end += 1
        if end == start:
            raise ValueError("排版区域小于单字宽度")
        if end < len(text):
            # Prefer a nearby clause boundary. Avoid a dangling closing mark or a split 30 人.
            best = None
            for i in range(end, start, -1):
                a, b = text[i - 1], text[i]
                if (
                    a in "（【《“‘" or b in "，。！？、：；”’）》】％… "
                    or a == b == "—" or unicodedata.combining(b)
                ):
                    continue
                if a.isascii() and a.isalnum() and b.isascii() and b.isalnum():
                    continue
                if a.isdigit() and b in "名人号月日时分点室:：%":
                    continue
                if a == " " and b in "名人室" and i > 1 and text[i - 2].isdigit():
                    continue
                if best is None:
                    best = i
                if i - start < (end - start) * 0.70:
                    break
                if a in "，。！？、；”" or text[i - 2:i] == "——":
                    best = i
                    break
            end = best or end
        lines.append(text[start:end])
        start = end
    return lines


def label(name, x, y, text, size, color, maxw, weight=500, tracking=0, align="start", minimum=18,
          *, box=None):
    """Keep the original baseline for one line, otherwise fit within explicit vertical bounds."""
    if not isinstance(text, str) or not text:
        raise ValueError("海报字段需要非空文本")
    units = width(text)
    single = min(size, int((maxw - tracking * (len(text) - 1)) / units))
    if single >= minimum:
        size, lines = single, [text]
    else:
        if not box or units * minimum > maxw * ((box[1] - box[0]) // minimum):
            raise LayoutError(name)
        top, bottom = box
        for candidate in range(min(size, (bottom - top) // 2), minimum - 1, -1):
            lines = wrap(text, candidate, maxw, tracking)
            step = round(candidate * 1.24)
            height = step * len(lines)
            if height <= bottom - top:
                size = candidate
                y = top + (bottom - top - height) // 2 + size
                break
        else:
            raise LayoutError(name)
    return "".join(
        f'<text id="{name if i == 0 else f"{name}-{i+1}"}" x="{x}" '
        f'y="{y + i * round(size * 1.24)}" text-anchor="{align}" font-size="{size}" '
        f'font-weight="{weight}" letter-spacing="{tracking}" xml:space="preserve" '
        f'fill="{color}">{escape(line)}</text>'
        for i, line in enumerate(lines)
    )


def details(facts, action, ink):
    """Reserve space for every line before sizing the artwork. Never truncate facts."""
    fields = [
        ("date", "时间", facts["date"]),
        ("location", "地点", facts["place"]),
        ("access", "参与" if facts["mode"] == "预告" else "说明", action),
    ]
    widest = max(fields, key=lambda row: width(row[2]))
    if width(widest[2]) > 450:
        raise LayoutError(widest[0])
    # Prefer a generous illustration. Give dense plans more space down to a 480px hero.
    best = None
    for size in range(46, 28, -1):
        rows = [wrap(value, size, 870) for _, _, value in fields]
        step = round(size * 1.36)
        total = sum(map(len, rows)) * step + 44
        budget = next((h for h in (306, 420, 626) if total <= h), None)
        if budget and (best is None or budget < best[0]):
            best = budget, size, rows, step, total
        if budget == 306:
            break
    if best is None:
        raise LayoutError(widest[0])
    _, size, rows, step, total = best
    shift = max(0, total - 306)
    gap = (306 + shift - total) // 4
    y = 1414 - shift + gap + size
    items = []
    for (key, title, _), lines in zip(fields, rows):
        items.append(label("key-" + key, 65, y, title, 30, ink, 148, 500, 8))
        for i, line in enumerate(lines):
            items.append(label(key if not i else f"{key}-{i+1}", 265, y, line, size, ink, 870, 700))
            y += step
        y += 22 + gap
    return shift, items


def rect(x, y, w, h, fill):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}"/>'


def svg(w, h, items):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        'font-family="Hiragino Sans GB, PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif">\n'
        + "\n".join(items)
        + "\n</svg>\n"
    )


def load_art(path):
    data = Path(path).read_bytes()
    if len(data) > 15_000_000:
        raise ValueError("请提供 15 MB 以内的主视觉")
    fmt = (
        "png"
        if data.startswith(b"\x89PNG\r\n\x1a\n")
        else "jpeg"
        if data.startswith(b"\xff\xd8\xff")
        else ""
    )
    if not fmt:
        raise ValueError("主视觉须为 PNG 或 JPG")
    return f"data:image/{fmt};base64," + base64.b64encode(data).decode("ascii")


def image(art, x, y, w, h):
    return (
        f'<svg x="{x}" y="{y}" width="{w}" height="{h}" overflow="hidden">'
        f'<image id="artwork" width="{w}" height="{h}" preserveAspectRatio="xMidYMid slice" xlink:href="{art}"/></svg>'
    )


def info_lines(key, title, baseline, text, color, warnings):
    # Three baselines fit within each 92px information row.
    if len(text) > 105:
        if warnings is not None:
            warnings.append(f"海报的{title}信息过长，已改为引导阅读推文，完整内容见海报文案。")
        text = "详见活动推文" if key != "access" else "参与详情请见活动推文"
    rows = 1 if len(text) <= 26 else 2 if len(text) <= 56 else 3
    length = (len(text) + rows - 1) // rows
    size = min((46, 32, 23)[rows-1], int(820 / length))
    result = []
    for i in range(rows):
        line = text[i*length:(i+1)*length]
        y = round(baseline - 15 + size * .35 + (i-(rows-1)/2)*size*1.23)
        result.append(label(key if not i else f"{key}-{i+1}", 265, y, line, size, color, 870, 700))
    return "".join(result)


def design(facts, copy, art, theme, warnings=None):
    def fit(key, x, y, value, size, color, maxw, weight=500, tracking=0,
            align="start", minimum=18, *, box=None):
        try:
            return label(key,x,y,value,size,color,maxw,weight,tracking,align,minimum,box=box)
        except LayoutError:
            # Tighten tracking before considering an abbreviated visual label.
            limit = 180 if key=="event" else len(value)
            shortened = value[:limit]
            while shortened:
                shown = shortened if shortened==value else shortened[:-1]+"…"
                try:
                    result=label(key,x,y,shown,size,color,maxw,weight,0,align,18,box=box)
                    if shown!=value and warnings is not None:
                        note=FIELDS.get(key,key)+"在图片中已缩写，请核对完整文案。"
                        if note not in warnings:
                            warnings.append(note)
                    return result
                except LayoutError:
                    shortened=shortened[:int(len(shortened)*.9)]
            raise

    checkup = check(facts, copy)
    if checkup["errors"]:
        raise ValueError("；".join(checkup["errors"]))
    palette = [
        theme.get(k, c)
        for k, c in zip(("paper", "ink", "accent"), ("#FFF1D0", "#004457", "#C33918"))
    ]
    if not all(re.fullmatch("#[a-fA-F0-9]{6}", c) for c in palette):
        raise ValueError("颜色应为 #RRGGBB")
    paper, ink, rust = palette
    org = facts["account"]
    mode = {"预告": "活动预告", "回顾": "活动回顾", "通知": "通知公告"}[facts["mode"]]
    tag = "测试稿  /  请勿发布" if facts.get("demo") else "待审核"
    name = facts["name"]
    lines = copy["poster"].splitlines()
    if len(lines) != 5 or lines[0] != name or lines[2:4] != [facts["date"], facts["place"]]:
        raise ValueError("海报需要五行，依次为活动名、短句、日期、地点、参与方式或说明")
    deck = lines[1]
    action = lines[4]
    if not deck or not action:
        raise ValueError("需提供活动短句和参与说明")
    en = theme.get("series", "CAMPUS  /  STUDIO")
    edition = theme.get("edition", "")

    def mast(w):
        return [
            rect(64, 52, 22, 22, rust),
            fit("organization", 102, 76, org, 31, ink, 410, 700, 3, box=(12, 102)),
            fit("series", w - 64, 75, en, 24, ink, w - 560, 700, 2, "end"),
            rect(64, 108, w - 128, 3, ink),
        ]

    # Live text remains separate from the art. All event details come from confirmed facts.
    try:
        shift, info = details(facts, action, ink)
    except LayoutError:
        if facts.get("review_mode") != "draft":
            raise
        shift, info = 0, []
        for i, (key, caption, value) in enumerate([
            ("date", "时间", facts["date"]), ("location", "地点", facts["place"]),
            ("access", "参与" if facts["mode"]=="预告" else "说明", action)
        ]):
            y = 1492 + i * 92
            info.append(label("key-"+key,65,y,caption,30,ink,148,500,8))
            info.append(info_lines(key,caption,y,value,ink,warnings))
    poster = [
        rect(0, 0, 1200, 1800, paper),
        *mast(1200),
        fit("event", 56, 319, name, 172, ink, 1088, 800, 2, minimum=48, box=(130, 357)),
        fit("tagline", 67, 423, deck, 47, rust, 1070, 700, 1, minimum=27, box=(369, 472)),
        image(art, 0, 487, 1200, 800 - shift),
        rect(0, 1287 - shift, 1200, 9, ink),
        fit("type", 63, 1380 - shift, mode, 31, rust, 252, 700, 5),
        fit("edition", 1136, 1380 - shift, edition, 24, rust, 735, 700, 3, "end") if edition else "",
        rect(64, 1411 - shift, 1072, 2, ink),
    ]
    # Preserve the adaptive information band and audit footer in every composition.
    composition = theme.get("composition")
    if composition == "lead":
        poster = [
            rect(0, 0, 1200, 1800, paper),
            image(art, 0, 0, 1200, 800 - shift),
            rect(0, 800 - shift, 1200, 14, rust),
            fit("organization", 64, 888-shift, org, 34, ink, 570, 700, 1),
            fit("series", 1136, 888-shift, en, 26, rust, 470, 700, 1, "end"),
            fit("event", 58, 1126-shift, name, 155, ink, 1084, 800, 1,
                minimum=43, box=(920-shift,1174-shift)),
            fit("tagline", 64, 1260-shift, deck, 48, rust, 1070, 700, 1,
                minimum=26, box=(1180-shift,1310-shift)),
            *poster[-3:],
        ]
    elif composition == "frame":
        poster = [
            rect(0, 0, 1200, 1800, paper), *mast(1200),
            fit("event", 600, 301, name, 134, ink, 1060, 800, 1, "middle",
                minimum=43, box=(133,345)),
            fit("tagline", 600, 416, deck, 43, rust, 1050, 600, 2, "middle",
                minimum=25, box=(355,465)),
            rect(64, 489, 1072, 812-shift, ink),
            image(art, 70, 495, 1060, 800-shift), *poster[-3:],
        ]
    elif composition == "split":
        poster = [
            rect(0, 0, 1200, 1800, paper), *mast(1200),
            rect(0, 145, 1200, 390, ink),
            fit("event", 60, 345, name, 148, paper, 1070, 800, 1,
                minimum=43, box=(160,396)),
            fit("tagline", 65, 483, deck, 43, paper, 1060, 700, 1,
                minimum=25, box=(400,530)),
            image(art, 0, 535, 1200, 758-shift), *poster[-3:],
        ]
    poster.extend(info)
    poster.extend(
        [
            rect(64, 1720, 1072, 3, ink),
            fit("mark", 65, 1772, tag, 23, ink, 680, 500, 2),
            rect(1030, 1752, 44, 18, rust),
            rect(1092, 1752, 44, 18, ink),
        ]
    )
    square = [
        rect(0, 0, 1200, 1200, paper),
        *mast(1200),
        fit("event", 55, 310, name, 172, ink, 1090, 800, 2, minimum=44, box=(128, 358)),
        image(art, 0, 372, 1200, 736),
        fit("tagline", 64, 1170, deck, 34, ink, 764, 700, 0, box=(1111, 1195)),
        fit("mark", 1136, 1170, tag, 21, rust, 307, 700, 1, "end"),
    ]
    wide = [
        rect(0, 0, 2350, 1000, paper),
        image(art, 1090, 0, 1260, 1000),
        rect(65, 82, 30, 30, rust),
        fit("organization", 123, 111, org, 40, ink, 850, 700, 4, box=(22, 150)),
        rect(65, 163, 950, 3, ink),
        fit("type", 65, 313, mode, 40, rust, 810, 700, 6),
        fit("event", 54, 558, name, 151, ink, 970, 800, 1, minimum=43, box=(345, 615)),
        fit("tagline", 67, 686, deck, 46, ink, 947, 500, 0, minimum=25, box=(630, 816)),
        rect(65, 845, 950, 3, ink),
        fit("mark", 65, 918, tag, 27, ink, 565, 500, 1),
        fit("edition", 1015, 918, edition, 24, rust, 410, 700, 1, "end") if edition else "",
    ]
    if composition == "frame":
        wide = [
            rect(0, 0, 2350, 1000, paper), image(art, 48, 48, 1120, 904),
            rect(1220, 64, 1065, 5, rust),
            fit("organization", 1220, 159, org, 45, ink, 1040, 700, 1),
            fit("type", 1220, 292, mode, 36, rust, 900, 700, 2),
            fit("event", 1220, 544, name, 141, ink, 1050, 800, 1, minimum=40, box=(311,615)),
            fit("tagline", 1220, 716, deck, 46, rust, 1050, 600, 1, box=(630,830)),
            fit("mark", 1220, 920, tag, 28, ink, 800, 500, 1),
        ]
    elif composition == "split":
        wide = [
            rect(0, 0, 2350, 1000, ink), image(art, 0, 0, 2350, 570),
            fit("event", 65, 849, name, 156, paper, 1420, 800, 1, minimum=40, box=(603,959)),
            fit("organization", 1550, 673, org, 38, paper, 740, 600, 1),
            fit("tagline", 1550, 810, deck, 44, paper, 740, 600, 1, box=(706,893)),
            fit("mark", 1550, 945, tag, 26, paper, 720, 500, 1),
        ]
    # Xiumi initially centres both crop boxes. Keep all essential text inside
    # x=675..1675 so the same artwork works at 2.35:1 and 1:1 without dragging.
    centered = [
        rect(0, 0, 2350, 1000, paper),
        image(art, 0, 0, 2350, 656),
        rect(0, 655, 2350, 8, ink),
        rect(62, 784, 534, 3, ink),
        rect(1754, 784, 534, 3, ink),
        rect(593, 773, 25, 25, rust),
        rect(1732, 773, 25, 25, rust),
        fit("series", 64, 866, en, 26, ink, 546, 700, 2),
        fit("edition", 2286, 866, edition, 26, ink, 546, 700, 3, "end") if edition else "",
        fit("event", 1175, 842, name, 144, ink, 890, 800, 1, "middle", minimum=38, box=(672, 882)),
        fit("organization", 1149, 944, org + "  /  " + mode, 32, ink, 408, 700, 2, "end", box=(894, 986)),
        rect(1174, 916, 3, 30, rust),
        fit("mark", 1202, 944, tag, 31, rust, 408, 700, 1),
    ]
    return {
        "海报": svg(1200, 1800, poster),
        "方封面": svg(1200, 1200, square),
        "横封面": svg(2350, 1000, wide),
        "秀米居中裁切封面": svg(2350, 1000, centered),
    }


def render(facts, copy, art_path, out, theme=None, png=True, warnings=None):
    drawings = design(facts, copy, load_art(art_path), theme or {}, warnings)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, content in drawings.items():
        p = out / (name + ".svg")
        p.write_text(content, encoding="utf8")
        paths.append(p)
    if png:
        rasterize(paths)
    return paths


def rasterize(paths):
    subprocess.run(
        ["node", str(Path(__file__).with_name("render.cjs")), *map(str, paths)],
        check=True,
        timeout=90,
        capture_output=True,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("facts", "answer", "art", "out", "theme"):
        p.add_argument("--" + k, type=Path, required=k != "theme")
    p.add_argument("--svg-only", action="store_true")
    a = p.parse_args()
    render(
        read(a.facts),
        read(a.answer),
        a.art,
        a.out,
        read(a.theme) if a.theme else {},
        not a.svg_only,
    )
