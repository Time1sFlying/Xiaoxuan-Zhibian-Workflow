"""Local artwork for the original studio's 3:2 hero slot."""
from PIL import Image, ImageDraw, ImageOps
from math import sin, cos, pi
from pathlib import Path
from io import BytesIO
import re
from subprocess import run

from . import club_prints, editorial, scene_art
import hashlib
import json

LIBRARY = Path(__file__).resolve().parents[1] / 'themes'

THEMES = {
    'garden': ('#184C39','#C24422','#FFF6DD','#F6BC4B','#88B77D'),
    'orbit': ('#182858','#364DC0','#F1F4FF','#86F0EC','#737CF4'),
    'lake': ('#084658','#A44022','#FDF3DD','#F59A61','#6AAEB9'),
    'festival': ('#492345','#BC2542','#FFF1D5','#FFD461','#EF6C65'),
    'desk': ('#174C4B','#AB442A','#FFF9E9','#EDAB42','#90BBB0'),
    'folio': ('#1F397A','#B34224','#FFF6DF','#FFC044','#1B817C'),
    'archive': ('#163E46','#A6361F','#FFF9E9','#EDB35F','#92BDA8'),
    'film': ('#133250','#A43219','#FFF9EE','#FBD683','#508685'),
    'stage': ('#103B40','#AC361D','#FFF5DC','#FFA94D','#396A69'),
}

STOCK = {"folio": "纸上小路", "stage": "小剧场", "archive": "旧照重访", "film": "胶片与光"}
THEMES.update({k: tuple(v["colors"]) for k, v in club_prints.PRINTS.items()})
STOCK.update({k: v["label"] for k, v in club_prints.PRINTS.items()})
THEMES.update({k: tuple(v["colors"]) for k, v in scene_art.ART.items()})
STOCK.update({k: v["label"] for k, v in scene_art.ART.items()})
DESIGNS = json.loads((LIBRARY / "designs.json").read_text(encoding="utf8"))
for _key, _design in DESIGNS.items():
    THEMES[_key] = (*_design["colors"], "#F6BC4B", "#88B77D")
    STOCK[_key] = _design["label"]


def apply_poster(theme, key):
    if key in DESIGNS:
        theme["motion"] = key
        theme["poster_layout"] = DESIGNS[key]["poster"]


COLUMN_X = {"folio": -680, "stage": -431, "archive": -461, "film": -453}
COLUMN_X.update({k: v["column_x"] for k, v in scene_art.ART.items() if "column_x" in v})
_LIGHTS = re.compile(r"灯控台|灯光控台|调光台|灯光控制台|灯光台|控光台")


def _public_scene(facts):
    return scene_art.public_evidence(facts.get("detail",""))


def revisit(facts):
    """Use a drawing of a campus then and now only for a matching invitation."""
    if facts.get("mode")!="预告" or facts.get("past_event"):
        return False
    name=facts.get("name","")
    detail=_public_scene(facts)
    text=name+"\n"+detail
    if re.search(r"暂停|推迟|取消|改期|延期|改为|征集|征稿|不外出|不去|不回到|不到现场|不安排|不涉及|不再|不含|线上|仅限室内|禁止拍照",text):
        return False
    if not re.search(r"校园|校史|校友|大学|学院|图书馆|教学楼",text+facts.get("account","")+facts.get("place","")):
        return False
    if not re.search(r"旧相册|老相册|老照片|旧照片|旧照|老相片|旧相片|校史照片|校友相册",text):
        return False
    # Comparing two photos at a desk says nothing about going outside.
    # Look for an affirmative trip to the original site in a public clause.
    for clause in re.split(r"[，。！？；\n]",detail):
        if (re.search(r"不|未|无[须需]|计划|如果|可能|看情况|暂定|拟|能否|是否|原定|内部|布场|工作人员",clause)
                or re.search(r"放回|送到|收到|写到|贴到|翻到|点到|拍到|见到|找到|看到|想到|提到|回忆|提及|听到|回到照片里去",clause)):
            continue
        if re.search(r"(?:去|回到|来到|走到|前往|赶往|重返|重访|到)(?:当年|当初|老照片上|校园里|当时)?"
                     r"(?:照片里(?:的地方|的那|的老|的建|的校)|拍照的地方|原来的位置|取景地|旧址|老地方|拍摄地|当年拍照|相同的机位)|"
                     r"(?:在原地|回到原地|同一地点|同一机位)[^。！？\n]{0,10}(?:重拍|拍一张|再拍|补拍|看一看)",clause):
            return True
    return False


def film_roll(facts):
    """A still-life for physical photographic film. Avoid inferring a scene from a club name."""
    name = facts.get("name","")
    text = name+"\n"+_public_scene(facts)
    if (not (LIBRARY/"film.png").is_file() or
            re.search(r"医[学院]|影像科|放射|x\s*光|胸片|牙片|病例|透明胶片|塑料胶片|胶片滤镜|"
                      r"投影胶片|模拟胶片|仿胶片|胶片风|底片色|底片效果|胶片感|纯数码|电影胶片|胶片电影|电子底片|数码底片|"
                      r"胶片.{0,3}(?:暂停|取消|改期|待定)|仅限数码|不再用胶片|"
                      r"(?:不用|不含|不使用|没有|不涉及|不提供|不要|无需|禁止|不收|不拍).{0,6}(?:底片|胶卷|胶片)",text,re.I)):
        return False
    if not re.search(r"底片|胶卷|胶片|负片",text):
        return False
    return bool(re.search("摄影|胶卷|相机|暗房|冲洗|照片|显影|相纸|放大机|底片[的]?领取|领取[的]?底片",
                          facts.get("account","")+"\n"+text))


def theatre(facts):
    """A performance context is required. A lecture held in a theatre is not one."""
    name = facts["name"]
    account = facts.get("account","")
    if facts.get("mode") == "通知" or re.search(r"取消|改期|更换|延后|征文|电影|电影院|摄影|放映",name):
        return False
    return (bool(re.search(r"剧场排练|戏剧|话剧|读剧|舞台监督|舞台走位|舞台灯光|舞台幕后|舞台调度|排演|舞台剧",name))
            or bool(re.search(r"剧社|戏剧团|剧团|戏剧社|话剧社",account)
                    and re.search(r"登台|开演|舞台|演员|排练|走位|幕布|幕前|幕后|谢幕|剧本|追光灯",name+facts.get("detail",""))))


def choose_stock(facts):
    """The local suggestion and the final run share a single priority order."""
    facts=dict(facts,detail=_public_scene(scene_art.selection_facts(facts)))
    if editorial.paper_exchange(facts):
        return "folio"
    # On a large club fair one song or one pottery stall cannot stand in
    # for the event as a whole. Keep a dedicated stage show on its own route.
    if re.search(r"社团(?:招新|纳新|嘉年华|文化节|博览会|市集|集市)",facts.get('name','')) and club_prints.match(facts)=='print_fair':
        return 'print_fair'
    matched=scene_art.match(facts)
    if matched:
        return matched
    for key,predicate in (("stage",theatre),("archive",revisit),("film",film_roll)):
        if predicate(facts):
            return key
    return club_prints.match(facts)


def lighting_figure(facts, body):
    """Link the control board only to a unique public passage about the control board."""
    art = LIBRARY/"stage-light.png"
    if not theatre(facts) or not art.is_file() or not _LIGHTS.search(facts.get("detail","")):
        return None
    rows=[s.strip() for s in body.splitlines() if s.strip()]
    for s in rows:
        if (not _LIGHTS.search(s) or facts["detail"].count(s) != 1
                or s.startswith(("#","*","-","•",">"))
                or re.search(r"不设|不开放|取消|暂停|不再|不会|未开放|无法|不得|不可|请勿|未设|不含|不展示|没有|禁止|报名|截止|不演示|暂不|不提供|未安排|不安排|不涉及|并无|待定|尚未|如有|拟邀|https?://",s)
                or rows.count(s)!=1):
            continue
        return dict(path=art,after=s,alt="从灯控台看向舞台，前景是一排推杆")
    return None


def make(path, name, photo=None, *, scene=None):
    ink, accent, paper, sun, light = THEMES[name]
    if photo:
        # A user can download a local generated picture and upload it again.
        # Preserve disclosure and crop metadata only on a byte-for-byte match.
        raw = None
        if isinstance(photo, Path) and photo.stat().st_size <= 10_000_000:
            raw = photo.read_bytes()
        elif isinstance(photo, BytesIO) and photo.getbuffer().nbytes <= 10_000_000:
            raw = photo.getvalue()
        if raw and hashlib.sha256(raw).hexdigest() in scene_art.BY_HASH:
            Path(path).write_bytes(raw)
            return
        with Image.open(photo) as src:
            if src.format not in ('JPEG','PNG') or src.width*src.height>32000000:
                raise ValueError('请选择不超过 3200 万像素的 JPG 或 PNG')
            ImageOps.exif_transpose(src).convert('RGB').save(path)
        return
    if name in DESIGNS:
        name = DESIGNS[name]["art"]
    if name in STOCK:
        data=(LIBRARY/(name+'.png')).read_bytes()
        if name in club_prints.PRINTS and club_prints.BY_HASH.get(hashlib.sha256(data).hexdigest())!=name:
            raise ValueError("本地版画已更换，请核对图案和配色后重启。")
        if name in scene_art.ART and scene_art.BY_HASH.get(hashlib.sha256(data).hexdigest())!=name:
            raise ValueError("场景插图已更换，请核对原图与裁切范围后重启。")
        Path(path).write_bytes(data)
        return
    if name=='desk':
        process=run(['node',str(Path(__file__).with_name('desk_art.cjs')),scene or 'sketch'],
                    capture_output=True,timeout=20)
        if process.returncode==2:
            data=(LIBRARY/'desk.png').read_bytes()
        elif process.returncode or not process.stdout.startswith(b'\x89PNG'):
            raise ValueError('纸上创作插图未完成，请核对 Node 和 sharp。')
        else:
            data=process.stdout
        Path(path).write_bytes(data)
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
