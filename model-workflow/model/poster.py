"""Compose editable typography over an original, unmodified illustration."""

import argparse
import base64
import re
import subprocess
import unicodedata
from html import escape
from pathlib import Path

from . import editorial
from .corpus import read
from .review import check
from .visual import LIBRARY, scene_art


FIELDS = {
    "event": "活动名称", "tagline": "海报短句", "access": "报名方式或参与说明",
    "organization": "主办单位", "series": "系列名", "edition": "期号",
    "date": "活动时间", "location": "地点", "deadline": "报名截止",
}


class LayoutError(ValueError):
    def __init__(self, name):
        self.field = name
        super().__init__(f"{FIELDS.get(name, name)}超出版面，请精简该项或选择仅导出推文")


def width(text):
    # Conservative em estimates, including full-width punctuation and wide Latin glyphs.
    return sum(0.8 if c.isascii() and c not in "WMwm@" else 1 for c in text)


_CLOCK=r"(?<!\d)\d{1,2}[:：]\d\d(?!\d)"
_CLOCKS=re.compile(_CLOCK+r"(?:\s*(?:到|至|[—–~～-]{1,2})\s*"+_CLOCK+r")?")


def wrap(text, size, maxw, tracking=0):
    """Split only at render time. Keep punctuation, numbers and Latin words together."""
    lines = []
    start = 0
    # Keep complete time windows together when the box can hold one.
    fixed={i for m in _CLOCKS.finditer(text) if width(m[0])*size+tracking*(len(m[0])-1)<=maxw
           for i in range(m.start()+1,m.end())}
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
                    i in fixed or a in "（【《“‘" or b in "，。！？、：；”’）》】％… "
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
                    if a in "，；。" and i-start >= (end-start)*.35 and width(text[i:])*size + tracking*(len(text)-i-1)<=maxw:
                        best=i
                        break
                    if i-start < (end-start)*.35:
                        break
                    continue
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


_ENDPOINT = r"(?:20\d{2}\s*年\s*)?\d{1,2}\s*月\s*\d{1,2}\s*[日号]\s*\d{1,2}[:：]\d{2}"
_DATE_SPAN = re.compile(rf"^({_ENDPOINT}\s*(?:[-–—]{{1,2}}|[~～至到])\s*)({_ENDPOINT})$")


def date_rows(value, size, maxw):
    """Keep both full endpoints intact, including the original separator."""
    if (width(value)*size>maxw and (pair:=_DATE_SPAN.fullmatch(value))
            and all(width(row)*size<=maxw for row in pair.groups())):
        return list(pair.groups())
    if width(value)*size>maxw:
        # Prefer semantic boundaries. A strict two-line fit avoids isolating
        # the last minute digits or separating the month from its day.
        candidates=[]
        for match in re.finditer(
                r"(?<=[，,；;])|(?<=[日号])(?=\s*(?:[（(]|\d{1,2}[:：]|开放|开展|举办|举行|安排))|"
                r"(?<=[及和、/／\s])(?=(?:20\d\d年)?\d{1,2}月|(?:上午|中午|下午|晚上|傍晚|晚)?\d{1,2}[:：])|"
                r"(?<=周[一二三四五六日天])(?=\d{1,2}[:：])",value):
            a,b=value[:match.start()],value[match.start():]
            if min(len(a.strip()),len(b.strip()))<3 or max(width(a),width(b))*size>maxw:
                continue
            candidates.append((abs(width(a)-width(b)),a,b))
        if candidates:
            _,a,b=min(candidates)
            return [a,b]
    return wrap(value,size,maxw)


def safe_deck(facts, value):
    """The same tagline can appear on the poster and both covers."""
    if facts.get("past_event") and re.search(
            r"报名|抢票|领票|购票|预约|扫码|入群|加群|倒计时|马上加入|等你来|名额|先到先得|快来参加|招募中",value):
        return "往期活动存档"
    return value


def cutoff(facts, action):
    """Render the confirmed cutoff separately from event time, never a live call on an archive."""
    value=facts.get("deadline")
    if (facts.get("mode")!="预告" or facts.get("past_event") or not isinstance(value,str)
            or not value.strip() or re.search(r"[\r\n]|待核实|待确认|待补充|待定",value)):
        return ""
    return "" if value in action else value


def print_fields(facts):
    """Resolve only generated blanks on a proof. Never invent a host or a venue."""
    page=dict(facts)
    if editorial.filing_note(facts,"account"):
        from .campus_flow import club_label
        group=facts.get("relatedClub")
        page["account"]=("活动社团 · "+group if club_label(group) else "校园纪事" if
                         facts["mode"]=="回顾" else "校园活动")
    for key in ("date","place"):
        if editorial.filing_note(facts,key):
            page[key]=""
    return page


def details(facts, action, ink):
    """Reserve space for every line before sizing the artwork. Never truncate facts."""
    fields = [
        ("date", "时间", facts["date"]),
        ("location", "地点", facts["place"]),
        ("access", "参与" if facts["mode"] == "预告" else "说明", action),
    ]
    if until:=cutoff(facts,action):
        fields.insert(2,("deadline", "截止", until))
    fields = [entry for entry in fields if entry[2]]
    widest = max(fields, key=lambda row: width(row[2]))
    if width(widest[2]) > 450:
        raise LayoutError(widest[0])
    # Prefer a generous illustration. Give dense plans more space down to a 480px hero.
    best = None
    for size in range(46, 28, -1):
        rows = [(date_rows if key in ("date","deadline") else wrap)(value, size, 870) for key, _, value in fields]
        step = round(size * 1.36)
        total = sum(map(len, rows)) * step + (len(fields)-1)*22
        budget = next((h for h in (306, 420, 626) if total <= h), None)
        if not budget:
            continue
        # At most three points for a cleaner clause break inside the same
        # vertical budget. Do not spend another row of the poster for it.
        dangling=any(re.match(r"^[^，；,、\s][，；,、]",line) or len(line.strip())<3
                     for section in rows for line in section[1:])
        rank=(budget, -size + (4 if dangling else 0))
        if best is None or rank < best[0]:
            best = rank, size, rows, step, total
        if budget == 306 and not dangling:
            break
    if best is None:
        raise LayoutError(widest[0])
    _, size, rows, step, total = best
    shift = max(0, total - 306)
    gap = (306 + shift - total) // (len(fields)+1)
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


def image(art, x, y, w, h, *, whole=False):
    fit = "meet" if whole else "slice"
    return (
        f'<svg x="{x}" y="{y}" width="{w}" height="{h}" overflow="hidden">'
        f'<image id="artwork" width="{w}" height="{h}" preserveAspectRatio="xMidYMid {fit}" xlink:href="{art}"/></svg>'
    )


def center_art(art, height, sides=""):
    """Keep unknown photos wholly inside the 1:1 window of a 2350 x 1000 cover.

    Only the matched panorama has a reviewed subject position in the middle.
    Do not select it from palette, account, title or file name alone.
    """
    matched=scene_art.ART.get(scene_art.identify(art))
    if matched and "details" in matched:
        # Two nonessential closeups outside the centred square. Coordinates
        # apply only to the reviewed pixels, even after a palette change.
        main=image(art,675,0,1000,height,whole=True)
        ink=matched["colors"][0]
        zoom=2.55
        for side,(u,v) in enumerate(matched["details"]):
            x=1675*side
            # The actual PNG is a 3:2 rectangle inside a 1000-wide SVG.
            inset=max(0,(1000-1.5*height)/2)
            dx=max(675-(1000-inset)*zoom,min(-inset*zoom,337.5-(inset+(1000-2*inset)*u/100)*zoom))
            dy=max(height*(1-zoom),min(0,height*(.5-v*zoom/100)))
            main+=(f'<clipPath id="detail{side}"><rect x="{x}" width="675" height="{height}"/></clipPath>'
                   f'<g clip-path="url(#detail{side})"><use xlink:href="#artwork" '
                   f'transform="translate({x+dx:.1f} {dy:.1f}) scale({zoom})"/>'
                   f'<rect x="{x}" width="675" height="{height}" fill="{ink}" opacity=".38"/></g>')
        return main
    source, panorama = LIBRARY / "folio.png", LIBRARY / "folio-wide.png"
    if source.is_file() and panorama.is_file() and art == load_art(source):
        return image(load_art(panorama), 0, 0, 2350, height)
    archive, film = LIBRARY / "archive.png", LIBRARY / "film.png"
    negative = film.is_file() and art == load_art(film)
    if negative or (archive.is_file() and art == load_art(archive)):
        # An exposed strip in the two wings. Keep the entire photograph
        # in the centre, with no image or live text spanning a crop boundary.
        edge="#133250" if negative else "#173E46"
        track=rect(0,0,675,height,edge)
        for x in range(14,659,56):
            for y in (17,height-44):
                track+=f'<rect x="{x}" y="{y}" width="33" height="27" rx="6" fill="#FFF6DD"/>'
        result=image(art,675,0,1000,height,whole=True)
        # Use detail crops of the very same artwork on the two film frames.
        # The first SVG remains the complete and independently verified centre.
        frames = (((0,0,0,-116),(1675,1705,-1355,-390)) if negative
                  else ((0,0,0,-585),(1675,1705,-1310,-55)))
        for origin,x,dx,dy in frames:
            result+=(f'<g transform="translate({origin} 0)">'+track+'</g>'
                     + f'<clipPath id="cell{x}"><rect x="{x}" y="68" width="645" height="{height-136}"/></clipPath>'
                     + f'<g clip-path="url(#cell{x})"><use xlink:href="#artwork" transform="translate({x+dx} {dy}) scale(2)"/>'
                     + f'<rect x="{x}" y="68" width="645" height="{height-136}" fill="#133940" opacity=".30"/></g>')
        return result
    stage = LIBRARY / "stage.png"
    if stage.is_file() and art == load_art(stage):
        # Deep side curtains extend the frame but keep the full illustration within the square.
        wing = (rect(0, 0, 694, height, "#103B40")
                + f'<path d="M0 0H648L349 {height}H0Z" fill="#9C2E1B"/>'
                + f'<path d="M122 0H248L78 {height}H0Z M476 0H587L281 {height}H198Z" fill="#661E1B"/>'
                + f'<path d="M284 0H433L154 {height}H98Z" fill="#C94224"/>')
        return (wing + '<g transform="translate(2350 0) scale(-1 1)">'+wing+'</g>'
                +image(art, 675, 0, 1000, height, whole=True))
    return image(art, 675, 0, 1000, height, whole=True) + sides


def info_lines(key, title, baseline, text, color, warnings):
    # Three baselines fit within each 92px information row.
    if len(text) > 105:
        if warnings is not None:
            warnings.append(f"海报的{title}信息过长，已改为引导阅读推文，完整内容见海报文案。")
        text = "详见活动推文" if key != "access" else "参与详情请见活动推文"
    rows = 1 if len(text) <= 26 else 2 if len(text) <= 56 else 3
    length = (len(text) + rows - 1) // rows
    size = min((46, 32, 23)[rows-1], int(820 / length))
    # The last-resort draft still uses the same time-aware line breaker.
    for attempt in range(size, 6, -1):
        lines = (date_rows if key in ("date","deadline") else wrap)(text, attempt, 861)
        if len(lines)<=rows:
            size=attempt
            break
    result = []
    for i,line in enumerate(lines):
        y = round(baseline - 15 + size * .35 + (i-(len(lines)-1)/2)*size*1.23)
        result.append(label(key if not i else f"{key}-{i+1}", 265, y, line, size, color, 870, 700))
    return "".join(result)


def illustrated_set(facts, art, palette, deck, mode, tag, fit, info, shift):
    """Keep the sheet illustration intact and set all titles as editable type."""
    paper, ink, rust = palette
    name, org = facts["name"], facts["account"]
    if facts.get("past_event") and "AI生成" not in tag:
        tag = "往期试稿 · 请勿报名"
    serif = 'font-family="Songti SC, STSong, SimSun, Noto Serif CJK SC, serif"'

    def heading(x, top, bottom, size, width, alignment="middle"):
        words = fit("event", x, (top+bottom)//2 + size//3, name, size, ink, width, 800, 2,
                    alignment, minimum=38, box=(top, bottom))
        return f'<g {serif}>{words}</g>'

    def sprig(x, y, scale=1):
        return (f'<g transform="translate({x} {y}) scale({scale}) rotate(-15)">'
                '<path d="M-3-10C-33-40 20-54 9-15C32-50 52-3 17-2C52 7 27 40 8 15'
                'C18 49-25 49-11 14C-44 44-56-4-15-3C-51-12-20-52-3-10Z" fill="#F5B23B"/>'
                f'<circle r="9" fill="{rust}"/></g>')

    def imprint(w, y, size=30):
        return [sprig(88, y-12, .65),
                fit("organization", 135, y, org, size, ink, w-565, 600, 2, box=(y-66,y+24)),
                fit("mark", w-64, y, tag, size-3, rust, 368, 500, 1, "end")]

    # The information panel grows upwards when a verified registration line is long.
    # Its individual baselines, text ids and wrapping rules are shared with other themes.
    poster = [
        rect(0, 0, 1200, 1800, paper),
        image(art, 0, 0, 1200, 800-shift, whole=True),
        f'<g transform="translate(0 {-shift})">',
        fit("tagline", 600, 904, deck, 37, rust, 1030, 600, 6, "middle", box=(826,925)),
        heading(600, 936, 1172, 124, 1072),
        f'<path fill="none" stroke="{rust}" stroke-width="5" stroke-linecap="round" '
        'd="M420 1210Q520 1170 583 1206C668 1247 683 1145 618 1193Q575 1232 773 1190"/>',
        fit("type", 65, 1326, mode, 35, rust, 220, 700, 4),
        fit("audience", 1136, 1326, facts["audience"], 34, ink, 770, 500, 1, "end",
            box=(1242,1358)) if facts.get("audience") else "",
        rect(65, 1365, 1070, 2, ink), '</g>',
        '<g transform="translate(0 -26)">', *info, '</g>',
        rect(65, 1710, 1070, 2, ink), *imprint(1200, 1770, 28),
    ]
    square = [
        rect(0, 0, 1200, 1200, paper),
        image(art, 0, 0, 1200, 800, whole=True),
        heading(600, 817, 1060, 125, 1072),
        *imprint(1200, 1142),
    ]
    wide = [
        rect(0, 0, 2350, 1000, paper),
        image(art, 910, 0, 1440, 1000, whole=True),
        sprig(455, 128, 1.25),
        fit("organization", 455, 250, org, 36, ink, 779, 600, 3, "middle", box=(190,307)),
        heading(455, 313, 625, 144, 811),
        fit("tagline", 455, 742, deck, 44, rust, 765, 600, 3, "middle", box=(628,800)),
        fit("mark", 455, 919, tag, 28, ink, 760, 500, 2, "middle"),
    ]
    # The initial square crop of a 2.35:1 image spans x=675..1675.
    banner = center_art(art, 667, sprig(334, 413, 1.62) + sprig(2016, 413, 1.62))
    centered = [
        rect(0, 0, 2350, 1000, paper), banner,
        heading(1175, 670, 877, 135, 898),
        fit("organization", 1129, 942, org, 30, ink, 410, 600, 1, "end", box=(877,978)),
        fit("mark", 1212, 942, tag, 29, rust, 397, 500, 1),
    ]
    return {"海报": svg(1200, 1800, poster), "方封面": svg(1200, 1200, square),
            "横封面": svg(2350, 1000, wide), "秀米居中裁切封面": svg(2350, 1000, centered)}


def design(facts, copy, art, theme, warnings=None):
    drawings = _standard_design(facts, copy, art, theme, warnings)
    if theme.get("poster_layout") in ("column", "spread", "gallery"):
        from .guided_poster import compose
        try:
            drawings["海报"] = compose(print_fields(facts), copy, art, theme)
        except (LayoutError, OSError):
            if warnings is not None:
                warnings.append("备选构图放不下完整文字或主图不可用，已保留原海报版式。")
    return drawings


def _standard_design(facts, copy, art, theme, warnings=None):
    def fit(key, x, y, value, size, color, maxw, weight=500, tracking=0,
            align="start", minimum=18, *, box=None):
        if key == "event" and box and value.count("——") == 1:
            # A plan often has a short headline and an official subtitle.
            # Keep the em dashes with the subtitle and preserve the exact full name.
            head, sub = value.split("——")
            height = box[1] - box[0]
            if head.strip() and sub.strip():
                sub = "——" + sub
                first = min(size, int(height * .56), int((maxw-tracking*(len(head)-1))/width(head)))
                second = min(int(first*.52), int(maxw/width(sub)))
                if first >= minimum and second >= 26:
                    baseline = box[0] + (height-first-second-21)//2 + first
                    return (label(key,x,baseline,head,first,color,maxw,weight,tracking,align) +
                            label("event-2",x,baseline+21+second,sub,second,color,maxw,500,0,align))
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
    deck = safe_deck(facts,lines[1])
    action = lines[4]
    # Validate all source fields above, including draft warnings. Only the
    # rendered sheet can omit an empty slot. The editor retains every warning.
    if editorial.filing_note(facts,"account") and action==org:
        action="现场记录" if facts["mode"]=="回顾" else "活动资料"
    facts=print_fields(facts)
    org=facts["account"]
    if facts.get("past_event"):
        # The standard design is also the fallback for a guided draft. Keep
        # the historic warning even when the alternate composition cannot fit.
        tag = "往期试稿 · 请勿报名"
        action = "本场活动已结束"
    tag=scene_art.photo_mark(tag,art,theme)
    if not deck or not action:
        raise ValueError("需提供活动短句和参与说明")
    series = theme.get("series") or ""
    edition = theme.get("edition", "")

    def mast(w):
        return [
            rect(64, 52, 22, 22, rust),
            fit("organization", 102, 76, org, 31, ink, 410, 700, 3, box=(12, 102)),
            fit("series", w - 64, 75, series or mode, 24, ink, w - 560, 700, 2, "end"),
            rect(64, 108, w - 128, 3, ink),
        ]

    # Live text remains separate from the art. All event details come from confirmed facts.
    try:
        shift, info = details(facts, action, ink)
    except LayoutError:
        if facts.get("review_mode") != "draft":
            raise
        fields = [("date", "时间", facts["date"]), ("location", "地点", facts["place"]),
                  ("access", "参与" if facts["mode"]=="预告" else "说明", action)]
        if until:=cutoff(facts,action):
            fields.insert(2,("deadline", "截止", until))
        fields = [entry for entry in fields if entry[2]]
        shift, info = max(0,len(fields)-3)*92, []
        for i, (key, caption, value) in enumerate(fields):
            y = 1492 - shift + i * 92
            info.append(label("key-"+key,65,y,caption,30,ink,148,500,8))
            info.append(info_lines(key,caption,y,value,ink,warnings))
    if theme.get("layout") == "story" and theme.get("poster_layout") not in ("lead", "frame", "split"):
        return illustrated_set(facts, art, palette, deck, mode, tag, fit, info, shift)
    poster = [
        rect(0, 0, 1200, 1800, paper),
        *mast(1200),
        fit("event", 56, 319, name, 172, ink, 1088, 800, 2, minimum=48, box=(130, 357)),
        fit("tagline", 67, 423, deck, 47, rust, 1070, 700, 1, minimum=27, box=(369, 472)),
        image(art, 0, 487, 1200, 800 - shift, whole=True),
        rect(0, 1287 - shift, 1200, 9, ink),
        fit("type", 63, 1380 - shift, mode, 31, rust, 252, 700, 5),
        fit("edition", 1136, 1380 - shift, edition, 24, rust, 735, 700, 3, "end") if edition else "",
        rect(64, 1411 - shift, 1072, 2, ink),
    ]
    # Preserve the adaptive information band and audit footer in every composition.
    composition = theme.get("poster_layout")
    if composition == "lead":
        poster = [
            rect(0, 0, 1200, 1800, paper),
            image(art, 0, 0, 1200, 800 - shift),
            rect(0, 800 - shift, 1200, 14, rust),
            fit("organization", 64, 888-shift, org, 34, ink, 570, 700, 1),
            fit("series", 1136, 888-shift, series or mode, 26, rust, 470, 700, 1, "end"),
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
        image(art, 0, 372, 1200, 736, whole=True),
        fit("tagline", 64, 1170, deck, 34, ink, 764, 700, 0, box=(1111, 1195)),
        fit("mark", 1136, 1170, tag, 21, rust, 307, 700, 1, "end"),
    ]
    wide = [
        rect(0, 0, 2350, 1000, paper),
        image(art, 1090, 0, 1260, 1000, whole=True),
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
        center_art(art, 656),
        rect(0, 655, 2350, 8, ink),
        rect(62, 784, 534, 3, ink),
        rect(1754, 784, 534, 3, ink),
        rect(593, 773, 25, 25, rust),
        rect(1732, 773, 25, 25, rust),
        fit("series", 64, 866, series, 26, ink, 546, 700, 2) if series else "",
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
