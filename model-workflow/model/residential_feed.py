"""Study the public ZJU international-campus residential colleges directory.

The three names are headline series, not verified WeChat accounts. A private
corpus contains only the public Chinese paragraphs, no remote media or login.
"""
import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path
import re
from urllib.robotparser import RobotFileParser

from lxml import html
from . import editorial, voice
from .collect import clean, digest, PublicReader, UA

HOST="https://residential.intl.zju.edu.cn"
ITEM=re.compile(r"/activity_info/id-[1-9]\d{0,3}\.html")
COLUMNS=("来同","观通","惟学")
HAN=re.compile(r"[\u4e00-\u9fff]")
_PRIVATE=re.compile(r"@|https?[:：]|(?:\d[\s\-—]*){7}|二维码|微信|扫码|识别下图|群号|邮箱|手机号|联络|电话|咨询方式|报名链接|联系人|加群|QQ|"
                    r"^(?:文|图|文图)[ \t丨｜/|：:]|^.{0,5}(?:供稿|供图|指导|摄影|文案|文字|策划|编排|图片|编辑|美编|排版|审核|图文|撰稿|作者|记者|翻译)[ \t丨｜/|：:]",re.I)
_BLOCKS={"p","section","div","li","td","th","blockquote","h1","h2","h3","h4","h5","h6","br","hr","tr","ul","ol"}
_SKIP={"script","style","object","iframe","noscript","canvas","svg","form","template","textarea","video","audio","img","footer","nav","aside"}
_FOOT=re.compile(r"(?:^|\s)(?:foot\w*|header|copyright|inner|nav|pager|share|sidebar)(?:$|\s)",re.I)


def url(page):
    if type(page) is not int or not 1<=page<=10:
        raise ValueError("请限定在已核对的前十页。")
    return HOST+"/activity.html"+(f"?&page={page}" if page>1 else "")


def norm(s):
    return clean(re.sub(r"[\u200b-\u200f\ufeff]","",s))


def has_class(c):
    return 'contains(concat(" ",normalize-space(@class)," ")," '+c+' ")'


def column(title):
    return next((x for x in COLUMNS if title.startswith(x)),"其他")


def valid_meta(title,day):
    try:
        return (isinstance(title,str) and 2<=len(title)<=200 and not _PRIVATE.search(re.sub(r"@(?=(?:留校|全体|在校)(?:师生|同学))","",title))
                and not editorial.INTERNAL.search(title) and isinstance(day,str)
                and date.fromisoformat(day).isoformat()==day and day.startswith("20"))
    except ValueError:
        return False


def listing(raw,page):
    url(page)
    doc=html.fromstring(raw)
    if (norm(doc.xpath("string(//title)"))!="活动中心" or
            norm(doc.xpath('string(//a['+has_class("fanYe_a")+' and '+has_class("on")+'])'))!=str(page)):
        raise ValueError("活动栏目或页码已变化。")
    for a in doc.xpath('//a['+has_class("newsItem")+']'):
        path=a.get("href","")
        title=norm(a.xpath('string(.//div[@class="newsText"]/span)'))
        stamp=norm(a.xpath('string(.//div[@class="newsText"]/b)')).strip(' |')
        if not ITEM.fullmatch(path) or not valid_meta(title,stamp):
            continue
        yield dict(title=title,date=stamp,page=page,source=HOST+path,column=column(title))


def paragraphs(block):
    """Walk text nodes once. Parent .text_content() duplicates nested Xiumi sections."""
    chunks=[]
    def visit(n):
        if not isinstance(n.tag,str) or n.tag in _SKIP or 'hidden' in n.attrib or n.get("aria-hidden")=="true":
            return
        if _FOOT.search(n.get("class","")):
            return
        if re.search(r"(?:display\s*:\s*none|visibility\s*:\s*hidden)",n.get("style",""),re.I):
            return
        if n.tag in _BLOCKS:
            chunks.append("\n")
        if n.text:
            chunks.append(n.text.replace("\n"," "))
        for child in n:
            visit(child)
            if child.tail:
                chunks.append(child.tail.replace("\n"," "))
        if n.tag in _BLOCKS:
            chunks.append("\n")
    visit(block)
    for part in "".join(chunks).splitlines():
        part=norm(part)
        if HAN.search(part) and not _PRIVATE.search(part) and not editorial.INTERNAL.search(part):
            yield part


def details(raw,title,stamp):
    doc=html.fromstring(raw)
    actual=norm(doc.xpath("string(//title)"))
    header=norm(doc.xpath('string(//div['+has_class('hzTit')+'])'))
    blocks=doc.xpath('//div['+has_class('newsDet_con')+']')
    if (not valid_meta(title,stamp) or actual!=title or not header.startswith(title)
            or not re.search(r"发布时间\s*[：:]\s*"+re.escape(stamp)+r"(?!\d)",header[len(title):])
            or len(blocks)!=1):
        raise ValueError("原页标题、发布日期或正文容器与目录不符。")
    block=blocks[0]
    for node in block.xpath(".//*[@class] | .//footer | .//aside | .//nav"):
        if node.tag in {"footer","aside","nav"} or _FOOT.search(node.get("class","")):
            node.drop_tree()
    return list(paragraphs(block)),len(block.xpath(".//img"))


def describe(row,lines,images):
    han=len(HAN.findall("".join(lines)))
    if han>=80 and len(lines)>=3:
        kind="有正文"
    elif han:
        kind="短信息"
    else:
        kind="仅图片标签" if images else "未取到中文"
    return dict(row,blocks=lines,han=han,images=images,kind=kind,signature=digest("\n".join(lines)))


def validate(record):
    try:
        source=record["source"]
        url(record["page"])
        blocks=record["blocks"]
        n=record["images"]
        if not (isinstance(source,str) and source.startswith(HOST) and ITEM.fullmatch(source[len(HOST):])
                and valid_meta(record["title"],record["date"]) and column(record["title"])==record["column"]
                and type(n) is int and n>=0 and isinstance(blocks,list)
                and all(isinstance(s,str) and HAN.search(s) and not _PRIVATE.search(s)
                        and not editorial.INTERNAL.search(s) and "\n" not in s for s in blocks)):
            raise ValueError
        derived=describe({},blocks,n)
        if any(record[k]!=v for k,v in derived.items()):
            raise ValueError
    except (TypeError,KeyError,ValueError):
        raise ValueError("旧记录不完整，请核对来源与正文。") from None


def gather(fetch,pages=1,previous=()):
    url(pages)
    prior={}
    for record in previous:
        validate(record)
        prior[record["source"]]=record
    seen=set()
    for number in range(1,pages+1):
        links=list(listing(fetch(url(number)),number))
        if not links:
            raise ValueError("目录结构改变，停止读取。")
        for entry in links:
            path=entry["source"]
            if path in seen:
                continue
            seen.add(path)
            old=prior.get(path)
            if old and old["blocks"] and (old["title"],old["date"])==(entry["title"],entry["date"]):
                lines,images=old["blocks"],old["images"]
            else:
                lines,images=details(fetch(path),entry["title"],entry["date"])
            yield describe(entry,lines,images)


def reader():
    client=PublicReader(1.9)
    status,raw=client.request(HOST+"/robots.txt")
    if status!=200 or "<html" in raw.lower():
        raise ValueError("无法核对官网公开读取规则。")
    policy=RobotFileParser()
    policy.parse(raw.splitlines())
    client.delay=max(client.delay,policy.crawl_delay(UA) or 0)
    allowed={url(i) for i in range(1,11)}
    def fetch(link):
        if (not (link in allowed or link.startswith(HOST) and ITEM.fullmatch(link[len(HOST):]))
                or not policy.can_fetch(UA,link)):
            raise ValueError("仅限官网开放的活动目录和条目。")
        code,raw=client.request(link)
        if code!=200 or "安全验证" in raw or "当前环境异常" in raw:
            raise ValueError(f"读取中断，请核对官网状态（HTTP {code}）。")
        return raw
    return fetch


def save(rows,out):
    records=list(rows)
    for r in records:
        validate(r)
    if not records or len({r["source"] for r in records})!=len(records):
        raise ValueError("栏目记录为空或重复。")
    out.mkdir(parents=True,exist_ok=False)
    with (out/"书院目录.jsonl").open("x",encoding="utf8") as dest:
        for row in records:
            dest.write(json.dumps(row,ensure_ascii=False)+"\n")
    return Counter(r["kind"] for r in records)


def profile(rows,key,approved):
    """Editors explicitly choose reviewed previews within one headline series."""
    picks=set(approved)
    if key not in COLUMNS or len(picks)!=len(approved):
        raise ValueError("请选择不重复的同栏文章。")
    docs=[]
    for row in rows:
        if row["source"] in picks:
            validate(row)
            if row["column"]!=key or row["kind"]!="有正文":
                raise ValueError("请勿混合栏目、短信息和空白记录。")
            docs.append("# "+row["title"]+"\n"+"\n".join(row["blocks"]))
            picks.remove(row["source"])
    if picks:
        raise ValueError("找不到选定文章。")
    return voice.learn(docs,"预告")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pages",type=int,choices=range(1,11),default=1)
    p.add_argument("--out",type=Path,required=True,help="新的本地私有目录")
    p.add_argument("--previous",type=Path,help="旧的书院目录.jsonl，仅复用有文字、标题日期相同的记录")
    args=p.parse_args()
    if args.out.exists():
        p.error("请用新的输出目录。")
    previous=[json.loads(x) for x in args.previous.read_text(encoding="utf8").splitlines()] if args.previous else []
    print(dict(save(gather(reader(),args.pages,previous),args.out)))


if __name__=="__main__":
    main()
