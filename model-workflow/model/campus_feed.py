"""Read an attributed campus bulletin. Never follow a WeChat link or an unknown redirect."""
import argparse
from pathlib import Path
import json
import re
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

from . import club_index
from .collect import PublicReader, UA, clean, digest, public_wx

HOST="https://iczu.zju.edu.cn"
FEEDS={"events":("hdyg_62710","活动预告",10), "news":("xwdt_62708","新闻动态",10)}
ITEM=re.compile(r"/20\d\d/\d{4}/c(?:62708|62710)a\d{5,9}/page(?:m)?\.htm")
TOPIC=re.compile(r"Compass|Culture|ZJU[· ]?WORLD|身心|心理|社团|沙龙|手作|手工|体验|沉浸|"
                 r"工作坊|运动会|运动节|音乐|演唱|艺术|民俗|国画|书画|节庆|表演|美食|舞台|晚会|"
                 r"趣味|迎新|招新|大赛|展演|手绘|交流会|游园|志愿|摄影|体育|联赛|团辅|文化节|"
                 r"端午|元宵|中秋|新年|明信片|研学|剧社|戏剧|市集|出游|校友分享|球赛|茶会",re.I)


def listing_url(key,n=1):
    if key not in FEEDS or type(n) is not int or not 1<=n<=FEEDS[key][2]:
        raise ValueError("请选择核对过的栏目和范围")
    return HOST+"/"+FEEDS[key][0]+"/list"+(str(n) if n>1 else "")+".htm"


def internal(url):
    return url.startswith(HOST) and bool(ITEM.fullmatch(url[len(HOST):]))


def listing(raw,key,n):
    """Return only attributed entries from the main list. Skip generic navigation."""
    source=listing_url(key,n)
    tree=club_index.decode(raw)
    title=clean(tree.findtext(".//title") or "")
    current=tree.xpath("string(//em[@class='curr_page'])").strip()
    last=tree.xpath("string(//em[@class='all_pages'])").strip()
    if title!=FEEDS[key][1] or current!=str(n) or not last.isdigit():
        raise ValueError("栏目标题或分页与预期不符")
    rows=[]
    for a in tree.xpath("//ul[@class='list-ul']//li/a[.//p[@class='p1']]"):
        name,date=[clean(a.xpath("string(.//p[@class='"+k+"'])")) for k in ("p1","p2")]
        if (not re.fullmatch(r"20\d\d-[01]\d-[0-3]\d",date) or not name
                or len(name)>200 or not TOPIC.search(name)):
            continue
        href=urljoin(source,a.get("href","").strip())
        link=public_wx(href)
        if not link and not internal(href):
            continue
        target=link or href
        code=digest(target)
        rows.append(dict(id=code,date=date,title=name,catalog=key,page=n,source=source if link else href,
                         wechat=link,kind="微信链接" if link else "待核",blocks=[],fingerprint="",
                         note=("栏目公开跳转。未读取微信正文，发布账号未核。" if link else "尚未取得可用站内正文。")))
    return rows,int(last)


class Reader:
    def __init__(self):
        self.client=PublicReader(1.8)
        status,text=self.client.request(HOST+"/robots.txt")
        if status not in (200,404) or (status==200 and "<html" in text.lower()):
            raise ValueError("无法核实公开栏目的读取规则")
        self.robots=RobotFileParser()
        self.robots.parse(text.splitlines() if status==200 else [])
        self.client.delay=max(self.client.delay,self.robots.crawl_delay(UA) or 0)
        self.allowed={listing_url(k,n) for k,row in FEEDS.items() for n in range(1,row[2]+1)}

    def __call__(self,url):
        if not (url in self.allowed or internal(url)) or not self.robots.can_fetch(UA,url):
            raise ValueError("只支持开放的站内栏目和指定栏目文章")
        code,raw=self.client.request(url)
        if code in (301,302,303,307,308,404,410):
            return b""
        if code!=200:
            raise ValueError("官网暂时不可用，停止读取")
        return raw.encode("utf8")


def directory(fetch,key,pages):
    listing_url(key,pages)
    for n in range(1,pages+1):
        raw=fetch(listing_url(key,n))
        if not raw:
            raise ValueError("无法取得该栏目页")
        rows,last=listing(raw,key,n)
        yield from rows
        if n>=last:
            break
# No account inference. A working link, a news entry and a readable body are separate evidence.
def validate(entry):
    try:
        listing_page=listing_url(entry["catalog"],entry["page"])
        url=entry["source"]
        link=entry["wechat"]
        text=entry["blocks"]
        if (not isinstance(link,str) or not isinstance(url,str) or public_wx(link)!=link
                or (link and url!=listing_page) or (not link and not internal(url))
                or not re.fullmatch(r"20\d\d-\d\d-\d\d",entry["date"])
                or entry["id"]!=digest(link or url)
                or type(text) is not list or not all(isinstance(b,str) for b in text)
                or entry["kind"]!=("微信链接" if link else "站内文字" if text else "待核")
                or (link and text) or not isinstance(entry["title"],str) or not isinstance(entry["note"],str)
                or entry["fingerprint"]!=(digest(re.sub(r"\s+","","".join(text))) if text else "")):
            raise ValueError
    except (ValueError,TypeError,KeyError):
        raise ValueError("请核对已保存的栏目、原文和正文记录") from None


def bodies(fetch,items,previous=()):
    known={}
    for entry in previous:
        validate(entry)
        if entry["blocks"]:
            known[entry["id"]]=entry
    done=set()
    for row in items:
        validate(row)
        key=row["id"]
        if key in done:
            continue
        done.add(key)
        cached=known.get(key)
        if row["wechat"] or row["blocks"]:
            yield row
            continue
        if cached and (cached["date"],cached["title"])==(row["date"],row["title"]):
            yield dict(row,blocks=cached["blocks"],kind=cached["kind"],note=cached["note"],
                       fingerprint=cached["fingerprint"])
            continue
        raw=fetch(row["source"])
        content=[]
        if raw:
            head=clean(club_index.decode(raw).findtext(".//title") or "")
            normalize=lambda x:re.sub(r"[\s.…]+","",x)
            if len(normalize(row["title"]))>=4 and normalize(head).startswith(normalize(row["title"])):
                content=[p for p in club_index.article(raw,bulletin=True)
                         if not re.match(r"^(?:文|图|文、图|图、文|文字|图文|文案|审核|供图|来源|摄影|编辑|审校|责编|供稿|记者|撰稿|排版|翻译|指导|通讯员)[ \t丨｜/|：:]",p)
                         and not re.search(r"^——.{0,26}(?:级|专业|学院)|二维码|https?://|@[A-Za-z0-9]|[0-9]{8,}",p)]
        size=sum(len(line) for line in content)
        announcement=row["catalog"]=="events"
        if size>=140 or (announcement and len(content)>=3 and size>=40):
            note=("站内预告信息，可能仅有时间、地点和对象。未读取海报内的文字。"
                  if announcement else "学院站内文章节选，已筛去页面导航和部分署名。")
            yield dict(row,blocks=content,kind="站内文字",
                       note=note+"未核实微信发布账号。",
                       fingerprint=digest(re.sub(r"\s+","","".join(content))))
        else:
            yield row


def export(rows,out):
    rows=sorted(rows,key=lambda r:r["date"],reverse=True)
    for row in rows:
        validate(row)
    if not rows or len(set(r["id"] for r in rows))!=len(rows):
        raise ValueError("栏目为空或存在重复条目")
    report=club_index._catalog_files(
        rows,out,{listing_url(k):info[1] for k,info in FEEDS.items()},lambda r:listing_url(r["catalog"]),
        label="国际教育学院活动选读",site="浙大国际教育学院，按社团、工作坊等关键词选取",
        examples="「Compass」「Culture」「艺术」或「手作」")
    report["站内预告条数"]=sum(r["catalog"]=="events" and bool(r["blocks"]) for r in rows)
    report["站内新闻条数"]=sum(r["catalog"]=="news" and bool(r["blocks"]) for r in rows)
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",required=True,type=Path)
    parser.add_argument("--pages",type=int,choices=range(1,11),default=1)
    parser.add_argument("--previous",type=Path,help="此前该校栏目生成的栏目记录.jsonl，已读的同名同日条目不重取")
    parser.add_argument("--links-only",action="store_true")
    args=parser.parse_args()
    if args.out.exists():
        parser.error("请换用新的输出目录")
    old=[json.loads(t) for t in args.previous.read_text(encoding="utf8").splitlines()] if args.previous else []
    reader=Reader()
    rows={}
    for feed in FEEDS:
        for row in directory(reader,feed,args.pages):
            rows.setdefault(row["id"],row)
    print(export(rows.values() if args.links_only else bodies(reader,rows.values(),old),args.out))


if __name__=="__main__":
    main()
