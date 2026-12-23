"""Bounded, serial collector for public, attributed articles. No cookies, login or JS."""

import argparse
import hashlib
import json
import re
import subprocess
import time
from email import policy
from email.parser import BytesParser
from html import unescape
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit
from urllib.robotparser import RobotFileParser

from lxml import html

ROOT = Path(__file__).resolve().parents[1]
UA = "SQTPStyleStudy/1.0"
INTL = "https://www.intl.zju.edu.cn"
WX = "https://mp.weixin.qq.com"
PAPER = "https://www.thepaper.cn"
TIDE = "https://tidenews.com.cn"
COLUMN = "https://www.jintiankansha.com"
RULES = {
    COLUMN: r"/column/[A-Za-z0-9_-]+",
    TIDE: r"/tmh_news\.html",
    PAPER: r"/newsDetail_forward_\d+",
    INTL: r"/zh-hans/(?:news|node|researchnews)/\d+",
    WX: r"/s(?:/[A-Za-z0-9_-]{10,80})?",
}


def clean(text):
    return " ".join(text.split())


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def public_wx(link):
    """Keep stable article identifiers only. Never archive tracking or session parameters."""
    if not isinstance(link, str):
        return ""
    try:
        u = urlsplit(unescape(link.strip()))
    except ValueError:
        return ""
    if u.scheme not in ("https", "http") or u.netloc != "mp.weixin.qq.com":
        return ""
    if re.fullmatch("/s/[A-Za-z0-9_-]{10,80}", u.path):
        return WX + u.path
    params = parse_qs(u.query)
    keys = ["__biz", "mid", "idx", "sn"]
    if u.path != "/s" or not all(k in params and len(params[k]) == 1 for k in keys):
        return ""
    return WX + "/s?" + urlencode({k: params[k][0] for k in keys})


def html_part(archive):
    """Edge often declares UTF-8 in the document rather than in the MIME header."""
    snapshot = public_wx(archive.get("Snapshot-Content-Location", ""))
    for part in archive.walk():
        if part.get_content_type() != "text/html":
            continue
        location = part.get("Content-Location", "")
        src = public_wx(location) if location else snapshot
        if not src or (snapshot and snapshot != src):
            continue
        data = part.get_payload(decode=True)
        if not data:
            raise ValueError("单文件网页没有 HTML 正文")
        charset = part.get_content_charset()
        if not charset:
            tag = re.search(rb"<meta\b[^>]*?charset\s*=\s*[\"']?([a-z0-9_-]+)", data[:4096], re.I)
            charset = tag[1].decode("ascii") if tag else "utf-8-sig"
        if charset.lower() not in {
            "utf-8",
            "utf-8-sig",
            "utf8",
            "us-ascii",
            "gb18030",
            "gbk",
            "gb2312",
            "big5",
        }:
            raise ValueError("无法识别网页编码")
        try:
            raw = data.decode(charset)
        except (LookupError, UnicodeError) as exc:
            raise ValueError("无法识别网页编码") from exc
        if "\ufffd" in raw:
            raise ValueError("网页存在乱码，请核对编码")
        return raw, src
    raise ValueError("单文件网页没有可核对的微信原文地址")


def saved_page(path):
    """Read a browser's local page, without loading embedded assets or running scripts."""
    if path.suffix.lower() in {".mht", ".mhtml"}:
        archive = BytesParser(policy=policy.default).parsebytes(path.read_bytes())
        return html_part(archive)
    raw = path.read_text("utf-8-sig")
    if not raw.strip():
        raise ValueError("空页面")
    tree = html.fromstring(raw)
    urls = tree.xpath('//meta[@property="og:url"]/@content|//link[@rel="canonical"]/@href')
    src = next((public_wx(link) for link in urls if public_wx(link)), "")
    return raw, src


def article_links(raw):
    """Candidates for later source checks only. Never infer an account from an outgoing link."""
    tree = html.fromstring(raw)
    links = tree.xpath("//*[@href]/@href|//*[@data-link]/@data-link|//*[@data-url]/@data-url")
    urls = set()
    for link in links:
        try:
            url = public_wx(urljoin(WX + "/", link))
        except ValueError:
            continue
        if url:
            urls.add(url)
    return sorted(urls)


def local_markdown(path):
    """Accept explicitly attributed files supplied by the sample team."""
    raw = path.read_text("utf-8-sig")
    if not raw.startswith("---\n") or "\n---\n" not in raw[4:]:
        raise ValueError("Markdown 缺少来源标头")
    header, body = raw[4:].split("\n---\n", 1)
    meta = {}
    for line in header.splitlines():
        if not line.strip():
            continue
        name, sep, val = line.partition(":")
        if not sep or name.strip() in meta:
            raise ValueError("标头需每行一个不重复的键值对")
        meta[name.strip()] = val.strip()
    if not all(meta.get(k) for k in ("account", "title")):
        raise ValueError("缺少账号或标题")
    body = body.strip()
    if body.startswith("# " + meta["title"] + "\n"):
        body = body.split("\n", 1)[1].strip()
    if len(re.sub(r"\s", "", body)) < 80:
        raise ValueError("正文过短")
    category = meta.get("category")
    if category and category not in ("预告", "回顾", "通知", "其他"):
        raise ValueError("类型错误")
    item = dict(
        account=meta["account"],
        title=meta["title"],
        date=meta.get("date", ""),
        url=public_wx(meta.get("url", "")),
        kind="本地带标注 Markdown",
        body=body,
        id=digest(re.sub(r"\s", "", body))[:20],
        event_id=meta.get("event_id", ""),
        category=category or classify(meta["title"]),
        rights="仅供内部分析，未授权微调",
    )
    if category:
        item["reviewed_category"] = category
    return item


def usable(url):
    try:
        parsed = urlsplit(url)
    except ValueError:
        return False
    origin = f"{parsed.scheme}://{parsed.netloc}"
    if origin == COLUMN:
        return bool(
            re.fullmatch(RULES[COLUMN], parsed.path)
            and re.fullmatch(r"(page=\d+)?", parsed.query)
            and not parsed.fragment
        )
    if origin == TIDE:
        return bool(
            parsed.path == "/tmh_news.html"
            and re.fullmatch("id=[0-9a-f]{24}", parsed.query)
            and not parsed.fragment
        )
    return (
        origin in RULES
        and re.fullmatch(RULES[origin], parsed.path)
        and not parsed.fragment
        and (
            not parsed.query
            or (
                origin == WX
                and parsed.path == "/s"
                and re.fullmatch(
                    r"(?:__biz|mid|idx|sn)=[a-zA-Z0-9._=%+-]+(?:&(?:__biz|mid|idx|sn)=[a-zA-Z0-9._=%+-]+)*",
                    parsed.query,
                )
            )
        )
    )


def discover(raw, base):
    tree = html.fromstring(raw)
    urls = [
        urljoin(base, x).split("#")[0].replace("/index.php/zh-hans/", "/zh-hans/")
        for x in tree.xpath("//a/@href")
    ]
    return list(dict.fromkeys(u for u in urls if usable(u)))


def text(tree, xpath):
    return clean(" ".join(tree.xpath(xpath)))


def classify(title):
    if re.search("通知|公告|指南|公示|提醒|须知|安排", title):
        return "通知"
    if re.search("预告|报名|招募|招新|纳新|征集|邀你|邀您|将于|等你|即将", title):
        return "预告"
    if re.search("回顾|举行|召开|圆满|落幕|举办|荣获|斩获|开幕|闭幕|开班|获.*奖|纪实", title):
        return "回顾"
    return "其他"


def paper(tree, raw, url):
    # 公开转载页面同时保留出版账号与阅读原文链接；两者均不得靠标题猜测。
    authors = re.findall(r'"authorInfo":\{[^{}]*?"userId":(\d+),\s*"sname":"([^"]+)"', raw)
    if not authors or authors[0] != ("6899414", "浙江大学"):
        raise ValueError("非浙大澎湃号或无作者标注")
    nodes = tree.xpath('//div[starts-with(@class,"cententWrap__")]')
    title = text(tree, "//h1//text()")
    if not nodes or not title:
        raise ValueError("无正文或标题")
    root = nodes[0]
    src = root.xpath('.//a[contains(normalize-space(.),"阅读原文")]/@href')
    links = [
        re.sub("^http:", "https:", u)
        for u in src
        if re.match(r"^https?://mp[.]weixin[.]qq[.]com/s[/?]", u)
    ]
    if len(links) != 1 or not public_wx(links[0]):
        raise ValueError("无唯一微信原文链接")
    lines = [clean(x.text_content()) for x in root.xpath(".//p") if clean(x.text_content())]
    while lines and re.match("^(原标题[：:]|阅读原文|特别声明)", lines[-1]):
        lines.pop()
    for i, line in enumerate(lines):
        if i > len(lines) * 0.50 and re.match(
            r"^(内容来源|来源|文案|图文编辑|今日编辑|责任编辑|文字记者|文字整编|文字|终审|策划|摄影|图片来源|图片|审核)\s*[：:丨|]",
            line,
        ):
            lines = lines[:i]
            break
    body = "\n\n".join(lines)
    if len(re.sub(r"\s", "", body)) < 100:
        raise ValueError("正文过短或为图片稿")
    return dict(
        account="浙江大学",
        kind="浙江大学澎湃号附微信原文链接",
        publisher_id=authors[0][0],
        wechat_url=public_wx(links[0]),
        title=title,
        date=text(tree, "//time//text()")[:10],
        url=url,
        body=body,
        category=classify(title),
        image_count=len(root.xpath(".//img")),
        id=digest(re.sub(r"\s", "", body))[:20],
        rights="仅供内部分析，未授权微调",
    )


def parse(raw, url, *, allow_short=False):
    if not raw.strip():
        raise ValueError("空页面")
    if "当前环境异常" in raw or 'id="js_verify"' in raw:
        raise ValueError("需要人工验证")
    tree = html.fromstring(raw)
    if url.startswith(TIDE + "/"):
        account = text(tree, "//header/p/span//text()")
        if account != "浙江大学":
            raise ValueError("非浙大潮鸣号")
        nodes = tree.xpath('//div[@class="creator-platform-content"]')
        if not nodes:
            nodes = sorted(
                tree.xpath("//div[p and not(ancestor::header)]"),
                key=lambda n: len(clean(n.text_content())),
                reverse=True,
            )[:1]
        if not nodes:
            raise ValueError("无正文")
        title = text(tree, "//header/h1//text()")
        date = text(tree, "//header//time//text()")[:10]
        lines = [clean(x.text_content()) for x in nodes[0].xpath(".//p") if clean(x.text_content())]
        body = "\n\n".join(lines)
        if not title or len(re.sub(r"\s", "", body)) < 100:
            raise ValueError("无标题或正文过短")
        return dict(
            account=account,
            kind="浙江大学潮新闻发布页（未核微信）",
            url=url,
            title=title,
            date=date,
            body=body,
            category=classify(title),
            image_count=len(nodes[0].xpath(".//img")),
            id=digest(re.sub(r"\s", "", body))[:20],
            rights="仅供内部分析，未授权微调",
        )
    if url.startswith(PAPER + "/"):
        return paper(tree, raw, url)
    if url.startswith(WX + "/"):
        nodes = tree.xpath('//*[@id="js_content"]')
        title = text(tree, '//*[@id="activity-name"]//text()') or text(
            tree,
            '//*[contains(concat(" ",normalize-space(@class)," ")," rich_media_title ")]//text()',
        )
        account = text(tree, '//*[@id="js_name"]//text()') or text(
            tree, '//*[@id="profileBt"]//text()'
        )
        date = text(tree, '//*[@id="publish_time"]//text()')
        kind = "微信文章页"
    elif url.startswith(INTL + "/"):
        nodes = tree.xpath(
            '//*[contains(concat(" ",normalize-space(@class)," ")," field--name-body ")]'
        )
        title = text(tree, '//h1//*[contains(@class,"field--name-title")]//text()')
        date = text(tree, '//*[contains(@class,"node__meta")]/span//text()')
        account = ""
        kind = "高校官网转载"
    else:
        raise ValueError("不支持的来源")
    if not nodes or not title:
        raise ValueError("未发现标题或正文")
    root = nodes[0]
    for el in root.xpath(".//script|.//style|.//noscript"):
        el.drop_tree()
    # Preserve direct text before and after nested blocks, including Xiumi sections.
    for el in root.xpath(".//br|.//p|.//h1|.//h2|.//h3|.//li|.//section|.//div"):
        el.text = "\n" + (el.text or "")
        el.tail = "\n" + (el.tail or "")
    lines = [clean(s) for s in root.text_content().splitlines() if clean(s)]
    if kind == "高校官网转载":
        credit = "".join(lines[:2] + lines[-6:]).replace(" ", "")
        m = re.search(
            r"(?:[转摘]载自?|[来转]自|(?:图文|内容|文章|本文|信息|稿件)?来源)[：:「“]*(浙江大学(?:官方)?微信公众号)",
            credit,
        )
        if not m:
            raise ValueError("无明确的浙大官微来源")
        account = "浙江大学"
        lines = [
            s
            for s in lines
            if not re.search("来源[：:]|转载自|责任编辑|终审[：:]|图文编辑|浙江大学微信公众号", s)
        ]
    if not account:
        raise ValueError("来源账号未确认")
    body = "\n\n".join(lines).strip()
    if len(re.sub(r"\s", "", body)) < 80 and not allow_short:
        raise ValueError("有效正文不足80字")
    return dict(
        account=account,
        kind=kind,
        title=title,
        date=date,
        url=url,
        body=body,
        category=classify(title),
        image_count=len(root.xpath(".//img")),
        id=digest(re.sub(r"\s", "", body))[:20],
        rights="仅供内部分析，未授权微调",
    )


class PublicReader:
    def __init__(self, delay):
        self.delay = max(1.2, delay)
        self.last = 0
        self.rules = {}
        self.stopped = set()

    def request(self, url):
        time.sleep(max(0, self.last + self.delay - time.monotonic()))
        self.last = time.monotonic()
        p = subprocess.run(
            [
                "curl",
                "-q",
                "--proto",
                "=https",
                "--max-filesize",
                "5000000",
                "--max-time",
                "18",
                "-sS",
                "-A",
                UA,
                "-w",
                "%{http_code}",
                "--",
                url,
            ],
            capture_output=True,
            timeout=22,
        )
        if p.returncode:
            raise ValueError("网络错误 " + str(p.returncode))
        return int(p.stdout[-3:]), p.stdout[:-3].decode("utf8", "replace")

    def read(self, url):
        origin = "https://" + urlsplit(url).netloc
        if origin not in RULES or not (usable(url) or url == INTL + "/zh-hans/news"):
            raise ValueError("非允许页面")
        if origin in self.stopped:
            raise ValueError("该站点已暂停")
        if origin not in self.rules:
            status, raw = self.request(origin + "/robots.txt")
            if status not in [200, 404] or (status == 200 and "<html" in raw.lower()):
                self.stopped.add(origin)
                raise ValueError("未确认抓取规则")
            rules = RobotFileParser()
            rules.parse(raw.splitlines() if status == 200 else [])
            self.rules[origin] = rules
            self.delay = max(self.delay, rules.crawl_delay(UA) or 0)
        if not self.rules[origin].can_fetch(UA, url):
            raise ValueError("站点未允许抓取")
        code, raw = self.request(url)
        if code in (401, 403, 429) or "当前环境异常" in raw or 'id="js_verify"' in raw:
            self.stopped.add(origin)
            raise ValueError(f"站点要求验证或限流，暂停（HTTP {code}）")
        if code != 200:
            raise ValueError(f"HTTP {code}")
        return raw


def store(folder, item):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (item["id"] + ".json")
    if path.exists():
        return False
    path.write_text(json.dumps(item, ensure_ascii=False, indent=2), encoding="utf8")
    return True


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--urls", type=Path)
    p.add_argument("--discover-intl", action="store_true")
    p.add_argument("--account", required=True)
    p.add_argument(
        "--limit", type=int, help="网络默认每批 30 条，单批最多 120 条。本地默认读取全部"
    )
    p.add_argument("--start", type=int, default=1, help="去重后的起始序号，从 1 开始")
    p.add_argument("--delay", type=float, default=1.8)
    p.add_argument("--out", type=Path, default=ROOT / "private" / "collection")
    p.add_argument(
        "--saved",
        type=Path,
        help="Offline directory of saved WeChat HTML/MHTML, attributed Markdown or wechat.cjs 文章.json",
    )
    p.add_argument(
        "--follow-wx",
        action="store_true",
        help="Discover related public links on confirmed same-account pages only",
    )
    args = p.parse_args()
    if args.start < 1 or (args.limit is not None and args.limit < 1):
        p.error("起始序号和上限应为正数")
    if not re.fullmatch(r"[\w \-·]{1,64}", args.account):
        p.error("请使用有效的账号名")
    path = args.out / args.account
    path.mkdir(parents=True, exist_ok=True)
    reader = PublicReader(args.delay)
    urls = args.urls.read_text("utf-8-sig").splitlines() if args.urls else []
    if args.discover_intl:
        urls.extend(discover(reader.read(INTL + "/zh-hans/news"), INTL))
    urls = [public_wx(s) or s.strip() for s in urls if s.strip() and not s.startswith("#")]
    if args.saved:
        urls += sorted(
            f
            for f in args.saved.rglob("*")
            if f.suffix.lower() in (".htm", ".html", ".mht", ".mhtml", ".md")
            or f.name == "文章.json"
        )
    if not urls:
        p.error("未发现输入网址或本地文章")
    seen = set()
    remote = bool(args.urls or args.discover_intl)
    queue = list(dict.fromkeys(urls))[args.start - 1 :]
    limit = min(args.limit or 30, 120) if remote else args.limit or len(queue)
    candidate_file = path / "待核实链接.txt"
    candidates = (
        set(candidate_file.read_text("utf-8-sig").splitlines())
        if candidate_file.exists()
        else set()
    )
    candidates = {u for u in candidates if public_wx(u) == u and u}
    counts = {}
    known = {json.loads(f.read_text("utf8")).get("url") for f in (path / "articles").glob("*.json")}
    with (path / "log.jsonl").open("a", encoding="utf-8") as log:
        while queue and len(seen) < limit:
            url = queue.pop(0)
            if url in seen:
                continue
            seen.add(url)
            row = {
                "url": str(url)
                if isinstance(url, Path) or usable(url)
                else "不支持的地址（已省略）"
            }
            try:
                related = []
                if isinstance(url, Path):
                    size_limit = (
                        50_000_000 if url.suffix.lower() in {".mht", ".mhtml"} else 10_000_000
                    )
                    if url.is_symlink() or url.stat().st_size > size_limit:
                        raise ValueError("文件过大或为符号链接")
                    if url.suffix.lower() == ".md":
                        item = local_markdown(url)
                    elif url.suffix == ".json":
                        info = json.loads(url.read_text("utf-8-sig"))
                        if not isinstance(info, dict):
                            raise ValueError("文章格式有误")
                        if (
                            not all(
                                isinstance(info.get(k), str) and info[k].strip()
                                for k in ["title", "body", "account"]
                            )
                            or len(info["body"].strip()) < 80
                        ):
                            raise ValueError("未取得完整文章")
                        item = dict(
                            title=info["title"],
                            account=info["account"],
                            body=info["body"],
                            date=info.get("date", ""),
                            url=public_wx(info.get("url", "")),
                            category=classify(info["title"]),
                            image_count=len(info.get("images", [])),
                            kind="本地微信导出",
                            id=digest(re.sub(r"\s", "", info["body"]))[:20],
                            rights="仅供内部分析，未授权微调",
                        )
                    else:
                        raw, src = saved_page(url)
                        item = parse(raw, src or WX + "/s/local-article")
                        item["url"] = src
                        item["kind"] = "本地微信网页"
                        item["visible_account"] = item["account"]
                        related = article_links(raw)
                else:
                    if not usable(url):
                        raise ValueError("非允许页面")
                    if url in known and not args.follow_wx:
                        raise ValueError("缓存命中")
                    raw = reader.read(url)
                    item = parse(raw, url)
                if item["account"] != args.account:
                    raise ValueError("非目标账号")
                if item.get("url"):
                    known.add(item["url"])
                candidates.update(related)
                if args.follow_wx and str(url).startswith(WX + "/"):
                    queue.extend(
                        u for u in discover(raw, url) if u.startswith(WX + "/") and u not in seen
                    )
                row.update(
                    title=item["title"],
                    id=item["id"],
                    status="新增" if store(path / "articles", item) else "重复正文",
                )
            except (ValueError, TypeError, OSError, subprocess.TimeoutExpired) as exc:
                row["status"] = str(exc)[:100]
            counts[row["status"]] = counts.get(row["status"], 0) + 1
            print(row["status"], row.get("title", row["url"])[:60], flush=True)
            print(json.dumps(row, ensure_ascii=False), file=log, flush=True)
    if args.saved:
        pending = sorted(candidates - known)
        candidate_file.write_text("".join(u + "\n" for u in pending), encoding="utf8")
        print("另发现待核实的关联链接", len(pending), "仅列出，不自动采集或并入样例库")
    if queue:
        print(
            "本批未处理输入", len(queue), "条。固定列表可用 --start", args.start + len(seen), "继续"
        )
    print(counts)


if __name__ == "__main__":
    main()
