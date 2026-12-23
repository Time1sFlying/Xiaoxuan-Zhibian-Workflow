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


def width(text):
    return sum(1 if unicodedata.east_asian_width(c) in "WFA" else 0.68 for c in text)


def label(name, x, y, text, size, color, maxw, weight=500, tracking=0, align="start", minimum=18):
    size = min(size, int((maxw - tracking * max(len(text) - 1, 0)) / max(width(text), 1)))
    if size < minimum:
        raise ValueError(f"{name} 文字过长，请缩短或换行，避免裁切")
    return (
        f'<text id="{name}" x="{x}" y="{y}" text-anchor="{align}" font-size="{size}" '
        f'font-weight="{weight}" letter-spacing="{tracking}" fill="{color}">{escape(text)}</text>'
    )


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


def design(facts, copy, art, theme):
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
    tag = "模拟活动  /  非真实通知" if facts.get("demo") else "待审核"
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

    def word(*args, **kwargs):
        return label(*args, **kwargs)

    def mast(w):
        return [
            rect(64, 52, 22, 22, rust),
            word("organization", 102, 76, org, 31, ink, 410, 700, 3),
            word("series", w - 64, 75, en, 24, ink, w - 560, 700, 2, "end"),
            rect(64, 108, w - 128, 3, ink),
        ]

    # Live text remains separate from the art. All event details come from confirmed facts.
    poster = [
        rect(0, 0, 1200, 1800, paper),
        *mast(1200),
        word("event", 56, 319, name, 172, ink, 1088, 800, 2, minimum=54),
        word("tagline", 67, 423, deck, 47, rust, 1070, 700, 1, minimum=30),
        image(art, 0, 487, 1200, 800),
        rect(0, 1287, 1200, 9, ink),
        word("type", 63, 1380, mode, 31, rust, 252, 700, 5),
        word("edition", 1136, 1380, edition, 24, rust, 735, 700, 3, "end") if edition else "",
        rect(64, 1411, 1072, 2, ink),
    ]
    for i, (k, title, value) in enumerate(
        [
            ("date", "时间", facts["date"]),
            ("location", "地点", facts["place"]),
            ("access", "参与" if facts["mode"] == "预告" else "说明", action),
        ]
    ):
        y = 1492 + i * 92
        poster.extend(
            [
                word("key-" + k, 65, y, title, 30, ink, 148, 500, 8),
                word(k, 265, y, value, 46, ink, 870, 700, 0, minimum=29),
            ]
        )
    poster.extend(
        [
            rect(64, 1720, 1072, 3, ink),
            word("mark", 65, 1772, tag, 23, ink, 680, 500, 2),
            rect(1030, 1752, 44, 18, rust),
            rect(1092, 1752, 44, 18, ink),
        ]
    )
    square = [
        rect(0, 0, 1200, 1200, paper),
        *mast(1200),
        word("event", 55, 310, name, 172, ink, 1090, 800, 2, minimum=48),
        image(art, 0, 372, 1200, 736),
        word("tagline", 64, 1170, deck, 34, ink, 790, 700, 0),
        word("mark", 1136, 1170, tag, 21, rust, 307, 700, 1, "end"),
    ]
    wide = [
        rect(0, 0, 2350, 1000, paper),
        image(art, 1090, 0, 1260, 1000),
        rect(65, 82, 30, 30, rust),
        word("organization", 123, 111, org, 40, ink, 850, 700, 4),
        rect(65, 163, 950, 3, ink),
        word("type", 65, 313, mode, 40, rust, 810, 700, 6),
        word("event", 54, 558, name, 151, ink, 970, 800, 1, minimum=50),
        word("tagline", 67, 686, deck, 46, ink, 947, 500, 0, minimum=25),
        rect(65, 845, 950, 3, ink),
        word("mark", 65, 918, tag, 27, ink, 565, 500, 1),
        word("edition", 1015, 918, edition, 24, rust, 410, 700, 1, "end") if edition else "",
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
        word("series", 64, 866, en, 26, ink, 546, 700, 2),
        word("edition", 2286, 866, edition, 26, ink, 546, 700, 3, "end") if edition else "",
        word("event", 1175, 842, name, 144, ink, 890, 800, 1, "middle", minimum=48),
        word("organization", 1149, 944, org + "  /  " + mode, 32, ink, 408, 700, 2, "end"),
        rect(1174, 916, 3, 30, rust),
        word("mark", 1202, 944, tag, 31, rust, 408, 700, 1),
    ]
    return {
        "海报": svg(1200, 1800, poster),
        "方封面": svg(1200, 1200, square),
        "横封面": svg(2350, 1000, wide),
        "秀米居中裁切封面": svg(2350, 1000, centered),
    }


def render(facts, copy, art_path, out, theme=None, png=True):
    drawings = design(facts, copy, load_art(art_path), theme or {})
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, content in drawings.items():
        p = out / (name + ".svg")
        p.write_text(content, encoding="utf8")
        paths.append(p)
    if png:
        subprocess.run(
            ["node", str(Path(__file__).with_name("render.cjs")), *map(str, paths)],
            check=True,
            timeout=90,
        )
    return paths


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
