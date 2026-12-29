"""Read-only visual comparison of local exports. Never embed project data or file paths."""

import argparse
import base64
import json
from io import BytesIO
import re
from pathlib import Path
from urllib.parse import quote

from PIL import Image
from . import guided_proof, guidance, portable, studio, word


def _read(directory,name):
    path=directory/name
    if not path.is_file() or path.is_symlink() or path.stat().st_size>12_000_000:
        raise ValueError("需要完整的工作流导出目录，请核对"+name)
    return studio.read(path)


def _picture(folder,name,expected):
    file=folder/(name+".png")
    if file.is_symlink() or not file.is_file() or file.stat().st_size>30_000_000:
        raise ValueError("请检查文件 "+name+".png")
    with Image.open(file) as source:
        if source.format!="PNG" or source.size!=expected or getattr(source,"is_animated",False):
            raise ValueError(name+"不是原尺寸的静态 PNG")
        source.verify()
    with Image.open(file) as source:
        if "A" in source.getbands() and source.getextrema()[-1]==(255,255):
            # The studio's compositor emits RGBA even for opaque paper.
            # Keep full-size PNGs in the original export, send a small preview.
            buf=BytesIO()
            source.thumbnail((1440,1800),Image.Resampling.LANCZOS)
            source.convert("RGB").save(buf,"JPEG",quality=90,subsampling=0,optimize=True)
            data=buf.getvalue()
        else:
            data=word.compact_picture(file.read_bytes())
    fmt="png" if data.startswith(b"\x89PNG") else "jpeg"
    return "data:image/"+fmt+";base64,"+base64.b64encode(data).decode("ascii")


def _edition(path,paired):
    folder=Path(path)
    art=folder/"海报与封面"
    if (folder.is_symlink() or art.is_symlink() or not art.is_dir()
            or any(x.is_symlink() for x in art.iterdir())):
        raise ValueError("请选择带原始海报与封面的本地导出目录。")
    audit=_read(folder,"审核.json")
    plan=_read(folder,"版式.json")
    copy=_read(folder,"稿件.json")
    if (audit.get("errors") or studio.checksum(plan)!=audit.get("layout",{}).get("hash")
            or studio.checksum(copy)!=audit.get("response_hash") or plan["event_id"]!=audit.get("event_id")):
        raise ValueError("稿件或版式已变化，请重新导出。")
    fixed=None
    if paired:
        facts=_read(folder,"project.json")["facts"]
        if studio.checksum(facts)!=audit.get("facts_hash"):
            raise ValueError("活动资料已变化，无法核对两次输入。")
        # Separate runs get fresh IDs. Never put even this fingerprint in the web page.
        fixed=studio.checksum({k:v for k,v in facts.items() if k!="event_id"})
    problems=guided_proof.cover_checks(art)+guided_proof.centered_cover_check(art)
    if problems:
        raise ValueError(problems[0])
    guide=audit.get("guidance",{})
    composition=guidance.COMPOSITIONS.get(guide.get("actual_layout"),"常规横排")
    lines=copy["poster"].splitlines()
    if len(lines)!=5:
        raise ValueError("缺少海报短句")
    result=dict(
        name=lines[0],caption=lines[1],layout=composition,mode=plan["mode"],
        safe=bool(plan.get("demo")),poster=_picture(art,"海报",(1200,1800)),
        square=_picture(art,"方封面",(1200,1200)),wide=_picture(art,"横封面",(2350,1000)),
        centered=_picture(art,"秀米居中裁切封面",(2350,1000)))
    return result,fixed


def build(entries,reading=""):
    """Sequence of (display name, current export, optional previous export)."""
    if not 1<=len(entries)<=8:
        raise ValueError("一次请选择一至八组。")
    if reading and not re.fullmatch(r"[\w ·-]{1,70}\.html",reading):
        raise ValueError("请提供同一目录下的试读文件名。")
    cards=[]
    total=0
    for label,current,previous in entries:
        label=label.strip()
        if not label or len(label)>22 or any(ord(x)<32 for x in label) or any(o["label"]==label for o in cards):
            raise ValueError("每组使用不同的单行短标题，最多 22 字。")
        card=dict(label=label)
        card["new"],source=_edition(current,bool(previous))
        if previous:
            card["old"],before=_edition(previous,True)
            if before!=source:
                raise ValueError("想要并排比较，请使用同一份活动资料的两次生成结果。")
        total+=sum(len(x[k]) for x in [card["new"],card.get("old",{})] if x for k in ("poster","square","wide","centered"))
        if total>52_000_000:
            raise ValueError("图片较多，请把活动分批导出。")
        cards.append(card)
    data=json.dumps(dict(cards=cards,reading=quote(reading)),ensure_ascii=False,separators=(",",":"))
    web=Path(__file__).with_name("showcase.html").read_text(encoding="utf8")
    return web.replace("__PAGES__",data.replace("<",r"\u003c").replace(">",r"\u003e").replace("&",r"\u0026"))


def main():
    cli=argparse.ArgumentParser(description="把实际导出的海报和封面装进离线对照页")
    group=cli.add_mutually_exclusive_group(required=True)
    group.add_argument("--entry",action="append",nargs=2,metavar=("短名","当前稿"))
    group.add_argument("--pair",action="append",nargs=3,metavar=("短名","上次稿","当前稿"))
    cli.add_argument("--out",required=True,type=Path)
    cli.add_argument("--reading",help="另存带离线 Word 导出的配套试读。例：四篇试读.html")
    args=cli.parse_args()
    entries=([(label,path,None) for label,path in args.entry] if args.entry
             else [(label,new,old) for label,old,new in args.pair])
    try:
        target=args.out
        if target.suffix.lower()!=".html" or target.exists() or target.is_symlink():
            raise ValueError("请用新的 .html 文件名，保留现有版本。")
        page=build(entries,args.reading or "")
        if args.reading:
            book=target.with_name(args.reading)
            if book==target or book.exists() or book.is_symlink():
                raise ValueError("配套试读也需要一个独立的新文件名。")
            text=portable.bundle([(label,path) for label,path,_ in entries])
        target.parent.mkdir(parents=True,exist_ok=True)
        if args.reading:
            with book.open("x",encoding="utf8") as f:
                f.write(text)
        with target.open("x",encoding="utf8") as f:
            f.write(page)
        print(target)
    except (OSError,ValueError,KeyError,TypeError,AttributeError) as e:
        cli.error(str(e) if isinstance(e,ValueError) else "请检查工作流生成的文件、目录和输出位置。")


if __name__=="__main__":
    main()
