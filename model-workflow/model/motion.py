from html import escape
import re

MODES = {
    'sunpath': ('拆开来信', '#743e2c','#ffebd3','#e87544'),
    'labday': ('点击探测点', '#adf8ef','#102845','#48e0cd'),
    'leaflet': ('翻阅折页', '#185954','#ddf1e8','#389985'),
    'beat': ('切换曲目', '#fff0d6','#351956','#ff709b'),
    'recruit': ('打卡阅读', '#23325a','#fff1ab','#e76437'),
    'memory': ('切换底片', '#fff3db','#352f2c','#ecb869'),
}


def scene(key, hero):
    sun = '<circle class="float" cx="250" cy="51" r="30" fill="#ffa344"/>'
    if key == 'sunpath':
        return sun + """<path fill="#f4b788" d="M0 81Q80 29 180 83T360 45V145H0Z"/>
        <path fill="#bd6647" d="M0 60Q110 130 217 88T360 79V145H0Z"/>
        <path d="M88 150C320 110 66 102 230 80Q166 102 226 115T173 150" fill="#fff3d7"/>
        <g class="float" transform="rotate(-12 105 54)"><rect x="61" y="27" width="88" height="57" rx="5" fill="white"/>
        <path d="M62 30L105 60 148 30" fill="#fff4df" stroke="#e99972" stroke-width="2"/><circle cx="105" cy="57" r="8"/></g>"""
    if key == 'labday':
        return ''.join(f'<circle cx="180" cy="72" r="{r}" fill="none" stroke="currentColor" opacity=".4"/>' for r in (23,46,69,104,145)) + """
        <path stroke="currentColor" opacity=".45" d="M0 72H360M180 0V144"/>
        <g class="spin"><path d="M180 72L249 72A69 69 0 0 0 222 17Z" opacity=".28"/><path d="M180 72H249" stroke="currentColor" stroke-width="2"/></g>
        <g class="pulse"><circle cx="135" cy="51" r="5"/><circle cx="211" cy="103" r="4"/><circle cx="273" cy="32" r="3"/></g>"""
    if key == 'leaflet':
        return sun + """<path fill="#91cabb" d="M0 91L84 26 164 86 221 49 360 91Z"/>
        <path d="M0 34L127 94 300 46 360 83V144H0Z" opacity=".55"/>
        <path fill="#24746d" d="M0 84H360V144H0Z"/>
        <path class="float" stroke="#ace7ce" stroke-width="2" d="M18 109h85M233 120h80M36 130h108M278 99h70"/>
        <g class="float" fill="#fff9df"><path d="M133 94H227L210 108H150ZM179 91V24L139 91Z"/><path fill="#fba365" d="M184 41V91H213Z"/></g>"""
    if key == 'beat':
        bars = ''.join(f'<rect class="eq" x="{x}" y="29" width="6" height="86" rx="3" style="animation-delay:-{x%13/10}s"/>' for x in range(10,355,11))
        return bars + """<g class="spin"><circle cx="180" cy="72" r="67" fill="#171024"/>
        <circle cx="180" cy="72" r="48" fill="none" stroke="#765580" stroke-width="20" stroke-dasharray="35 116"/>
        <circle cx="180" cy="72" r="25" fill="#ffbd65"/><circle cx="180" cy="72" r="6" fill="#171024"/></g>"""
    if key == 'recruit':
        return """<path fill="#293962" d="M-10 122L370 12V145H-10Z"/>
        <g class="float"><path d="M96 52L222 13V114L96 76Z"/><path fill="#fffdf1" d="M112 48L140 39V91L112 82Z"/>
        <path fill="#293962" d="M111 79L143 86 152 126H125Z"/><ellipse cx="221" cy="64" rx="19" ry="51"/></g>
        <path class="pulse" stroke="#ff923a" stroke-width="8" d="M251 42L285 15M256 61L307 52M251 80L284 99"/>"""
    frame = f'<image href="{hero}" width="192" height="104" x="84" y="20" preserveAspectRatio="xMidYMid slice"/>' if hero else sun+'<path d="M0 120L90 33 166 105 230 76 360 120Z"/>'
    return frame + '<path class="roll" d="M0 9H360M0 135H360" stroke="#fff2ca" stroke-width="7" stroke-dasharray="10 10"/>'

CSS = """
.mx{margin:18px auto 26px;border-radius:18px;overflow:hidden;line-height:1.65;text-align:left;letter-spacing:0;font-size:15px}
.mx header strong,.mx output,.mx output b{color:var(--fg)!important}.mx header,.mx main{padding:12px 16px}.mx header{display:flex;justify-content:space-between;align-items:center;font-size:13px}
.mx svg{display:block;width:100%;color:var(--pop);fill:currentColor}
.mx label{cursor:pointer}.mx input{accent-color:var(--pop);vertical-align:middle}
.mx main>input[type=radio]{position:absolute;opacity:0;width:1px}
.mx main>label{display:inline-block;padding:4px 12px;border:1px solid;border-radius:24px;margin:3px}
.mx main>input:checked+label{background:var(--fg);color:var(--bg)}
.mx main>input:focus-visible+label{outline:3px solid var(--pop)}
.mx output{display:none;padding:13px 4px 5px;animation:openpage .55s ease-out;transform-origin:left}
.mx output b{display:block;margin-bottom:6px}
.mx .tick{display:block;border:0;border-radius:0;border-bottom:1px dashed;padding:9px 0}
.mx .tick:has(:checked){text-decoration:line-through;opacity:.7}
.mx .spin,.mx .eq{transform-origin:180px 72px;animation:spin 6s linear infinite}
.mx .eq{animation:beat .85s ease-in-out infinite alternate}
.mx .float{animation:bob 3s ease-in-out infinite alternate}
.mx .pulse{animation:blink 1.8s infinite alternate}
.mx .roll{animation:roll 1.4s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}@keyframes beat{to{transform:scaleY(.13)}}
@keyframes bob{to{translate:4px -9px}}@keyframes blink{to{opacity:.28}}
@keyframes roll{to{stroke-dashoffset:-20}}@keyframes openpage{from{opacity:.1;transform:perspective(500px) rotateY(-42deg)}}
.mx:has(header input:checked) *{animation:none!important}
@media(prefers-reduced-motion:reduce){.mx *{animation:none!important}}
@media print{.mx{display:none}}
""" + ''.join(f'.mx #leaf{i}:checked~.page{i}{{display:block}}' for i in range(3))


def enhance(page, plan, images, key):
    if key not in MODES:
        return page
    hint, fg, bg, pop = MODES[key]
    groups = []
    for block in plan["blocks"]:
        value = ''.join(r['text'] for r in block.get('runs', [])).strip()
        if not value:
            continue
        if block['type'] == 'section':
            groups.append([value, ''])
        elif block['type'] == 'paragraph':
            if not groups or groups[-1][1]:
                groups.append(['', value])
            else:
                groups[-1][1] = value
    groups = groups[:3] or [[plan['title'], '']]
    if len(groups) == 1 and key not in ('sunpath', 'recruit'):
        groups.insert(0, [plan['title'], ''])
    controls = panels = ''
    for i, (title, body) in enumerate(groups):
        text = escape((title or body)[:60])
        excerpt = escape(body[:95] + ('…' if len(body)>95 else ''))
        if key == 'recruit':
            controls += f'<label class="tick"><input type="checkbox"> {text}</label>'
        elif key == 'sunpath':
            controls += f'<details><summary style="cursor:pointer;padding:8px">第 {i+1} 封信 · 点击展开</summary><div style="animation:openpage .5s">{escape(title)} {excerpt}</div></details>'
        else:
            prefix = dict(labday='● ', beat='▶ ', leaflet='页 ', memory='▣ ')[key]
            checked = 'checked' if not i else ''
            controls += f'<input type="radio" name="leaf" id="leaf{i}" {checked}><label for="leaf{i}">{prefix}0{i+1}</label>'
            panels += f'<output class="page{i}"><b>{escape(title)}</b>{excerpt}</output>'
    hero = (images or {}).get('hero','')
    graphic = scene(key, escape(hero, quote=True) if isinstance(hero,str) and hero.startswith('data:image/') else '')
    widget = f"""<aside class="mx" style="--fg:{fg};--bg:{bg};--pop:{pop};background:{bg};color:{fg}">
    <header><strong>{hint} · 内容摘选</strong><label><input type="checkbox"> 静止</label></header>
    <svg viewBox="0 0 360 144" aria-hidden="true">{graphic}</svg>
    <main>{controls}{panels}</main></aside>"""
    page = page.replace('</head>', '<style>'+CSS+'</style></head>', 1)
    anchor = re.search(r'</h1>', page) or re.search(r'<article[^>]*>', page)
    return page[:anchor.end()] + widget + page[anchor.end():] if anchor else page
