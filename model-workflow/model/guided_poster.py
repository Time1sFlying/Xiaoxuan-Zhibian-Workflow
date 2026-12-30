"""Optional, source-locked poster compositions using the existing SVG primitives."""
import re
from .visual import COLUMN_X, scene_art
from .poster import LIBRARY, LayoutError, cutoff, image, label, load_art, rect, safe_deck, svg


def column_title(name):
    """A single upright CJK title, reserving a separate track for subtitles."""
    title = name.partition("——")[0]
    return bool(re.fullmatch(r"(?=.{3,12}$)[\u4e00-\u9fff]+(?:·[\u4e00-\u9fff]+)?", title))


def compose(f, copy, art, theme):
    variant = theme["poster_layout"]
    if variant == "column" and not column_title(f["name"]):
        variant = "spread"
    column = variant == "column"
    # Locked to known pixels. A replacement on reflow must never inherit another subject's crop.
    if column:
        illustration = scene_art.identify(art)
        if illustration:
            shift = COLUMN_X.get(illustration)
        else:
            shift = next((dx for key,dx in COLUMN_X.items() if key not in scene_art.ART
                          and (LIBRARY / (key+".png")).is_file()
                          and art==load_art(LIBRARY / (key+".png"))), None)
        if shift is None:
            column, variant = False, "spread"
    paper, ink, accent = (theme[k] for k in ("paper", "ink", "accent"))
    title, _, subtitle = f["name"].partition("——")
    sub = "——"+subtitle if subtitle else ""
    deck = safe_deck(f,copy["poster"].splitlines()[1])
    headline = False
    if not column and not sub:
        acronym = re.fullmatch(r"([A-Za-z][A-Za-z0-9.+-]{1,11})([（(][^（）()]+[）)].*)", title)
        if acronym:
            # Prefer the actual question over repeating a club abbreviation in
            # large type. Keep the full name intact on the attribution line.
            headline = variant != "gallery" and len(deck) <= 14 and deck.endswith(("？","?"))
            if not headline:
                title, sub = acronym.groups()
    historic = bool(f.get("past_event"))
    mode = {"预告": "活动预告", "回顾": "活动回顾", "通知": "活动通知"}[f["mode"]]
    status = "往期试稿 · 请勿报名" if historic else ("测试稿 · 请勿发布" if f.get("demo") else "待审核")
    status=scene_art.photo_mark(status,art,theme)
    show_route = f["mode"] == "预告" and not historic
    items = [f'<g id="composition-{variant}">', rect(0, 0, 1200, 1800, paper)]

    def put(key, x, y, text, size, w, color=ink, weight=600, *, align="start", tracking=0,
            minimum=38, serif=False, box=None):
        val = label(key, x, y, text, size, color, w, weight, tracking, align, minimum, box=box)
        if serif:
            val = '<g font-family="Songti SC, STSong, SimSun, Noto Serif CJK SC, serif">'+val+'</g>'
        items.append(val)

    def rule(x, y, w, h=2):
        items.append(rect(x, y, w, h, ink))

    def vertical(key, x, text, size, first, step, color, offset=1):
        for i, char in enumerate(text):
            n = i + offset
            put(key if n==1 else key+'-'+str(n), x, first+step*i, char, size,
                size+4, color, 800 if offset==1 else 500, align="middle", serif=True)

    if column:
        # The horizontal offset keeps the subject inside the 46% portrait slice.
        items.append('<svg x="52" y="52" width="774" height="1120" overflow="hidden">'
                     f'<image id="artwork" x="{shift}" width="1680" height="1120" xlink:href="{art}"/></svg>')
        step = min(158, 1080 // len(title), 968 // (len(title)-1))
        first=174+max(0,(948-step*(len(title)-1))//2)
        vertical("event", 1072, title, min(135, step-11), first, step, ink)
        if sub:
            if len(sub) > 20:
                raise LayoutError("event")
            # Keep the two em dashes together as an upright stroke in the second column.
            rise = min(232, max(0,(885-51*(len(subtitle)-1))//2))
            items.append(f'<text id="event-{len(title)+1}" x="0" y="0" '
                         f'transform="translate(918 {68+rise}) rotate(90)" font-size="46" fill="{accent}">——</text>')
            vertical("event", 902, subtitle, 43, 217+rise, 51, accent, len(title)+2)
        elif (show_route and deck not in (title,"校园"+f["mode"])
              and re.fullmatch(r"[\u4e00-\u9fff]{5,16}",deck)):
            # The registration line takes up the lower strip. Keep the
            # independently verified action next to the vertical short title.
            vertical("tagline",902,deck,46,156+max(0,(798-54*(len(deck)-1))//2),54,accent)
        if not sub or len(subtitle) <= 15:
            items.append(f'<circle cx="902" cy="1117" r="20" fill="{accent}"/>')
    else:
        put("organization", 58, 93, f["account"], 40, 750, weight=600, minimum=32)
        put("type", 1142, 93, mode, 37, 300, accent, align="end", tracking=4, minimum=32)
        rule(58, 130, 1084)
        gallery = variant == "gallery"
        if gallery:
            # A retrospective opens on the whole work and reads the title as its caption.
            items.append(image(art, 30, 165, 1140, 760, whole=True))
        x, y, align = (56,1080,"start") if gallery else (600,290,"middle")
        # For a named festival followed by the actual event, leave a separate
        # line for the reader's choice. Keep every character in the name.
        series = (variant == "spread" and sub.startswith("——") and
                  re.search(r"(?:文化节|艺术节|文化周|活动周|系列活动|系列讲座|运动会)$", title)
                  and 2<=len(title)<=20 and 3<=len(subtitle)<=14 and 4<=len(deck)<=14
                  and deck not in (title, subtitle, "校园"+f["mode"]))
        if series:
            put("event", x, 190, title, 42, 1080, ink, 500, align=align, tracking=2, minimum=38)
            put("event-2", x, 304, sub, 96, 1090, ink, 800, align=align, tracking=2, serif=True, minimum=62)
            put("tagline", x, 382, deck, 49, 1080, accent, 600, align=align, tracking=2)
        elif headline:
            put("tagline", x, y, deck, 120, 1090, ink, 800, align=align, tracking=2, serif=True, minimum=66)
            put("event", x, y+82, title, 48, 1080, accent, 500, align=align, tracking=1, minimum=38)
        else:
            put("event", x, y, title, 112 if gallery else 128, 1090, ink, 800, align=align, tracking=2,
                serif=True, minimum=66)
        if sub and not series:
            put("event-2", x, y+82, sub, 48, 1080, accent, 500, align=align, tracking=2)
        elif not series and not headline and deck not in (title, "校园"+f["mode"]):
            put("tagline", x, y+82, deck, 48, 1080, accent, 500, align=align, tracking=2)
        if not gallery:
            items.append(image(art, 30, 418, 1140, 760, whole=True))

    # Give the date an independent scale. Keep all source characters and IDs
    # so the final SVG can be checked against the same fields that fed Word.
    date = f["date"]
    found = re.fullmatch(r"((?:20\d\d\s*年\s*)?\d{1,2}\s*月\s*\d{1,2}\s*日[，,、]?)(.*)", date)
    place = re.fullmatch(r"(.{1,8}校区)(.+)", f["place"])
    if not place:
        # A short institution and a venue with Latin characters often fit
        # on two complete lines when a greedy wrap would strand one glyph.
        place = re.fullmatch(r"(.{0,7}(?:图书馆|体育馆|活动中心|教学楼))"
                             r"([A-Za-z][A-Za-z .·-]{1,8}[\u4e00-\u9fff]{1,5})",f["place"])
    if not place:
        place = re.fullmatch(r"(.{3,9})(（[^（）]{2,8}）)",f["place"])
    if not place and len(f["place"]) > 9:
        # Keep a building name and a room or floor on readable lines.
        place = re.fullmatch(r"(.{1,8}(?:中心|剧场|大厦|大学|学院|图书馆|礼堂|校区|楼|馆))"
                             r"((?:[一二三四五六七八九十\d]+[层楼]|[A-Z]?\d+|学生活动|报告厅).{0,8})", f["place"])
        if place and max(map(len,place.groups()))>10:
            place = None
    color = ink if theme.get("poster_focus") == "到场" else accent
    if not date or not f["place"]:
        if date or f["place"]:
            put("date" if date else "location", 600, 1378, date or f["place"], 74, 1080,
                color, 700, align="middle", minimum=42, box=(1228,1468))
        else:
            body=copy["body"]
            rounds=len(set(re.findall(r"预赛|初赛|复赛|淘汰赛|半决赛|总决赛|决赛",body)))>=2
            caption="分轮赛程见正文" if rounds and re.search(r"\d+月\d+日",body) else "往期活动" if historic else "活动纪实"
            put("archive",600,1378,caption,68,1080,color,700,align="middle",tracking=4)
    else:
        if found:
            day = re.fullmatch(r"(20\d\d\s*年\s*)(.+)", found[1])
            if day:
                put("date", 57, 1244, day[1], 38, 543, ink, 500)
            put("date-1" if day else "date", 54, 1345, day[2] if day else found[1],
                89, 543, color, 800, minimum=46, serif=True)
            if found[2].strip():
                put("date-2", 57, 1433, found[2], 53, 558, minimum=40)
        else:
            put("date", 56, 1354, date, 66, 550, color, 700, minimum=44, box=(1228,1468))
        rule(626, 1243, 2, 216)
        if place:
            put("location", 683, 1325, place[1], 52, 470, ink, 500)
            put("location-2", 683, 1433, place[2], 52, 470, ink, 700, minimum=41)
        else:
            put("location", 683, 1383, f["place"], 56, 461, ink, 600, minimum=42, box=(1228,1468))
    rule(55, 1518, 1090)
    if show_route:
        if until:=cutoff(f,f["signup"]):
            # Keep dates distinct. A long route falls back to the expandable
            # text area in the standard layout instead of hiding the deadline.
            put("key-deadline",55,1575,"截止",35,130,accent,600,minimum=34)
            put("deadline",176,1575,until,39,965,accent,700,minimum=34)
            put("access",55,1648,f["signup"],42,1090,ink,600,minimum=36)
        else:
            put("access", 55, 1610, f["signup"], 47, 1090, accent, 600, minimum=40, box=(1536,1657))
    else:
        line = f.get("audience") or (deck if column or sub else "")
        if not line and historic:
            line = "本场活动已结束"
        if line:
            put("audience", 55, 1614, line, 47, 1080, ink, 500, tracking=3)
    if column:
        put("organization", 55, 1730, f["account"], 37, 665, ink, 600, minimum=32)
    else:
        items.append(rect(55, 1710, 280, 3, accent))
    put("mark", 1144, 1730, status, 37, 430, accent, 600, align="end", minimum=33)
    items.append('</g>')
    return svg(1200, 1800, items)
