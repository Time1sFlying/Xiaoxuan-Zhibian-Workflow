"""Small illustrated section titles. Body copy and logistics always remain text."""
import hashlib
import re
import subprocess
import tempfile
from html import escape
from pathlib import Path

from .poster import width, wrap
from .publication import plain


def mix(a, b, fraction):
    def parts(c):
        return [int(c[i:i+2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x*(1-fraction) + y*fraction):02x}" for x,y in zip(parts(a), parts(b)))


def photographic_plate(ink, accent, phase):
    """A camera, two contact prints or the old building at the left of a section."""
    sun="#F9BD54"
    ivory="#FFF6DF"
    jade=mix(ink, "#9CDDC6", .65)
    glass=mix(ink, "#2A766A", .61)
    frame=f'''<path d="M0 210L79 113L279 212L355 173L448 244H0Z" fill="{jade}" opacity=".75"/>
        <path d="M37 79V33H84M355 33H402V79M37 169V215H84M355 215H402V169"
              fill="none" stroke="{glass}" stroke-width="6"/>'''
    if phase==1:
        subject=f'''<g transform="translate(220 128) rotate(-6)">
          <rect x="-103" y="-86" width="36" height="35" rx="7" fill="{accent}"/>
          <path d="M-57-58L-36-95H34L57-58" fill="{ink}"/>
          <rect x="-124" y="-66" width="248" height="145" rx="14" fill="{ivory}" stroke="{ink}" stroke-width="7"/>
          <path d="M-121-30H121V56H-121Z" fill="{glass}"/>
          <rect x="68" y="-53" width="34" height="14" fill="{ink}" rx="3"/>
          <circle cx="0" cy="7" r="65" fill="{ink}"/><circle cx="0" cy="7" r="53" fill="{ivory}"/>
          <circle cx="0" cy="7" r="43" fill="{glass}"/><circle cx="0" cy="7" r="29" fill="{ink}"/>
          <circle cx="-15" cy="-8" r="11" fill="{ivory}"/><circle cx="-96" cy="-44" r="9" fill="{accent}"/>
          </g><path d="M353 54L363 80L389 87L362 94L353 122L346 95L319 87L345 80Z" fill="{sun}"/>'''
    elif phase==2:
        subject=""
        for x,y,angle,sky,slope in ((150,113,-12,jade,glass),(272,143,9,glass,accent)):
            subject+=f'''<g transform="translate({x} {y}) rotate({angle})">
                <rect x="-79" y="-75" width="158" height="151" fill="{ivory}" stroke="{ink}" stroke-width="4"/>
                <rect x="-64" y="-61" width="128" height="105" fill="{sky}"/>
                <circle cx="26" cy="-26" r="21" fill="{sun}"/>
                <path d="M-64 10L-27-27L23 44H-64Z" fill="{slope}"/>
                <path d="M-32 44L25-5L64 19V44Z" fill="{ink}"/></g>'''
    else:
        subject=f'''<circle cx="300" cy="89" r="53" fill="{sun}"/>
            <path d="M106 212V100H315V212Z" fill="{accent}"/><path d="M90 102L211 47L333 102Z" fill="{ivory}" stroke="{ink}" stroke-width="5"/>
            <path d="M181 212V153A29 29 0 0 1 239 153V212" fill="{ivory}"/><path d="M191 212V155A19 19 0 0 1 229 155V212" fill="{ink}"/>
            <path d="M132 125H153V175H132Z M268 125H289V175H268Z" fill="{ink}"/>
            <circle cx="79" cy="132" r="40" fill="{glass}"/><circle cx="352" cy="138" r="29" fill="{glass}"/>
            <path d="M79 134V213M353 137V213M66 212H362" fill="none" stroke="{ink}" stroke-width="8"/>'''
    return frame+subject


def landscape(subject, ink, accent, i):
    """Reusable one-third-width vignettes, clipped at the same baseline."""
    mid = mix(ink, "#93B4E4", .55)
    faint = mix(mid, "#FFFFFF", .5)
    if subject == "film":
        return photographic_plate(ink,accent,i)
    if subject == "sky" and i == 2:
        return f"""
        <path d="M0 0H245Q384 17 413 244H0Z" fill="url(#dusk)"/>
        <circle cx="161" cy="162" r="141" fill="#FFE3AD"/>
        <path d="M157 21A141 141 0 0 1 275 244H125C232 164 218 67 157 21Z" fill="#F7C992"/>
        <g fill="#D99274" opacity=".63"><circle cx="89" cy="98" r="25"/><circle cx="137" cy="53" r="9"/>
        <circle cx="193" cy="185" r="31"/><circle cx="254" cy="128" r="14"/><circle cx="78" cy="207" r="17"/>
        <circle cx="104" cy="158" r="8"/><circle cx="152" cy="128" r="6"/></g>
        <path d="M0 213Q36 227 90 240T235 224Q330 148 407 185L451 244H0Z" fill="{mid}"/>
        <path d="M211 244Q327 209 344 141Q372 215 451 220V244Z" fill="{ink}"/>
        <path d="M305 39l4 15 13 6-13 4-4 15-5-15-15-4 15-6Z M49 23l3 11 9 2-9 4-3 9-3-9-11-4 11-2Z" fill="white"/>"""
    if subject == "sky" and i == 0:
        return f"""
        <path d="M0 0H266Q364 5 399 244H0Z" fill="url(#dusk)"/>
        <path d="M100 20a39 39 0 1 0 50 60a44 44 0 0 1 -50 -60Z" fill="#FFF6C3"/>
        <path d="M0 171Q75 84 174 150T314 124L397 217H0Z" fill="{mid}"/>
        <path d="M0 174H378L400 244H0Z" fill="{faint}"/>
        <g fill="none" stroke="{ink}" stroke-linecap="round">
        <path d="M0 185Q180 56 366 185" stroke-width="20"/>
        <path d="M0 152Q180 27 366 152" stroke-width="6"/>
        <path d="M36 133V157M82 111V136M129 97V124M177 91V115M225 96V123M269 106V132M321 129V158M384 191V75" stroke-width="6"/>
        </g>
        <path d="M0 191L57 175L33 210H0ZM263 193Q340 159 460 188V244H316Z" fill="{ink}"/>
        <path d="M65 208H145M96 219H226M50 230H100M213 201H261" stroke="{mid}" stroke-width="5"/>
        <circle cx="384" cy="76" r="15" fill="#FFD68D"/><circle cx="262" cy="42" r="5" fill="#FFFFFF"/>
        <path d="M218 19l5 14 14 5-14 4-5 17-4-17-15-4 15-5Z" fill="#FFFFFF"/>"""
    if subject == "sky":
        return f"""
        <path d="M0 0H320Q490 127 298 244H0Z" fill="url(#dusk)"/>
        <g fill="#FFF6C3"><path d="M119 29a40 40 0 1 0 50 60a46 46 0 0 1 -50 -60Z"/>
        <path d="M220 35l4 18 17 5-17 4-4 18-5-18-17-4 17-5Z M48 75l3 12 11 3-11 3-3 12-3-12-11-3 11-3Z"/>
        <circle cx="186" cy="95" r="3"/><circle cx="287" cy="27" r="4"/><circle cx="78" cy="26" r="3"/>
        <circle cx="285" cy="75" r="3"/><circle cx="180" cy="22" r="2"/></g>
        <path d="M0 180Q60 112 123 159T294 164T415 137V245H0Z" fill="{mid}"/>
        <path d="M0 185L24 179L34 144L44 176L62 165L99 163L131 182H155V160H166V148H177V139H183V154H193V182H235V234H0Z" fill="{ink}" opacity=".75"/>
        <path d="M0 196H390V245H0Z" fill="{faint}"/><path d="M0 203H260 M35 213H123 M155 224H202" stroke="{mid}" stroke-width="5"/>
        <g transform="translate({255 - 9*i} 131)" stroke="{ink}" stroke-linecap="round">
        <path d="M0 0L-36 101M0 0L42 101M0 0V104" stroke-width="8"/>
        <g transform="rotate({26 + 4*i})"><path d="M-58 -19H41V8H-58Z" fill="#FDEECA" stroke-width="4"/>
        <path d="M-58 -20V10M-29 -20V10M32 -20V10M42 -6H64" stroke-width="9"/></g></g>
        <path d="M86 245Q163 200 259 216T453 185V245Z" fill="{ink}"/>
        <path d="M292 235Q345 225 393 202" stroke="#FAC47C" stroke-width="7" fill="none"/>"""
    if subject == "paper":
        return f"""
        <path d="M0 0H236Q453 44 340 244H0Z" fill="{faint}"/>
        <circle cx="107" cy="121" r="86" fill="#F4CB82"/>
        <g transform="translate(184 128) rotate({-18+i*3})">
        <path d="M-89 -65H75L100 -40V79H-89Z" fill="{mid}"/>
        <path d="M-99 -82H65L90 -57V61H-99Z" fill="#FFFEF9"/>
        <path d="M65 -82V-57H90" fill="{faint}"/>
        <path d="M-72 -38H28M-72 -13H-6M-72 12H14" stroke="{mid}" stroke-width="7" stroke-linecap="round"/>
        <path d="M27 3q-23-26-33 2q-2 13 33 37q35-24 33-37q-10-28-33-2Z" fill="{accent}"/></g>
        <path d="M205 235Q314 185 343 35" stroke="{ink}" fill="none" stroke-width="5"/>
        <path d="M338 66Q373 3 394 27Q386 71 338 66M319 111Q271 92 287 50Q319 60 319 111M299 156Q338 109 382 136Q366 170 299 156M263 196Q226 173 233 141Q279 154 263 196Z" fill="{ink}"/>
        <path d="M0 226Q76 185 194 225T419 199V244H0Z" fill="{mid}"/>"""
    return f"""
    <path d="M0 0H230Q450 66 342 244H0Z" fill="{faint}"/>
    <circle cx="{110 + 23*i}" cy="85" r="53" fill="#F6B670"/>
    <path d="M0 146Q60 111 146 151T325 151L420 243H0Z" fill="{mid}"/>
    <g fill="{ink}"><path d="M0 244V188H46V158H74V130L93 94L112 130V158H144V116L197 95V177H233V75L249 45L263 75V149H273V138H299V166H336V214H379V244Z"/></g>
    <g stroke="{faint}" stroke-width="5"><path d="M155 126V169M168 122V169M181 118V169M245 82V182M254 82V182"/>
    <path d="M0 211H334M18 226H187M242 236H300"/></g>
    <path d="M0 243Q105 189 174 194T404 165" stroke="#F7DD98" stroke-width="10" fill="none"/>"""


def strip(title, index, subject, palette, heading, style):
    ink = mix(palette["ink"], "#18223A", .26)
    accent = palette["accent"]
    pale = mix(ink, "#FFFFFF", .915)
    dark = mix(ink, "#121629", .34)
    sz = round(heading*3.35)
    left = 432 if style == "feature" else 234
    avail = 1145-left
    lines = wrap(title, sz, avail, 2)
    if len(lines) > 2 or any(width(s)*(sz+2)>avail+2 for s in lines):
        return None
    if len(lines) == 2 and (len(lines[-1]) <= 2 or lines[1][0] in "，。！？：；、）"):
        return None
    if style == "feature":
        art = landscape(subject, ink, accent, index % 3)
        base = f'<rect width="1200" height="244" fill="url(#mist)"/>{art}'
        x = left + avail//2
        align = "middle"
    elif style == "guide":
        base = f'''<path fill="{ink}" d="M0 20H1200V224H0Z"/><path d="M180 20V224" stroke="#FFF" stroke-opacity=".55" stroke-dasharray="10 10" stroke-width="4"/>
        <text x="90" y="150" text-anchor="middle" font-family="Georgia,serif" font-size="86" fill="#FFF5D9">{index:02d}</text>'''
        dark = "#FFFFFF"
        x,align = left,"start"
    elif subject == "film":
        base=('<g transform="translate(-4 70) scale(.46)">'+photographic_plate(ink,accent,index%3)+'</g>'
              +f'<path d="M218 234H1200" stroke="{ink}" opacity=".32" stroke-width="4"/>')
        x,align = left,"start"
    else:
        base = f'''<path fill="{pale}" d="M0 0H172V244H0Z"/><circle cx="86" cy="122" r="52" fill="{ink}"/>
        <path d="M120 72A52 52 0 0 0 124 171A55 55 0 0 0 120 72" fill="#FFD794"/>
        <path d="M204 241H1200" stroke="{ink}" opacity=".3" stroke-width="4"/>'''
        x,align = left,"start"
    ty = 122 + sz*.35 - (len(lines)-1)*sz*.62
    words = "".join(f'<text x="{x}" y="{round(ty+sz*1.24*n)}" font-size="{sz}" letter-spacing="2" font-weight="650" text-anchor="{align}" fill="{dark}">{escape(line)}</text>' for n,line in enumerate(lines))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="244" viewBox="0 0 1200 244" font-family="PingFang SC,Hiragino Sans GB,Microsoft YaHei,Noto Sans CJK SC,sans-serif">
    <defs><linearGradient id="mist"><stop stop-color="{mix(ink,'#FFFFFF',.72)}"/><stop offset="1" stop-color="{pale}"/></linearGradient>
    <linearGradient id="dusk" x2=".45" y2="1"><stop stop-color="{ink}"/><stop offset=".6" stop-color="{mix(ink,'#C3AAE7',.55)}"/><stop offset="1" stop-color="#FDB77C"/></linearGradient></defs>
    {base}{words}</svg>'''


def bands(plan, facts, notices):
    p = plan["reader"]
    if p["titles"] == "text" or (p["titles"] == "auto" and plan["edition"] != "feature"):
        return {}
    subject = facts["name"] + facts["account"]
    motif = ("sky" if re.search("望远镜|观星|天文|月亮|星空|观月", subject)
             else "film" if re.search("旧照|摄影|相册|胶片|影像|底片|影展|暗房|相机",subject)
             else "paper" if re.search("心理|创作|读书|文学|画|笔|展|拓印|纸", subject) else "city")
    protected = [facts.get(k) for k in ("name","date","place","signup")] + list(facts.get("required", []))
    jobs = []
    for b in plan["blocks"]:
        s = plain(b)
        if (b["type"] != "section" or len(s)>22 or len(jobs)>=8 or
                any(value and value in s for value in protected) or
                re.search(r"\d{1,2}[:：]\d\d|[0-9](?:月|日|人|名)|截止至|https?://", s)):
            continue
        # A direction or registration section gets the bridge even when moved.
        phase = 3 if motif == "sky" and re.search("地点|活动信息|报名|怎么参加|到场",s) else b["section"]
        svg = strip(s,phase if plan["edition"] == "feature" else b["section"],motif,
                    plan["palette"],p["heading"],plan["edition"])
        if svg:
            jobs.append((b,svg))
    if not jobs:
        return {}
    with tempfile.TemporaryDirectory() as temp:
        paths = [Path(temp)/f"strip{i}.svg" for i in range(len(jobs))]
        for path,(_,svg) in zip(paths,jobs):
            path.write_text(svg, encoding="utf8")
        try:
            subprocess.run(["node", str(Path(__file__).with_name("render.cjs")), *map(str,paths)],
                           check=True, capture_output=True, timeout=20)
            images = [path.with_suffix(".png").read_bytes() for path in paths]
            if not all(img.startswith(b"\x89PNG") for img in images):
                raise ValueError()
        except (OSError, subprocess.SubprocessError, ValueError):
            if notices is not None:
                notices.append("插画题签暂不可用，已保留可编辑的小标题。")
            return {}
    result = {}
    for (b,_),raw in zip(jobs,images):
        key = f"band{b['section']:02}"
        b.update(asset=key, band=True, alt=plain(b))
        plan["assets"][key] = dict(path=f"素材/题签-{key[4:]}.png", mime="image/png",
                                  bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        result[key] = raw
    return result
