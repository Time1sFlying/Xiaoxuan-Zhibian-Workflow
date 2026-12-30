"""Local artwork for the original studio's 3:2 hero slot."""
from pathlib import Path
import json
from PIL import Image, ImageDraw, ImageOps
from math import sin, cos, pi

THEMES = {
    'garden': ('#184C39','#C24422','#FFF6DD','#F6BC4B','#88B77D'),
    'orbit': ('#182858','#364DC0','#F1F4FF','#86F0EC','#737CF4'),
    'lake': ('#084658','#A44022','#FDF3DD','#F59A61','#6AAEB9'),
    'festival': ('#492345','#BC2542','#FFF1D5','#FFD461','#EF6C65'),
}

THEME_DIR = Path(__file__).resolve().parents[1] / 'themes'
PRESETS = json.loads((THEME_DIR / 'v3.json').read_text(encoding='utf8'))
for key, preset in PRESETS.items():
    THEMES[key] = tuple(preset[field] for field in ('ink','accent','paper','accent','ink'))


def palette(name):
    if name in PRESETS:
        return PRESETS[name].copy()
    ink, accent, paper, *_ = THEMES[name]
    return dict(ink=ink, accent=accent, paper=paper, divider='ginkgo' if name=='garden' else 'line')


def make(path, name, photo=None):
    if not photo and name in PRESETS:
        with Image.open(THEME_DIR / (name + '.png')) as source:
            source.save(path)
        return
    ink, accent, paper, sun, light = THEMES[name]
    if photo:
        with Image.open(photo) as src:
            if src.format not in ('JPEG','PNG') or src.width*src.height>32000000:
                raise ValueError('请选择不超过 3200 万像素的 JPG 或 PNG')
            ImageOps.exif_transpose(src).convert('RGB').save(path)
        return
    im=Image.new('RGB',(1500,1000),ink if name=='orbit' else paper)
    d=ImageDraw.Draw(im)
    def disk(x,y,r,c):
        d.ellipse((x-r,y-r,x+r,y+r),fill=c)
    if name=='garden':
        disk(1060,310,227,sun)
        for x,y,r,col in [(65,270,128,accent),(400,490,180,sun),(791,165,98,ink),(1120,650,180,accent),(1490,320,121,ink)]:
            d.line((x,y,x,1020),ink,13)
            for side in [-1,1]:
                bottom=y+r*2+80+(side+1)*50
                d.pieslice((x-220+side*110,bottom-210,x+220+side*110,bottom+210),180 if side<0 else 270,270 if side<0 else 360,fill=light)
            for j in range(8):
                a=j*pi/4
                disk(x+r*cos(a),y+r*sin(a),r*.48,col)
            disk(x,y,r*.59,ink if col!=ink else sun)
            for j in range(12):
                disk(x+r*.4*cos(j*pi/6),y+r*.4*sin(j*pi/6),5,paper)
    elif name=='orbit':
        for j in range(100):
            disk((j*157)%1500,(j*j*73)%1000,2+j%4,paper)
        for j in range(315,0,-1):
            disk(750,500,j,(50+int(78*j/315),66+int(83*j/315),220))
        for j in range(18):
            d.line([(750+702*cos(t/100),500+145*sin(t/100)+(j-9)*30*cos(t/100)) for t in range(630)],sun,3)
        disk(1180,190,51,sun)
        disk(210,683,24,light)
    elif name=='lake':
        disk(960,370,223,sun)
        for j,col in enumerate([light,accent,ink]):
            d.polygon([(0,1000)]+[(x,475+j*125+90*sin(x/146+j)+65*cos(x/280)) for x in range(1501)]+[(1500,1000)],col)
        for j in range(22):
            x=910+110*sin(j*7)
            d.line((x-j*11,754+j*11,x+j*10,754+j*11),sun,5)
        for j in range(4):
            x,y=230+j*88,170+40*sin(j*2)
            d.line([(x,y),(x+35,y+18),(x+70,y-4)],ink,6)
    else:
        for x,y,c in [(130,148,ink),(694,761,light),(1340,290,sun)]:
            for j in range(12):
                a=j*pi/6
                d.polygon([(x,y),(x+550*cos(a),y+550*sin(a)),(x+550*cos(a+.28),y+550*sin(a+.28))],c)
            disk(x,y,152,c)
            disk(x,y,91,paper)
        for j in range(11):
            d.line([(0,450+14*j),(380,320+14*j),(920,510+14*j),(1500,295+14*j)],accent,8)
    im.save(path)
