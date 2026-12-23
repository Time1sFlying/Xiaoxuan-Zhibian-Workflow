"""Index public links from the Lantian College site separately from verified article pages."""

import argparse
import re
import subprocess
import time
from datetime import date
from html import unescape
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

from lxml import html

from .collect import ROOT, UA, clean, digest, public_wx
from .corpus import dump, read, table

ORIGIN = "http://lantian.zju.edu.cn"
SECTIONS = {
    "14459": "学园新闻",
    "14456": "精选视频",
    "14399": "红船快讯",
    "14378": "党建园地",
    "27366": "综合事务管理中心",
    "14416": "学业发展中心",
    "27359": "蔚蓝文化传媒中心",
    "xsh": "学生会",
    "yzhdyg": "团学活动",
    "14402": "班团风采",
    "14406": "素质拓展",
    "14401": "分团委学生团队",
    "14404": "志愿服务",
    "14405": "社会实践",
    "27360": "文体发展中心",
    "27364": "体育中心",
    "27365": "艺术团",
    "27367": "心理健康与权益服务中心",
    "14418": "学风建设",
    "14419": "专业引导",
    "xszzlhh": "蓝鹰计划",
    "14392": "学园文化",
    "yzs": "一流学习型社区",
    "14379": "团学园地",
    "14382": "学业园地",
    "14381": "学生事务",
    "jxtz": "军训通知",
}
PAGE = r"/ltoffice/20\d{2}/[01]\d[0-3]\d/c\d+a(\d+)/page\.htm"
LIST = r"/ltoffice/([a-z\d]+)/list(?:[2-9]|[1-9]\d)?\.htm"
IGNORE = r"公示|入围名单|获奖名单|评定结果|评选结果|公布.*名单|入选名单|补助|经济困难|困难生|奖学金|助学金|优秀学生干部|资格审查|处分|住宿安排|寝室分配|学籍|党员发展|家庭状况|学生信息|材料报送|党籍|入党积极分子|报销|排班表"
HINT = r"公众号|官微|微信推[文送]|推文|推送|阅读原文"
ARTICLE_LINK = r"https?://mp\.weixin\.qq\.com/s(?:/[A-Za-z0-9_-]{10,80}|\?[a-zA-Z0-9_=%&.+-]+)"


def allowed(url):
    if not isinstance(url, str) or not url.startswith(ORIGIN + "/"):
        return False
    u = urlsplit(url)
    if u.query or u.fragment or u.netloc != "lantian.zju.edu.cn":
        return False
    match = re.fullmatch(LIST, u.path)
    return bool(
        (match and match[1] in SECTIONS)
        or re.fullmatch(PAGE, u.path)
        or u.path in ("/robots.txt", "/ltoffice/")
    )


def fetch(url):
    if not allowed(url):
        raise ValueError("只读官方公开栏目")
    p = subprocess.run(
        [
            "curl",
            "-q",
            "--proto",
            "=http",
            "--http1.0",
            "--max-time",
            "9",
            "--max-filesize",
            "1800000",
            "--compressed",
            "-sS",
            "-A",
            UA,
            "-w",
            "%{http_code}",
            "--",
            url,
        ],
        capture_output=True,
        timeout=14,
    )
    code = p.stdout[-3:].decode("ascii", errors="ignore")
    s = p.stdout[:-3].decode("utf8", errors="replace")
    if code in ("401", "403", "429") or re.search("访问过于频繁|请完成验证|验证码验证|安全验证", s):
        raise PermissionError("站点要求验证或限流，已停止")
    if url.endswith("/robots.txt") and code == "404":
        return ""
    # A few WebPlus responses leave the connection open after sending the full document.
    if code != "200" or (p.returncode != 0 and not (p.returncode == 28 and "</html>" in s.lower())):
        raise ValueError(f"HTTP {code}, curl {p.returncode}, 未取得完整页面")
    return s


class Reader:
    def __init__(self):
        self.last = 0
        self.delay = 1.8
        self.rules = RobotFileParser()

    def start(self):
        raw = fetch(ORIGIN + "/robots.txt")
        if "<html" in raw.lower():
            raise ValueError("站点规则无法确认")
        self.rules.parse(raw.splitlines())
        self.delay = max(self.delay, self.rules.crawl_delay(UA) or 0)
        self.last = time.monotonic()

    def get(self, url):
        if not allowed(url) or not self.rules.can_fetch(UA, url):
            raise ValueError("未允许访问该页面")
        time.sleep(max(0, self.last + self.delay - time.monotonic()))
        self.last = time.monotonic()
        return fetch(url)


def catalog(raw, base, section):
    doc = html.fromstring(raw)
    label = clean(doc.findtext(".//title", ""))
    if not label or ("学园" not in doc.text_content() and "蓝田" not in label):
        raise ValueError("未识别学园页面")
    rows = []
    for item in doc.xpath('//li[contains(concat(" ",normalize-space(@class)," ")," news ")]'):
        a = item.xpath('.//span[contains(@class,"news_title")]/a[@href]')
        dt = clean(" ".join(item.xpath('.//span[contains(@class,"news_meta")]//text()')))
        if not a or not re.fullmatch(r"20\d\d-\d\d-\d\d", dt):
            continue
        a = a[0]
        title = clean(a.get("title") or a.text_content())
        link = urljoin(base, a.get("href"))
        canonical = public_wx(link)
        match = re.fullmatch(PAGE, urlsplit(link).path) if allowed(link) else None
        if not match and not canonical:
            continue
        rows.append(
            dict(
                date=dt,
                title=title,
                section=section,
                url=canonical or link,
                source=base,
                id=match[1] if match else digest(canonical)[:18],
            )
        )
    return rows


def sections(args):
    for code, label in SECTIONS.items():
        if args.sections and code not in args.sections:
            continue
        for i in range(1, args.pages + 1):
            yield code, label, i


def build(args):
    path = args.out
    path.mkdir(exist_ok=True, parents=True)
    reader = None
    results = {}
    cache = path / "lists"
    cache.mkdir(exist_ok=True)
    stop = set()
    for section, label, page in sections(args):
        if section in stop:
            continue
        suffix = str(page) if page > 1 else ""
        url = ORIGIN + f"/ltoffice/{section}/list{suffix}.htm"
        saved = cache / (section + ("-" + suffix if suffix else "") + ".json")
        try:
            if saved.is_file() and not args.refresh:
                rows = read(saved)
            else:
                if reader is None:
                    reader = Reader()
                    reader.start()
                raw = reader.get(url)
                rows = catalog(raw, url, label)
                dump(saved, rows)
                if f"/ltoffice/{section}/list{page + 1}.htm" not in raw:
                    stop.add(section)
            recent = [r for r in rows if r["date"] >= args.since]
            print(
                label,
                page,
                len(rows),
                "近期",
                len(recent),
                "直链",
                sum(bool(public_wx(r["url"])) for r in recent),
                flush=True,
            )
            if not recent or any(r["date"] < args.since for r in rows):
                stop.add(section)
            for row in recent:
                results.setdefault(row["id"], row)
            dump(
                path / "目录.json", sorted(results.values(), key=lambda r: r["date"], reverse=True)
            )
        except (ValueError, subprocess.TimeoutExpired) as e:
            stop.add(section)
            print(label, str(e), flush=True)
    print("合计", len(results))
    ordered = sorted(results.values(), key=lambda r: r["date"], reverse=True)
    dump(path / "目录.json", ordered)
    table(
        path / "蓝田官网目录.csv",
        [["日期", "栏目", "标题", "公开页面", "栏目地址"]]
        + [[r[k] for k in ["date", "section", "title", "url", "source"]] for r in ordered],
    )


def inspect_notice(raw, row):
    """Extract links and counts, never download attachments, contact details or lists."""
    doc = html.fromstring(raw)
    bodies = doc.xpath(
        '//div[contains(concat(" ",normalize-space(@class)," ")," wp_articlecontent ")]'
    )
    titles = doc.xpath('//h1[contains(@class,"arti_title")]')
    dates = doc.xpath('//span[contains(@class,"arti_update")]/text()')
    if not bodies or not titles or not dates or row["date"] not in dates[0]:
        raise ValueError("日期或文章版式不符")
    title = clean(titles[0].text_content())
    if re.search(IGNORE, title) or re.sub(r"\s|\u200b", "", title) != re.sub(
        r"\s|\u200b", "", row["title"]
    ):
        raise ValueError("标题需复核")
    body = bodies[0]
    for el in body.xpath(".//script|.//style|.//iframe|.//noscript"):
        el.drop_tree()
    content = clean(body.text_content().replace("\u200b", ""))
    urls = set()
    for href in body.xpath(".//a/@href|.//a/@data-url"):
        link = public_wx(urljoin(row["url"], href))
        if link:
            urls.add(link)
    for candidate in re.findall(ARTICLE_LINK, unescape(content)):
        link = public_wx(candidate)
        if link:
            urls.add(link)
    images = [img for img in body.xpath(".//img/@src") if img.startswith("/_upload/")]
    mentions = sorted(set(re.findall(HINT, content)))
    return dict(
        id=row["id"],
        url=row["url"],
        date=row["date"],
        title=title,
        section=row["section"],
        kind="蓝田学园官方网站",
        links=sorted(urls),
        mentions=mentions,
        images=len(images),
        qr_hint=bool(re.search("扫码|二维码|扫描下方", content)),
        paragraphs=sum(bool(clean(p.text_content())) for p in body.xpath(".//p")),
        chars=len(re.sub(r"\s", "", content)),
    )


def scan(args):
    path = args.out
    notices = []
    entries = {}
    reader = None
    cache = path / "pages"
    failures = []

    def add(url, row, where):
        item = dict(
            url=url,
            source=row["url"] if where == "正文" else row["source"],
            listed=row["date"],
            page_title=row["title"],
            section=row["section"],
            position=where,
            status="原账号、标题与发布日期待核",
        )
        entries.setdefault(url, []).append(item)

    for row in read(path / "目录.json"):
        if row["date"] < args.since or re.search(IGNORE, row["title"]):
            continue
        if link := public_wx(row["url"]):
            add(link, row, "栏目")
            continue
        if not re.fullmatch(r"\d+", row["id"]) or not allowed(row["url"]):
            continue
        saved = cache / (row["id"] + ".json")
        try:
            if saved.is_file() and not args.refresh:
                entry = read(saved)
            else:
                if reader is None:
                    reader = Reader()
                    reader.start()
                entry = inspect_notice(reader.get(row["url"]), row)
                dump(saved, entry)
        except (ValueError, subprocess.TimeoutExpired) as exc:
            failures.append(dict(url=row["url"], reason=str(exc)))
            print("待核", row["id"], str(exc), flush=True)
            continue
        notices.append(entry)
        for link in entry["links"]:
            add(link, row, "正文")
        print(row["id"], entry["images"], entry["mentions"], len(entry["links"]), flush=True)
    dump(path / "来源线索.json", entries)
    dump(path / "官网分析.json", notices)
    dump(path / "未处理.json", failures)
    table(
        path / "公众号候选.csv",
        [["候选链接", "出处", "官网日期", "官网页面标题", "栏目", "位置", "状态"]]
        + [
            [
                item[k]
                for k in ["url", "source", "listed", "page_title", "section", "position", "status"]
            ]
            for records in entries.values()
            for item in records
        ],
    )
    table(
        path / "官网活动.csv",
        [
            [
                "官网日期",
                "栏目",
                "标题",
                "官网链接",
                "来源",
                "段落数",
                "字符数",
                "图片数",
                "公众号链接数",
            ]
        ]
        + [
            [
                r[k]
                for k in [
                    "date",
                    "section",
                    "title",
                    "url",
                    "kind",
                    "paragraphs",
                    "chars",
                    "images",
                ]
            ]
            + [len(r["links"])]
            for r in notices
        ],
    )
    print(f"官网页面 {len(notices)}，待核 {len(failures)}，不同公众号链接 {len(entries)}，仅做候选")


def links(cache, dest, since, verified=None, seeds=None):
    """Offline join. A listing date is not an article date. Never promote an outgoing link."""
    from collections import defaultdict
    from html import escape

    dest = Path(dest)
    listings = defaultdict(list)
    files = sorted((Path(cache) / "lists").glob("*.json"))
    if not files:
        raise ValueError("请先收集栏目目录")
    for f in files:
        for row in read(f):
            url = public_wx(row.get("url"))
            if not url or not allowed(row.get("source")):
                continue
            date.fromisoformat(row["date"])
            listings[url].append(row)
    provided = set()
    if seeds:
        for line in Path(seeds).read_text("utf-8-sig").splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            url = public_wx(line)
            if not url:
                raise ValueError("请只提供公众号公开原文链接")
            provided.add(url)
    known = {}
    for row in read(verified) if verified else []:
        url = public_wx(row.get("url"))
        if row.get("account") != "蓝田学园" or not url or not row.get("title") or url in known:
            raise ValueError("存在账号不符、地址或标题缺失、重复的核验记录")
        date.fromisoformat(row["date"])
        known[url] = row
    header = [
        "原文日期",
        "官网列出日期",
        "标题",
        "公众号原文",
        "核验状态",
        "类别",
        "可用字数",
        "图片标签数",
        "来源栏目",
        "来源页",
        "项目材料提供",
    ]
    rows = []
    past = []
    confirmed = []
    pending = []
    for url in sorted(set(listings) | provided | set(known)):
        refs = sorted(listings.get(url, []), key=lambda item: item["date"], reverse=True)
        article = known.get(url, {})
        listed = refs[0]["date"] if refs else ""
        title = article.get("title") or (refs[0]["title"] if refs else "材料中的链接")
        status = "已核对蓝田学园 · " + article["kind"] if article else "待核对账号与原文"
        row = [
            article.get("date", ""),
            listed,
            clean(title),
            url,
            status,
            article.get("category", ""),
            article.get("chars", ""),
            article.get("picture_count", ""),
            "、".join(sorted({r["section"] for r in refs})),
            "\n".join(sorted({r["source"] for r in refs})),
            "是" if url in provided else "",
        ]
        if (row[0] or listed) and (row[0] or listed) < since:
            past.append(row)
            continue
        rows.append(row)
        (confirmed if article else pending).append(row)
    for group in (rows, confirmed, pending, past):
        group.sort(key=lambda row: row[0] or row[1], reverse=True)
    table(dest / "蓝田学园推文索引.csv", [header, *rows])
    table(dest / "较早的栏目链接.csv", [header, *past])
    for name, group in [("已核验原文", confirmed), ("待核验", pending)]:
        (dest / (name + ".txt")).write_text(
            "".join(row[3] + "\n" for row in group), encoding="utf8"
        )
    related = {public_wx(link) for item in known.values() for link in item.get("related", [])}
    related = sorted(related - set(known) - set(listings) - provided - {""})
    (dest / "文内关联候选.txt").write_text("".join(u + "\n" for u in related), encoding="utf8")
    lines = [
        "# 蓝田学园公众号原文索引",
        "",
        f"从 {since} 起，共有 {len(confirmed)} 篇核对过页面账号、标题和发布时间，另有 {len(pending)} 个候选链接。仅覆盖保存的官网栏目和项目提供的材料，不能代表完整发文记录。",
        "",
        "核对过的条目按原文时间排序。待核验条目只标官网列出时间。主表保留两种日期，原文日期优先。文内跳转到其他文章的链接单独列出。",
        "",
    ]
    for heading, group in [("已核验原文", confirmed), ("待核验候选", pending)]:
        lines += ["## " + heading, ""]
        for row in group:
            title = (
                escape(row[2], quote=False)
                .replace("\\", "\\\\")
                .replace("[", "\\[")
                .replace("]", "\\]")
            )
            note = (
                (
                    " · "
                    + row[5]
                    + (" · 图片或短稿，未放入正文库" if known[row[3]]["kind"] != "文字达标" else "")
                )
                if row[0]
                else ""
            )
            when = row[0] or ("官网 " + row[1] if row[1] else "未标日期")
            lines.append(f"- {when}　[{title}]({row[3]}){note}")
        lines.append("")
    (dest / "近期推文.md").write_text("\n".join(lines), encoding="utf8")
    return dict(
        cached_pages=len(files),
        listed=len(listings),
        recent=len(rows),
        verified=len(confirmed),
        pending=len(pending),
        older=len(past),
        related=len(related),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("task", choices=["catalog", "pages", "links"])
    p.add_argument(
        "--since", type=lambda v: date.fromisoformat(v).isoformat(), default="2025-09-01"
    )
    p.add_argument("--out", type=Path, default=ROOT / "private" / "蓝田近期")
    p.add_argument("--export", type=Path, help="links 的输出目录，默认写入缓存下的索引目录")
    p.add_argument("--verified", type=Path, help="offline 生成的来源与格式.json")
    p.add_argument("--seeds", type=Path, help="材料里的公众号原文，每行一条")
    p.add_argument("--refresh", action="store_true")
    p.add_argument("--sections", choices=list(SECTIONS), nargs="+")
    p.add_argument("--pages", type=int, choices=range(1, 11), default=1)
    args = p.parse_args()
    if args.task == "links":
        print(
            links(args.out, args.export or args.out / "索引", args.since, args.verified, args.seeds)
        )
    else:
        (build if args.task == "catalog" else scan)(args)


if __name__ == "__main__":
    main()
