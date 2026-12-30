"""Composable article extras. Script is fixed and pinned by CSP, copy stays in text nodes."""
import base64
import hashlib
import io
import re
import zipfile
from html import escape
from pathlib import Path

LABELS = dict(flip='翻面卡片', scratch='刮开惊喜', album='横滑相册', accordion='折叠阅读', story='滚动叙事', lucky='扭蛋抽签')


def selection(value):
    return list(dict.fromkeys(k for k in value if isinstance(k, str) and k in LABELS)) if isinstance(value, list) else []


def extracts(plan):
    values = []
    for b in plan['blocks']:
        if b['type'] not in ('paragraph','fact'):
            continue
        s = ''.join(r['text'] for r in b.get('runs', [])).strip()
        if s:
            values.append((b.get('label','')+' '+s).strip())
    return list(dict.fromkeys(values or [plan['title']]))


CSS = """
.xc{margin:24px 0;padding:18px;border-radius:20px;background:var(--paper);color:var(--ink);line-height:1.7;font:15px/1.7 sans-serif;text-align:left;letter-spacing:0}
.xc button,.xc summary{cursor:pointer;color:inherit;font:inherit}
.xc button{background:white;border:0;padding:8px 14px;border-radius:18px}
.xc h4{font:600 17px/1.6 sans-serif;margin:0 0 14px;color:inherit}
.xc .tile,.xc details{background:#ffffffcb;border-radius:14px;padding:14px;margin:8px 0}
.xc .tile{min-height:106px;display:grid;align-content:center;position:relative;overflow:hidden}
.xc .flip{width:100%;min-height:135px;border:2px dashed var(--ink);font-weight:bold}
.xc .flip::before{content:'✦';display:block;font-size:30px}
.xc canvas{position:absolute;inset:0;width:100%;height:100%;touch-action:none}
.xc .strip{display:flex;gap:10px;overflow-x:auto;scroll-snap-type:x mandatory}
.xc figure{margin:0;flex:0 0 84%;scroll-snap-align:start;background:white;padding:8px;border-radius:12px}
.xc figure img{display:block;width:100%;aspect-ratio:1.5;object-fit:contain;border-radius:8px}
.xc figcaption{padding:8px;color:var(--ink);font-size:14px}
.xc .scene{border-left:2px solid var(--ink);padding:18px 14px;margin:18px 0;background:linear-gradient(90deg,#fff,transparent)}
.xc .globe{margin:10px auto;width:118px;height:118px;border-radius:50%;background:radial-gradient(circle at 25% 24%,white 4%,transparent 6%),linear-gradient(#ffffffb0,#ffffff33);border:4px solid white;box-shadow:0 8px 0 var(--ink);display:grid;grid-template-columns:repeat(3,1fr);place-content:center;padding:12px;gap:3px}
.xc .globe i{height:27px;border-radius:50%;background:linear-gradient(150deg,#f97 50%,white 51%);box-shadow:0 2px 3px #0002}
.xc .globe i:nth-child(even){background:linear-gradient(45deg,#59bdb9 50%,white 51%)}
.xc.lucky{text-align:center}
@supports(animation-timeline:view()){
@media(prefers-reduced-motion:no-preference){.xc .scene{animation:chapter linear both;animation-timeline:view();animation-range:entry 0% entry 95%}}}
@keyframes chapter{from{opacity:.4;transform:translateY(22px)}}
@media print{.xc{display:none}}
"""
JS = """
const find=s=>document.querySelector('.xc '+s)
const motion=()=>!matchMedia('(prefers-reduced-motion: reduce)').matches&&!document.querySelector('.mx header input:checked')
const flip=find('.flip')
if(flip)flip.onclick=()=>{
 const back=flip.getAttribute('aria-pressed')!=='true'
 flip.setAttribute('aria-pressed',back)
 flip.textContent=back?flip.dataset.copy:'点一下，翻到背面'
 if(motion())flip.animate([{transform:'rotateY(90deg)'},{transform:'rotateY(0deg)'}],360)
}
const c=find('canvas')
if(c){
 const g=c.getContext('2d')
 g.fillStyle='#466560';g.fillRect(0,0,600,240)
 g.fillStyle='#ffe0a6';g.textAlign='center';g.font='bold 32px sans-serif'
 g.fillText('✦   在这里轻轻刮开   ✦',300,132)
 g.globalCompositeOperation='destination-out'
 const clear=()=>c.hidden=true
 find('.reveal').onclick=clear
 function erase(e){
  const r=c.getBoundingClientRect()
  if(!r.width)return
  g.beginPath();g.arc((e.clientX-r.left)*600/r.width,(e.clientY-r.top)*240/r.height,41,0,7);g.fill()
 }
 c.onpointerdown=e=>{c.setPointerCapture(e.pointerId);erase(e)}
 c.onpointermove=e=>{if(c.hasPointerCapture(e.pointerId))erase(e)}
 c.onpointerup=()=>{
  const pix=g.getImageData(0,0,600,240).data
  let n=0
  for(let i=3;i<pix.length;i+=76)if(!pix[i])n++
  if(n>3000)clear()
 }
}
const strip=find('.strip')
if(strip)for(const btn of document.querySelectorAll('.xc [data-dir]'))btn.onclick=()=>strip.scrollBy({left:btn.dataset.dir*(strip.firstElementChild.offsetWidth+10),behavior:motion()?'smooth':'instant'})
const draw=find('.draw')
if(draw)draw.onclick=()=>{
 const cards=document.querySelectorAll('.xc template')
 const item=cards[Math.floor(Math.random()*cards.length)]
 find('.result').textContent=item.content.textContent
 if(motion())find('.globe').animate([{transform:'rotate(-16deg)'},{transform:'rotate(16deg)'},{transform:'rotate(0deg)'}],{duration:260,iterations:2})
}
"""


def compose(page, plan, images, keys, theme):
    values = extracts(plan)
    photos = [images[b['asset']] for b in plan['blocks'] if b['type']=='image' and b.get('asset') in images]
    photos = list(dict.fromkeys(v for v in photos if v.startswith('data:image/')))
    colors = [s if isinstance(s,str) and re.fullmatch('#[0-9a-fA-F]{6}',s) else fallback
              for s,fallback in [(theme.get('ink'),'#264640'),(theme.get('paper'),'#fff0da')]]
    def card(i):
        t=values[i%len(values)]
        return escape(t[:110]+('…' if len(t)>110 else ''))
    parts=[]
    for i,k in enumerate(keys):
        if k=='flip':
            body=f'<button class="flip" aria-pressed="false" data-copy="{card(i)}">点一下，翻到背面</button>'
        elif k=='scratch':
            body=f'<div class="tile">{card(i)}<canvas width="600" height="240"></canvas></div><button class="reveal">直接揭晓</button>'
        elif k=='album':
            slides=''
            for j in range(max(3,min(8,len(photos)))):
                img=f'<img alt="活动配图 {j+1}" src="{escape(photos[j])}">' if j<len(photos) else f'<div style="font:italic 52px Georgia;padding:18px;background:linear-gradient(135deg,{colors[1]},#fac598)">0{j+1} ✳</div>'
                slides+=f'<figure>{img}<figcaption>{card(j)}</figcaption></figure>'
            body=f'<div class="strip" tabindex="0">{slides}</div><button data-dir="-1">← 上一张</button> <button data-dir="1">下一张 →</button>'
        elif k=='accordion':
            body=''.join(f'<details><summary>看第 {j+1} 条内容</summary>{card(j)}</details>' for j in range(min(4,len(values))))
        elif k=='story':
            body=''.join(f'<div class="scene"><b>CHAPTER　0{j+1}</b><br>{card(j)}</div>' for j in range(min(4,len(values))))
        else:
            body='<div class="globe">'+'<i></i>'*9+'</div><button class="draw">抽一条活动摘录</button><div class="result" aria-live="polite"></div>'+''.join(f'<template>{card(j)}</template>' for j in range(min(12,len(values))))
        parts.append(f'<aside class="xc {k}" style="--ink:{colors[0]};--paper:{colors[1]}"><h4>0{i+1}　{LABELS[k]}</h4>{body}</aside>')
    anchors=[m.end() for m in re.finditer(r'</(?:p|h1|figure|section)>',page) if 'data-kind="fact"' not in page[max(0,m.start()-250):m.start()]]
    if not anchors:
        anchors=[page.rfind('</article>')]
    for i in reversed(range(len(parts))):
        pos=anchors[i*len(anchors)//len(parts)]
        page=page[:pos]+parts[i]+page[pos:]
    digest=base64.b64encode(hashlib.sha256(JS.encode()).digest()).decode()
    return page.replace("default-src 'none';",f"default-src 'none';script-src 'sha256-{digest}';",1).replace('</head>','<style>'+CSS+'</style></head>',1).replace('</body>','<script>'+JS+'</script></body>',1)


def pack(folder, keys):
    from PIL import Image, ImageDraw, ImageFont
    import json, textwrap
    plan=json.loads((folder/'版式.json').read_text(encoding='utf8'))
    values=extracts(plan)
    fontpath=next((s for s in ('C:/Windows/Fonts/msyh.ttc','/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc','/System/Library/Fonts/PingFang.ttc') if Path(s).exists()),None)
    if not fontpath:
        raise OSError('需要中文字体')
    font=ImageFont.truetype(fontpath,32)
    title=ImageFont.truetype(fontpath,24)
    tips=dict(flip='用点击切换，封面和揭晓卡分别放入前后两层。',scratch='用点击揭晓替代手势刮擦。',album='将卡片依次放入横滑组件。',accordion='用已购的 SVG 多个点击展开模板，按序替换展开层。',story='依次插入卡片和动图，滚动触发仅在独立页保留。',lucky='动图仅轮播，随机结果请在独立页体验。')
    guide=['公众号草稿操作清单','先导入包内 Word 或正文，核对活动时间、地点、报名方式。','按下列顺序在秀米中选用账号可用的对应组件。也可以在公众号编辑器直接插入 GIF 和 PNG，不会响应点击。']
    with zipfile.ZipFile(folder/'公众号素材.zip','w',zipfile.ZIP_DEFLATED) as z:
        for file in ['图文预览.html','秀米正文.md','秀米带图稿.docx','秀米文字稿.docx','hero.png']:
            if (folder/file).exists():
                z.write(folder/file,file)
        for i,k in enumerate(keys):
            name=f'{i+1:02d}-{LABELS[k]}'
            guide.append(name+'　'+tips[k])
            frames=[]
            texts=[values[i%len(values)]] if k in ('flip','scratch') else values[:4]
            for j,s in enumerate(['向下阅读  ↓']+texts):
                img=Image.new('RGB',(740,368),'#fff3dc')
                d=ImageDraw.Draw(img)
                d.rounded_rectangle((14,14,726,354),28,fill='#fffdf7')
                d.ellipse((620,34,688,102),fill='#ffbe76')
                d.text((44,50),name+'    /    '+str(j+1),font=title,fill='#9f522e')
                lines=textwrap.wrap(s,18)
                d.multiline_text((44,119),'\n'.join(lines[:4])+('…' if len(lines)>4 else ''),font=font,fill='#23433f',spacing=12)
                buf=io.BytesIO()
                img.save(buf,'PNG')
                z.writestr(f'{name}/{j:02d}.png',buf.getvalue())
                frames.append(img)
            buf=io.BytesIO()
            frames[0].save(buf,'GIF',save_all=True,append_images=frames[1:],duration=[1000]+[3200]*len(texts),loop=0)
            z.writestr(name+'/轮播.gif',buf.getvalue())
        guide+=['保存为草稿后，在微信手机预览中测试点击、滑动、动图和静态首帧，失败时改用 PNG 并保留全文。','如需全部交互，请将图文预览.html 单独部署到经审核的 HTTPS 站点，确认账号有入口权限后再配置阅读原文。勿上传整个素材包。']
        z.writestr('先读我.txt','\n'.join(guide).encode('utf-8-sig'))
