"""Read the public ZJU club index. Never follow external redirects, log in or fetch images."""
import argparse
import csv
from datetime import date
from html import escape
import json
from pathlib import Path
import re
import time
from urllib.robotparser import RobotFileParser
from lxml import html

from .collect import UA, clean, digest, public_wx
from .editorial import INTERNAL

HOST = "https://tyys.zju.edu.cn"
INDEX = HOST + "/redir.php?catalog_id=172452"
HISTORY = HOST + "/redir.php?catalog_id=54"
# Use the matching title as well as the host and path. The page cap also
# prevents callers from accidentally reading the same last page indefinitely.
CATALOGS = {
    INDEX: ("社团风采", 10),
    HISTORY: ("社团风采", 5),
    HOST + "/redir.php?catalog_id=185495": ("工作坊、艺术小旅行、展览", 5),
    HOST + "/redir.php?catalog_id=185494": ("演出、讲座", 12),
    HOST + "/redir.php?catalog_id=185496": ("竞赛、学长带你玩艺术", 1),
}
ENTRY = re.compile(r"(?:\./|/)?redir\.php\?catalog_id=\d+&object_id=(\d{3,9})")
TYPES = ("微信链接", "站内文字", "待核")
MAX_PAGES = max(n for _, n in CATALOGS.values())


def canonical(url):
    """A few directory records concatenate two identical short URLs."""
    url = url.strip()
    repeated = re.fullmatch(r"(https://mp\.weixin\.qq\.com/s/[\w-]{10,80})\1", url)
    return public_wx(repeated[1] if repeated else url), bool(repeated)


def decode(raw):
    codec = "gb18030" if re.search(rb"(?i)charset\s*=\s*[\"']?gb(?:k|2312|18030)", raw[:650]) else "utf8"
    return html.fromstring(raw.decode(codec, errors="replace"))


def listing(raw, catalog=INDEX):
    if catalog not in CATALOGS:
        raise ValueError("栏目地址无效")
    page = decode(raw)
    if CATALOGS[catalog][0] not in page.xpath("string(//title)"):
        raise ValueError("栏目不匹配")
    result = []
    for a in page.xpath("//a[@href]"):
        m = ENTRY.fullmatch(a.get("href"))
        if not m or ("catalog_id="+catalog.split("=")[-1]+"&") not in a.get("href"):
            continue
        title = clean(a.xpath('string(.//p[@class="title"])'))
        month = clean(a.xpath('string(.//p[@class="y"])'))
        day = clean(a.xpath('string(.//p[@class="d"])'))
        if not title or "\ufffd" in title or not re.fullmatch(r"\d{4}-\d\d",month) or not day.isdigit():
            continue
        stamp = date.fromisoformat(month + "-" + day.zfill(2)).isoformat()
        result.append(dict(id=m[1], title=title, date=stamp, source=catalog+"&object_id="+m[1]))
    if not result:
        raise ValueError("未找到完整的栏目条目，未把错误页当正文")
    return result


def article(raw, *, bulletin=False):
    paragraphs = []
    page = decode(raw)
    selector = "wp_articlecontent" if bulletin else "article-content"
    regions = page.xpath('//div[contains(concat(" ",normalize-space(@class)," "),$selector)]',
                         selector=" "+selector+" ")
    if len(regions) != 1:
        return []
    region = regions[0]
    for node in region.xpath(".//script|.//style|.//iframe|.//noscript"):
        node.drop_tree()
    rows = region.xpath(".//p[not(.//p)]|.//div[not(.//div or .//p) and not(ancestor::p)]")
    for p in (rows or [region]):
        content = clean(p.text_content())
        if ((re.search("[一-鿿]",content) or (bulletin and re.search(r"\d{1,2}[:：]\d\d",content)))
                and not INTERNAL.search(content)
                and not re.search(r"^((图片|图文|作者|编辑|摄影|审核|排版|责任编辑|供稿)[丨|：:]|点击|扫码|附件)", content)):
            paragraphs.append(content)
    return paragraphs if sum(len(s) for s in paragraphs) >= (40 if bulletin else 140) else []


def record(index, code, raw=b"", location="", *, corrected=False):
    link, repeated = canonical(location) if code in (301,302,307,308) else ("",False)
    blocks = article(raw) if code == 200 and raw else []
    category = TYPES[0] if link else TYPES[1] if blocks else TYPES[2]
    note = ("由栏目跳转，未核发布账号，未读取微信正文" if link else
            "官网站内文字，已排除图片和页脚，发布账号待核" if blocks else "未取得可用文字或有效微信地址")
    if repeated or corrected:
        note += "。原跳转地址重复两遍，已取其中一份"
    return dict(index, kind=category, wechat=link, blocks=blocks, note=note,
                fingerprint=digest(re.sub(r"\s+","","".join(blocks))) if blocks else "")


class PublicIndex:
    """Serial GETs on one host. Returned destinations are data only."""
    def __init__(self, catalog=INDEX):
        if catalog not in CATALOGS:
            raise ValueError("栏目地址无效")
        self.path = catalog[len(HOST):]
        self.delay = 1.6
        self.last = 0
        code, raw, _ = self.request("/robots.txt")
        if code not in (200,404) or (code == 200 and b"<html" in raw.lower()):
            raise ValueError("无法核实公开栏目的抓取规则")
        self.rules = RobotFileParser()
        self.rules.parse(raw.decode("utf8", "ignore").splitlines() if code == 200 else [])
        self.delay = max(self.delay, self.rules.crawl_delay(UA) or 0)

    def request(self, path):
        import subprocess
        if path != "/robots.txt":
            suffix = path[len(self.path):]
            if not path.startswith(self.path) or not re.fullmatch(r"(?:&(?:page=\d{1,2}|object_id=\d{3,9}))?", suffix):
                raise ValueError("只读取公开栏目和其站内条目")
        url = HOST+path
        if path != "/robots.txt" and not self.rules.can_fetch(UA, url):
            raise ValueError("栏目未开放读取")
        time.sleep(max(0, self.last+self.delay-time.monotonic()))
        self.last=time.monotonic()
        response = subprocess.run(
            ["curl","-q","--proto","=https","-sS","-A",UA,"--max-filesize","1500000",
             "--max-time","18","-w","\n%{http_code}|%{redirect_url}","--",url],
            timeout=22, capture_output=True)
        if response.returncode:
            raise ValueError("公开栏目暂时无法连接")
        raw, status = response.stdout.rsplit(b"\n",1)
        num, location = status.decode("utf8","replace").split("|",1)
        code = int(num)
        if code in (401,403,429) or code >= 500:
            raise ValueError("公开栏目不可用，已暂停")
        return code,raw,location

    def __call__(self, target):
        return self.request(self.path+target)


def collect(fetch, pages, previous=(), *, catalog=INDEX):
    """Fetch only new or changed entries. Always refresh requested index pages."""
    if catalog not in CATALOGS:
        raise ValueError("栏目地址无效")
    if not 1 <= pages <= CATALOGS[catalog][1]:
        raise ValueError("请选择栏目范围内的页数")
    known = {row["id"]:row for row in previous}
    if any(row["source"] != catalog+"&object_id="+row["id"] for row in known.values()):
        raise ValueError("请使用同一栏目的记录增量更新")
    seen = set()
    for n in range(pages):
        status, body, _ = fetch("&page="+str(n) if n else "")
        if status != 200:
            raise ValueError("无法读取公开栏目")
        for item in listing(body, catalog):
            key=item["id"]
            if key in seen:
                continue
            seen.add(key)
            old=known.get(key)
            if (old and old.get("kind") in TYPES[:2] and
                    all(old.get(k)==v for k,v in item.items())):
                continue
            known[key]=record(item,*fetch("&object_id="+key))
    return sorted(known.values(),key=lambda r:r["date"],reverse=True)


def csv_cell(s):
    return "'"+s if s.lstrip().startswith(("=", "+", "-", "@")) else s


def export(rows, out):
    rows=list(rows)
    if len({r["id"] for r in rows})!=len(rows):
        raise ValueError("重复栏目 ID")
    # A previous index must not be able to inject external URLs into the reading page.
    for item in rows:
        if (not re.fullmatch(r"\d{3,9}",item["id"]) or not re.fullmatch(r"\d{4}-\d\d-\d\d",item["date"]) or item["source"] not in {u+"&object_id="+item["id"] for u in CATALOGS}
                or item["kind"] not in TYPES or public_wx(item["wechat"]) != item["wechat"]
                or bool(item["wechat"]) != (item["kind"] == TYPES[0])
                or bool(item["blocks"]) != (item["kind"] == TYPES[1])
                or (item["blocks"] and item["fingerprint"] != digest(re.sub(r"\s+", "", "".join(item["blocks"]))))):
            raise ValueError("栏目或原文地址有误")
    channels = {url:("早期" if url==HISTORY else "")+info[0] for url,info in CATALOGS.items()}
    return _catalog_files(rows, out, channels, lambda row:row["source"].split("&object_id=")[0])


def _catalog_files(rows, out, channels, channel_for, *, label="社团风采", site="浙大体艺部网站",
                   examples="「黑白剧社」「球」「纳新」或「手工纸」"):
    """Write only after the calling reader has validated its own URLs and evidence."""
    out=Path(out)
    out.mkdir(parents=True, exist_ok=False)
    def dump(name, items):
        (out/name).write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in items),encoding="utf8")
    dump("栏目记录.jsonl",rows)
    links=list(dict.fromkeys(item["wechat"] for item in rows if item["wechat"]))
    (out/"微信原文链接.txt").write_text("".join(u+"\n" for u in links),encoding="utf8")
    readable={r["fingerprint"]:r for r in rows if r["kind"]==TYPES[1] and r["blocks"] and r["fingerprint"]}
    dump("官网文字.jsonl",readable.values())
    with (out/"社团活动目录.csv").open("w",encoding="utf-8-sig",newline="") as stream:
        w=csv.writer(stream)
        w.writerow(["栏目日期","标题","证据","可读段数","微信公众号原链","目录出处","核对说明"])
        for r in rows:
            w.writerow([r["date"],csv_cell(r["title"]),r["kind"],len(r["blocks"]),r["wechat"],r["source"],r["note"]])
    counts = {k:sum(r["kind"]==k for r in rows) for k in TYPES}
    index=(Path(__file__).with_name("club_index.html")).read_text(encoding="utf8")
    index=index.replace("{{NAME}}",escape(label)).replace("{{SITE}}",escape(site)).replace("{{SEARCH}}",escape(examples))
    included = [u for u in channels if any(channel_for(r)==u for r in rows)]
    links_html = "　".join('<a href="'+escape(u)+'" target="_blank" rel="noreferrer noopener">'+
                          escape(channels[u])+' ↗</a>' for u in included)
    options = "".join('<option value="'+str(i)+'">'+escape(channels[u])+'</option>' for i,u in enumerate(included))
    index=(index.replace("{{CHANNELS}}",links_html).replace("{{OPTIONS}}", options)
           .replace("{{SINGLE}}", "hidden" if len(included) < 2 else "")
           .replace("{{LINKS}}",str(len(links))).replace("{{BODIES}}",str(len(readable))))
    entries = []
    for i,r in enumerate(rows):
        url = r["wechat"] or r["source"]
        title = escape(r["title"])
        link = f'<a href="{escape(url)}" target="_blank" rel="noopener noreferrer">{title} ↗</a>'
        length = len("".join(r["blocks"]))
        body = "".join("<p>"+escape(x)+"</p>" for x in r["blocks"])
        notice = '<small>'+escape(r["note"])+'</small>'
        item = (f'<details><summary>{title}<b>展开 {length} 字</b></summary>'+notice+body+
                f'<p><a href="{escape(r["source"])}" target="_blank" rel="noopener noreferrer">查看官网 ↗</a></p></details>'
                if body else link+notice)
        channel = included.index(channel_for(r))
        entries.append(f'<article data-group="{TYPES.index(r["kind"])}" data-channel="{channel}"><aside>{escape(r["date"])}<em>{escape(r["kind"])}</em></aside><div>{item}</div></article>')
    (out/"社团活动目录.html").write_text(index.replace("{{COUNT}}",str(len(rows))).replace("{{ENTRIES}}","\n".join(entries)),encoding="utf8")
    return dict(栏目记录=len(rows),去重链接=len(links),去重站内文字=len(readable),分类=counts)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--pages",type=int,choices=range(1,MAX_PAGES+1),default=1)
    options = {k.split("=")[-1]:k for k in CATALOGS}
    parser.add_argument("--catalog", choices=options, default="172452", help="栏目编号，54 为早期社团风采")
    parser.add_argument("--previous",type=Path,help="上一次的栏目记录.jsonl，跳过相同条目")
    args=parser.parse_args()
    if args.out.exists():
        parser.error("请选择一个新的输出目录")
    previous = [json.loads(line) for line in args.previous.read_text(encoding="utf8").splitlines()] if args.previous else []
    catalog = options[args.catalog]
    if args.pages > CATALOGS[catalog][1]:
        parser.error("超过该栏目已核实的页数")
    print(export(collect(PublicIndex(catalog),args.pages,previous,catalog=catalog),args.out))
