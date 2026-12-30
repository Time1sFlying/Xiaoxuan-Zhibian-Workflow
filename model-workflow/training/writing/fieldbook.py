"""Offline side-by-side review of actual Xiumi DOCX exports.

Capture one project at a time. The viewer stores the compact Word files as
data, not HTML from the projects. It only reads poster media a user selects.
No downloads, network, model credentials or browser control are required.
"""
from base64 import b64decode, b64encode
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from zipfile import ZipFile

from docx import Document

from . import edition_book
from model import word_preview, xiumi


def identity(data):
    return sha256(data).hexdigest()


def _summary(copy):
    return {k:copy[k] for k in ("title","summary","body")}


def _image_positions(data):
    doc=Document(BytesIO(data))
    paragraphs=[]
    for n,p in enumerate(doc.paragraphs):
        for photo in p._p.xpath(".//wp:docPr"):
            paragraphs.append((n,photo.get("descr","")))
    return paragraphs


def _check_doc(data,ref):
    if not data or len(data)>word_preview.MAX_COMPANION_BYTES or identity(data)!=ref:
        raise ValueError("Word 内容与记录不符")
    with ZipFile(BytesIO(data)) as archive:
        if "word/document.xml" not in archive.namelist() or archive.testzip():
            raise ValueError("Word 无法打开")


def capture(root,*,alternate=True):
    """Verify and extract media now, allowing the large working folder to be temporary."""
    root=Path(root)
    project=edition_book._read(root/"project.json")
    kind=project.get("artStyle","graphic")
    # No title thumbnails are needed. The source reader already tracks styles.
    item=edition_book._version(root,kind,project,{k:None for k in xiumi.NAMES})
    key=item["recommended"]
    if not alternate:
        item["styles"]={key:item["styles"][key]}
    item["kind"]=kind
    raw=(root/xiumi.OUTPUT).read_bytes()
    _check_doc(raw,item["styles"][key]["sha"])
    positions=_image_positions(raw)
    item["images"]=len(positions)
    source=project.get("artSource","")
    if kind=="graphic":
        if project.get("painted") or project.get("palette",{}).get("generatedPhoto"):
            item["medium"]="AI 示意图"
        elif isinstance(source,str) and source.startswith("本地版画 · "):
            item["medium"]="主题版画"
        elif isinstance(source,str) and source.startswith("项目插画库 · "):
            item["medium"]="项目插画"
        else:
            item["medium"]="原稿配图"
    item["imageSource"]=source
    if not item.get("thumb"):
        # Graphic covers need not have an exact 1:1 layout-block index.
        for n,desc in _image_positions(b64decode(item["lite"])):
            if not desc.startswith(xiumi.LABEL):
                item["thumb"]=edition_book._picture(b64decode(item["lite"]),n)
                break
    facts=project["facts"]
    same={k:facts.get(k,"") for k in ("mode","name","account","date","place","detail","signup","audience","deadline")}
    item["subject"]=identity(json.dumps(same,ensure_ascii=False,sort_keys=True).encode("utf-8"))
    return dict(copy=_summary(project["copy"]),media=item,account=facts.get("account",""),
                mode=facts["mode"],name=facts["name"],theme=project["theme"],
                checks=project.get("guidance",{}).get("club",{}).get("questions",[]))


def validate_medium(media,base):
    data=b64decode(media["lite"],validate=True)
    _check_doc(data,media["sha"])
    if media["recommended"] not in media["styles"]:
        raise ValueError("找不到推荐版式")
    for k,spec in media["styles"].items():
        if k not in xiumi.NAMES or spec["name"]!=xiumi.NAMES[k]:
            raise ValueError("未知排版")
        _check_doc(edition_book.recover(data,spec),spec["sha"])
    if media.get("thumb"):
        if not re.fullmatch(r"data:image/(?:png|jpeg);base64,[A-Za-z0-9+/=]+",media["thumb"]):
            raise ValueError("缩略图格式不符")
    if media.get("poster"):
        rel=media["poster"]
        p=(base/rel).resolve()
        if (not p.is_relative_to(base) or p.suffix!=".png" or not re.fullmatch(
                r"[\w\u4e00-\u9fff /（）·-]+\.png",rel) or identity(p.read_bytes())!=media["posterHash"]):
            raise ValueError("配套海报已改变，请重新选择文件")


def collect(pieces,title):
    if not pieces or not isinstance(title,str) or not title.strip():
        raise ValueError("请指定版本和稿件")
    first=pieces[0]
    media=[]; kinds=set()
    for p in pieces:
        if (p["copy"]!=first["copy"] or p["media"]["subject"]!=first["media"]["subject"] or
                p["media"]["kind"] in kinds):
            raise ValueError("同一稿只能切换同一正文、同一活动的不同画风")
        kinds.add(p["media"]["kind"])
        media.append(p["media"])
    return dict(title=title,copy=first["copy"],media=media,checks=first["checks"])


def validate_audit(audit,ids):
    """This is an editorial record from the caller, never a computed accuracy."""
    marks=("full","partial","missing","wrong")
    if (not isinstance(audit,dict) or set(audit)-{"points","scope","original","related"}
            or not isinstance(audit.get("points"),list) or not 1<=len(audit["points"])<=60):
        raise ValueError("请为每组核对记录提供 1 到 60 个要点")
    for key,cap in (("original",6500),("scope",300)):
        if not isinstance(audit.get(key,""),str) or len(audit.get(key,""))>cap:
            raise ValueError("核对材料应为简短的本地文本")
    for point in audit["points"]:
        if (not isinstance(point,dict) or set(point)-{"point","selected","written","note"}
                or not isinstance(point.get("point"),str) or not 1<=len(point["point"].strip())<=500
                or not isinstance(point.get("note",""),str) or len(point.get("note",""))>500
                or point.get("selected") not in marks or point.get("written") not in marks):
            raise ValueError("要点需要选材、成稿两项有效判断和简要说明")
    links=audit.get("related",[])
    if (not isinstance(links,list) or not all(isinstance(s,str) and s in ids for s in links)
            or len(links)!=len(set(links))):
        raise ValueError("关联试稿须来自本册，且不能重复")


def build(rows,dest,*,title="校园推文试读",description="",extra=None):
    dest=Path(dest).resolve()
    template=Path(__file__).with_suffix(".html")
    if (dest.suffix.lower()!=".html" or dest in (template.resolve(),word_preview.TEMPLATE.resolve())
            or not isinstance(rows,list) or not 1<=len(rows)<=48):
        raise ValueError("请另存 1–48 篇稿件的试读页")
    items=[]
    ids=set()
    count=0
    for row in rows:
        key=row["id"]
        if (not re.fullmatch(r"[a-zA-Z0-9_-]{1,48}",key) or key in ids or
                not 1<=len(row["editions"])<=4 or not row["name"]):
            raise ValueError("稿件编号重复、未命名或缺少版本")
        ids.add(key)
        link=edition_book._link(row.get("url",""))
        for edition in row["editions"]:
            if not edition["media"]:
                raise ValueError("缺少可读的 Word 稿")
            for media in edition["media"]:
                validate_medium(media,dest.parent)
                count+=len(media["styles"])+1
        # Only the first artwork in the most recent edition is shown in
        # the index. Keep the other Word data byte-for-byte reconstructible.
        versions=[]
        for n,edition in enumerate(row["editions"]):
            assets=[dict(m,thumb=m.get("thumb","") if n==len(row["editions"])-1 and j==0 else "")
                    for j,m in enumerate(edition["media"])]
            versions.append(dict(edition,media=assets))
        items.append(dict(row,url=link,editions=versions))
    for item in items:
        if "audit" in item:
            validate_audit(item["audit"],ids)
    params=dict(items=items,title=title,description=description,reader=word_preview.blank_page())
    if extra:
        # Allow navigation only between adjacent offline editions.
        if not re.fullmatch(r"[\w\u4e00-\u9fff ·-]+\.html",extra["href"]):
            raise ValueError("配套试读册应放在同一目录")
        params["other"]=dict(title=extra["title"],href=extra["href"])
    raw=template.read_text(encoding="utf-8")
    if raw.count("{{DATA}}")!=1:
        raise ValueError("请检查试读模板")
    packed=json.dumps(params,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<",r"\u003c")
    dest.parent.mkdir(parents=True,exist_ok=True)
    # Never leave a partially written page at the final filename.
    from tempfile import NamedTemporaryFile
    with NamedTemporaryFile(dir=dest.parent,mode="w",encoding="utf-8",delete=False) as tmp:
        tmp.write(raw.replace("{{DATA}}",packed))
    Path(tmp.name).replace(dest)
    return count
