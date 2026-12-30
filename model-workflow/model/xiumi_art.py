"""Small graphic components that travel as inline Word pictures. No body text is drawn."""
from html import escape
from pathlib import Path
import subprocess
import tempfile
import unicodedata


# Each set is drawn at 1200px for a 268–378px reading column. Keep a white
# canvas outside the artwork; transparent PNGs can turn dark after import.
COLORS = {
    "post":  ("#203F78", "#C65434", "#E7F1FD"),
    "leaf":  ("#135441", "#C45A26", "#EAF3E4"),
    "press": ("#302FA2", "#DE3C20", "#FFF19B"),
    "film":  ("#2D2834", "#AB3D26", "#FAE9D0"),
    "orbit": ("#191F4E", "#6452A5", "#EEEBFA"),
    "brew":  ("#553B2D", "#AD5A2F", "#F7EDDC"),
    "joint": ("#1C4755", "#B64F2B", "#E4EEEA"),
    "track": ("#0E514A", "#C84918", "#E0F2C4"),
}
SANS = "PingFang SC,Hiragino Sans GB,Microsoft YaHei,Noto Sans CJK SC,sans-serif"
SERIF = "Songti SC,STSong,SimSun,Noto Serif CJK SC," + SANS


def canvas(height, content, top=0, bottom=0):
    h = top + height + bottom
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{h}" viewBox="0 0 1200 {h}">'
            f'<rect width="1200" height="{h}" fill="#fff"/>'
            f'<g transform="translate(0 {top})">{content}</g></svg>')


def plane(x, y, scale=1):
    return f'''<g transform="translate({x} {y}) scale({scale}) rotate(-9)" stroke="#254477" stroke-width="4" stroke-linejoin="round">
    <path fill="#fff" d="M-79 -15L78 -53 11 57 -16 22 -42 40 -37 4Z"/>
    <path fill="#E1EBFE" d="M-37 4L78 -53 -16 22 -42 40Z"/>
    <path fill="#5289D1" d="M-42 40L-26 12 78 -53 -16 22Z"/>
    <path d="M-26 12L11 57 78 -53Z" fill="#fdf7ee"/>
    <path d="M-57 -37L-33 -42M-71 -50L-51 -54" stroke="#DA6841" stroke-linecap="round"/></g>'''


def mail(index,mid,closing):
    if not closing and index%3==0:
        return plane(98,mid-4,.92)
    if closing or index%3==2:
        shape=('<rect x="-60" y="-37" width="120" height="78" rx="6" fill="#FEFBEB"/>'
               '<path d="M-57 39L-6 -5H5L58 39" fill="#C7DDF6"/>'
               '<path d="M-57 -35L0 11L57 -35" fill="#FFFEF5"/><circle r="12" cy="8" fill="#EF8153"/>')
    else:
        shape=('<rect x="-41" y="-46" width="83" height="96" fill="#FFFEF4" rx="5"/>'
               '<path d="M-25 -23H23M-25 -5H12M-25 13H-1M-25 31H2"/>'
               '<path d="M6 38L9 14L46 -33L64 -19L27 28Z" fill="#FF9E68"/>'
               '<path d="M9 14L27 28M39 -22L55 -10M8 28L14 33"/>')
    return (f'<g transform="translate(96 {mid-2}) rotate(-8)" stroke="#224477" stroke-width="4" '
            f'stroke-linecap="round" stroke-linejoin="round">{shape}</g>')


def cinema(index,mid,closing):
    if closing or index%3==2:
        # Tear-off ticket. Keep this non-interactive on the printed page.
        shape=('<g transform="rotate(-12)"><path d="M-58 -34H58V-12Q36 0 58 12V34H-58V12Q-36 0 -58 -12Z" fill="#F7AF72"/>'
               '<path d="M18 -33V34" stroke="#302434" stroke-width="4" stroke-dasharray="5 4"/>'
               +star(-14,0,22,"#332635")+'</g>')
    elif index%3==1:
        shape='<g stroke="#FDA875" stroke-width="10" stroke-linecap="round">'
        for i,h in enumerate((9,22,14,37,23,15,28,8)):
            shape+=f'<path d="M{-56+i*16} {-h}V{h}"/>'
        shape+='</g>'
    else:
        shape=('<circle r="48" fill="#FFA776"/><circle r="6" fill="#322835"/>'
               '<path d="M0 46Q37 37 70 46" stroke="#FFA776" stroke-width="5" fill="none"/>')
        shape+=''.join(f'<circle transform="rotate({i*72})" cy="-28" r="11.5" fill="#322835"/>' for i in range(5))
    return f'<g transform="translate(1096 {mid})">{shape}</g>'


def branch(x, y, scale=1, mirror=False):
    """A bent stem, leaves in two planes and a small cluster of seeds."""
    return f'''<g transform="translate({x} {y}) scale({-scale if mirror else scale} {scale})">
    <path d="M0 51Q41 -5 135 -42" stroke="#376956" fill="none" stroke-width="4"/>
    <path fill="#326D4A" d="M23 25Q-4 -19 34 -57Q52 -12 23 25 M62 -4Q66 -53 108 -76Q106 -31 62 -4"/>
    <path fill="#7B9946" d="M30 20Q75 -5 99 24Q48 43 30 20 M79 -14Q124 -31 154 -4 Q104 14 79 -14"/>
    <path fill="#14543E" d="M96 -26Q128 -63 171 -57Q150 -23 96 -26"/>
    <path d="M21 22L32 -35 M61 -3L91 -48 M33 18L82 21" stroke="#F6F5C3" stroke-width="2.5" fill="none"/>
    <g fill="#DF723B"><circle cx="7" cy="-35" r="8"/><circle cx="1" cy="-55" r="7"/><circle cx="18" cy="-62" r="6"/></g></g>'''


def star(x, y, radius, color):
    return f'<path transform="translate({x} {y}) scale({radius/20})" d="M0 -20Q2 -2 20 0Q2 2 0 20Q-2 2 -20 0Q-2 -2 0 -20" fill="{color}"/>'


def sky(index,height):
    return "".join(star(x, (21 if (x+index)%2 else height-19), r, "#B6D5FE" if x%2 else "#FBD293")
                   for x,r in [(141,6),(218,7),(307,5),(430,6),(545,7),
                               (692,4),(781,9),(893,10),(1007,5),(1110,9),(1168,8)])


def perforation(y, n=25, color="#FFFFFF"):
    return ''.join(f'<rect x="{18+47*i}" y="{y}" width="27" height="14" rx="3.5" fill="{color}"/>'
                   for i in range(n))


def heading_lines(s, limit, requested):
    """Wrap at most once. Avoid stranded punctuation and over-tight condensed type."""
    def width(line):
        return sum(0.7 if ch.isascii() and ch.islower() and ch not in "mw" else 1.0 for ch in line)
    size = round(requested * 1200 / 338)
    for fs in range(size, min(size,max(53, size - 6)) - 1, -1):
        if width(s) * (fs + 3) <= limit:
            return [s], fs
    breaks = []
    for i in range(3, len(s)-2):
        if (s[i] in '，。：！；、？…」》”’）,.!? ' or s[i-1] in '《「（“‘ '
                or (s[i].isascii() and s[i-1].isascii())):
            continue
        a, b = s[:i], s[i:]
        if max(width(a),width(b)) * (size + 3) <= limit:
            cost = abs(width(a)-width(b)) - (5 if s[i-1] in "，。？！：、" else 0)
            breaks.append((cost, [a,b]))
    return (min(breaks)[1], size) if breaks else ([], size)


def bean(x,y,angle=30):
    return (f'<g transform="translate({x} {y}) rotate({angle})">'
            '<ellipse rx="15" ry="22" fill="#89522F"/>'
            '<path d="M0 -22C-14 -10 14 6 0 22" fill="none" stroke="#F9E8C9" stroke-width="3"/></g>')


def brewer(index,mid):
    g=f'<g transform="translate(98 {mid})" stroke-linecap="round" stroke-linejoin="round">'
    if index%2:
        g+=('<path d="M-39 -44H39L10 1H-10Z" fill="#CB8452" stroke="#693D2B" stroke-width="5"/>'
            '<path d="M-17 2L-35 39Q-38 49 -22 49H22Q38 49 35 39L17 2Z" fill="#FFFDF6" stroke="#693D2B" stroke-width="5"/>'
            '<path d="M-22 27H22L28 41H-28Z" fill="#63351D"/><path d="M-35 0H35" stroke="#693D2B" stroke-width="6"/>')
    else:
        g+=('<ellipse cy="40" rx="61" ry="7" fill="#D4AD7A"/>'
            '<path d="M34 -12C80 -31 69 19 34 18" fill="none" stroke="#713E25" stroke-width="7"/>'
            '<path d="M-45 -19H41Q38 35 9 37H-12Q-42 33 -45 -19Z" fill="#B96339"/>'
            '<path d="M-12 -34Q-23 -43 -11 -56M5 -34Q-6 -45 6 -56" stroke="#754124" stroke-width="5" fill="none"/>')
    return g+'</g>'


def joint(y):
    return (f'<g transform="translate(78 {y})" stroke="#224754" stroke-width="3" stroke-linejoin="round">'
            '<path fill="#D8EAEB" d="M-62 -5L-28 -23L-6 -12L17 -25L50 -7L-4 22Z"/>'
            '<path fill="#275A66" d="M-62 -5L-4 22V56L-62 27Z"/>'
            '<path fill="#42818A" d="M-4 22L50 -7V26L-4 56Z"/>'
            '<path fill="#F6AC63" d="M-44 -45L-11 -61L48 -34L14 -17Z"/>'
            '<path fill="#C55327" d="M-44 -45L14 -17V-1L-4 -9V8L-25 -2V-19L-44 -28Z"/>'
            '<path fill="#E58243" d="M14 -17L48 -34V-19L14 -1Z"/></g>')


def lanes(y,ink,accent):
    return ''.join(f'<path d="M124 {y+d}H66a{d} {d} 0 0 1 0 -{2*d}h58" '
                   f'stroke="{c}" stroke-width="9" stroke-linecap="round" fill="none"/>'
                   for d,c in ((48,ink),(30,accent),(12,ink)))


def heading(style, title, index, profile, *, first=False, after_art=False):
    if not title or len(title)>24 or any(unicodedata.category(c).startswith("C") for c in title):
        return None
    ink, accent, pale = COLORS[style]
    limit = {"post":938,"leaf":904,"film":892,"press":966,"orbit":884,"brew":842,"joint":879,"track":852}[style]
    rows, fs = heading_lines(title, limit, profile["heading"])
    if not rows:
        return None
    step = round(fs * 1.33)
    h = max(int(1.9 * fs), 134) + (len(rows)-1)*step
    mid = h//2
    font = SERIF if style=="leaf" else SANS
    color, anchor, tx, weight = ink, "middle", 600, 650
    closing=title in ("原报名说明","如何参加","报名方式","参加办法","参与方式")
    if style=="brew":
        font=SERIF
        art=(f'<rect x="10" y="4" width="1180" height="{h-8}" rx="{min(mid,74)}" fill="{pale}"/>'
             +brewer(index,mid)+bean(1087,mid-9,38)+bean(1121,mid+11,-27)+
             f'<path d="M187 {h-8}H1013" stroke="#C79D6C" stroke-width="3"/>')
    elif style=="joint":
        tx,anchor = 184,"start"
        art=(joint(mid)+
             f'<path d="M178 {h-5}H1178M1156 9V{h}" fill="none" stroke="#406B70" stroke-width="3"/>'
             +''.join(f'<path d="M{x} {h-6}v-{15 if x%50==0 else 7}" stroke="#57818A" stroke-width="3"/>' for x in range(900,1151,25))+
             f'<path d="M1101 12H1136V47" fill="none" stroke="{accent}" stroke-width="9"/>')
    elif style=="track":
        tx,anchor = 211,"start"
        weight=700
        art=(f'<path d="M60 6H1124L{1124-mid//2} {h-6}H60Z" fill="{pale}"/>'
             +lanes(mid,ink,accent)+
             ''.join(f'<path d="M{x} 6h19l-{mid//2} {h-12}h-19Z" fill="{c}"/>' for x,c in ((1142,ink),(1175,accent))))
    elif style=="post":
        tx,anchor = 217,"start"
        art = (f'<path d="M12 {h-24} C78 {h+5},54 {mid+8},115 {mid+22}" fill="none" '
               f'stroke="#5D8BB8" stroke-dasharray="9 8" stroke-width="4"/>'
               f'<circle cx="95" cy="{mid-3}" r="56" fill="{pale}"/>'
               + mail(index,mid,closing) +
               f'<path d="M218 {h-8}Q590 {h-17} 1180 {h-10}" fill="none" stroke="#A2C1EC" stroke-width="3"/>'
               f'<path d="M218 {h-7}l{min(282,len(rows[-1])*26)} -4" stroke="#EF8153" stroke-width="9" stroke-linecap="round"/>')
    elif style=="leaf":
        art = (f'<path fill="{pale}" d="M33 24Q320 0 602 9T1172 18L1183 {h-32}Q950 {h+2} 568 {h-7}T12 {h-16}Z"/>'
               +branch(9,mid+3,.74)+branch(1191,mid+3,.74,True))
        if index%2 and not closing:
            art=(f'<path d="M154 {h-18}Q538 {h+1} 1046 {h-18}" stroke="#85AB7E" stroke-width="5" fill="none"/>'
                 +branch(18,mid+16,.57)+branch(1182,mid+16,.57,True))
        weight = 700
    elif style=="press":
        # The staggered shadow and cut corner make a recognisable print tab.
        tx,anchor = 74,"start"
        h+=18
        art=(f'<path d="M29 21H1182V{h-5}H29Z" fill="{ink}"/>'
             f'<path d="M6 0H1098L1158 61V{h-23}H6Z" fill="#FFEA6B"/>'
             f'<path fill="{accent}" d="M1098 0L1158 61H1098Z"/>'
             f'<g stroke="{ink}" stroke-width="6"><path d="M1055 {h-49}l32 -33M1080 {h-49}l32 -33M1105 {h-49}l32 -33"/></g>')
        weight=800
    elif style=="film":
        h+=42
        mid=h//2
        tx,anchor,color=68,"start","#FFEFCE"
        art=(f'<rect width="1200" height="{h}" rx="7" fill="{ink}"/>'
             +perforation(9)+perforation(h-23)+
             f'<path d="M994 32V{h-32}" stroke="#E8B797" stroke-width="4" stroke-dasharray="9 7"/>'+
             cinema(index,mid,closing))
    else:
        color="#FFF9EF"
        h+=32
        mid=h//2
        tx,anchor=201,"start"
        planet=(f'<g transform="translate(104 {mid}) rotate(-28)"><circle r="46" fill="#FFCA74"/>'
                '<ellipse rx="82" ry="17" fill="none" stroke="#CBBFFF" stroke-width="5"/>'
                '<path d="M-45 -4A46 46 0 0 1 45 -4Z" fill="#FFCA74"/></g>')
        if index%2:
            planet=(f'<g transform="translate(95 {mid})"><circle r="48" fill="#FFE39E"/>'
                    f'<circle cx="25" cy="-17" r="47" fill="{ink}"/></g>'+star(125,mid-18,23,"#D2C1FF"))
        art=(f'<rect width="1200" height="{h}" rx="{mid}" fill="{ink}"/>'+sky(index,h)+
             planet+star(1138,mid-12,17,"#FAEDB7"))
    if profile["font"]=="sans": font=SANS
    if profile["font"]=="serif": font=SERIF
    y=mid+round(.34*fs)-round((len(rows)-1)*step/2)
    words="".join(f'<text x="{tx}" y="{y+n*step}" text-anchor="{anchor}" font-family="{font}" '
                  f'font-size="{fs}" font-weight="{weight}" letter-spacing="2" fill="{color}">{escape(row)}</text>'
                  for n,row in enumerate(rows))
    gap=round(min(24,profile["gap"])*1200/338)
    return canvas(h, art+words, 4 if first or after_art else 19+gap, 4 if first else 9+gap//3)


def rail(style, role, profile):
    """Real ink borders around editable facts, not a cropped picture of them."""
    ink, accent, pale = COLORS[style]
    gap = round(min(24, profile['gap']) * 1200 / 338)
    if role in ("end","pause"):
        if style=="brew":
            art=bean(555,34)+bean(600,34,-30)+bean(645,34)
        elif style=="joint":
            art=('<path d="M150 35H535V16H570V35H1050" fill="none" stroke="#37666A" stroke-width="5"/>'
                 '<path d="M625 35H666V56H625Z" fill="#B64F2B"/>')
        elif style=="track":
            art=''.join(f'<path d="M{x} 13h32l-22 44h-32Z" fill="{c}"/>' for x,c in zip((542,594,646),(ink,accent,ink)))
        elif style=="post":
            art = ('<path d="M130 38Q335 80 427 33 Q479 -2 476 38Q476 80 422 56T560 41M684 31Q869 -4 1070 42" fill="none" stroke="#5580B2" stroke-dasharray="9 9" stroke-width="4"/>'
                   + plane(612,36,.55))
        elif style=="leaf":
            art=branch(480,49,.53)+branch(720,49,.53,True)+f'<circle fill="{accent}" cx="600" cy="37" r="11"/>'
        elif style=="press":
            art=f'<path d="M10 30H515V38H10Z M685 30H1190V38H685Z" fill="{ink}"/>'
            art+="".join(f'<path fill="{c}" d="M{x} 52l26 -40h22l-26 40z"/>' for x,c in zip((538,580,622),(accent,ink,accent)))
        elif style=="film":
            art=f'<g transform="translate(431 3)"><rect width="338" height="62" rx="4" fill="{ink}"/>'+perforation(6,7)+perforation(42,7)+'</g>'
        else:
            art=f'<path d="M18 34H482M718 34H1182" stroke="#ACB6E6" stroke-width="3"/>'
            art+=star(535,38,13,accent)+star(600,34,31,ink)+star(665,38,13,accent)
        return canvas(70,art,gap//2,0)
    top = role=="top"
    if style=="brew":
        art=(f'<path d="M32 58V20H536M664 20H1168V58" stroke="{ink}" fill="none" stroke-width="4" stroke-linecap="round"/>'
             +bean(580,29,37)+bean(620,29,-30))
    elif style=="joint":
        art=(f'<path d="M18 64V18H518V44H566V18H1182V64" stroke="{ink}" fill="none" stroke-width="5"/>'
             f'<path d="M627 18H673V44H627Z" fill="{accent}"/>')
    elif style=="track":
        art=(f'<path d="M8 62Q8 10 68 10H1117" fill="none" stroke="{ink}" stroke-width="8"/>'
             f'<path d="M28 62Q28 30 68 30H1055" fill="none" stroke="{accent}" stroke-width="7"/>'
             +''.join(f'<path d="M{x} 3h17l-16 39h17Z" fill="{ink}"/>' for x in (1149,1181)))
    elif style=="post":
        art=''.join(f'<path fill="{(ink if i%2 else accent)}" d="M{25+i*48} 28l13 -18h26l-13 18Z"/>' for i in range(24))
        art+=f'<path stroke="{ink}" stroke-width="3" fill="none" d="M5 62V4H1195V62"/>'
    elif style=="leaf":
        art=f'<path fill="none" stroke="{ink}" stroke-width="4" d="M14 65Q14 24 50 24H514M686 24H1150Q1186 24 1186 65"/>'
        art+=branch(527,41,.45)+branch(673,41,.45,True)
    elif style=="press":
        art=f'<path d="M6 65V8H1194V65H1183V23H17V65Z" fill="{ink}"/><path d="M10 8H258V25H10Z" fill="{accent}"/>'
        art+=f'<path d="M19 26H258L232 49H19Z" fill="{pale}"/>'
    elif style=="film":
        art=f'<path d="M6 65V2H1194V65H1188V34H12V65Z" fill="{ink}"/>'+perforation(10,25,pale)
    else:
        art=f'<path d="M6 64Q6 32 48 32H519M681 32H1152Q1194 32 1194 64" stroke="{accent}" stroke-width="4" fill="none"/>'
        art+=star(548,32,13,ink)+star(600,32,30,accent)+star(652,32,13,ink)
    if not top:
        art='<g transform="rotate(180 600 34)">'+art+'</g>'
    return canvas(68,art,gap//2 if top else 0,0 if top else gap//2)


def rasterize(jobs):
    """Batch-render bounded local vectors once, never keep a half-drawn set."""
    if not jobs:
        return {}
    with tempfile.TemporaryDirectory() as tmp:
        paths = [Path(tmp)/f"mark{i}.svg" for i in range(len(jobs))]
        for path, markup in zip(paths,jobs.values()):
            path.write_text(markup,encoding="utf8")
        subprocess.run(["node",str(Path(__file__).with_name("render.cjs")),*map(str,paths)],
                       timeout=24,check=True,capture_output=True)
        result={key:path.with_suffix(".png").read_bytes() for key,path in zip(jobs,paths)}
        if any(not png.startswith(b"\x89PNG\r\n\x1a\n") or len(png)>900_000 for png in result.values()):
            raise ValueError("题签图片异常")
        return result
