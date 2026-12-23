"""Process user-supplied offline article files only. No credentials, remote assets or app access."""

import argparse
import json
import re
import subprocess
import tempfile
from collections import Counter
from datetime import date
from email import policy
from email.parser import BytesParser
from pathlib import Path

from lxml import html

from .collect import article_links, clean, digest, html_part, parse, saved_page
from .corpus import CONTACT, CREDITS, CUT, corpus, dump, label, load_docs, read, table
from .style import key, shapes

ARCHIVE = {".mhtml", ".mht"}
CREDIT = re.compile(
    r"^(?:文案|封面|排版|审核|责任编辑|今日编辑|图文|文字|摄影|编辑|出品|供稿|设计|策划|图片|来源|视频|初审|终审|执行编辑)\s*[:：丨|]"
)
CONTACT_LINE = re.compile(
    r"^(?:联络(?:人|方式)|联系(?:人|方式|电话)|咨询(?:方式|电话)|如有疑问|电话|邮箱|QQ群|客服|微信号)[：: ]*",
    re.I,
)
HIDDEN = r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden)\s*(?:!important)?\s*(?:;|$)"


def page_date(value):
    m = re.search(r"(20\d{2})[年./-](\d{1,2})[月./-](\d{1,2})(?:日|\b)", value)
    if not m:
        raise ValueError("未取到原文发布日期")
    return date(*map(int, m.groups())).isoformat()


def visible_root(raw):
    trees = html.fromstring(raw).xpath('//*[@id="js_content"]')
    if len(trees) != 1:
        raise ValueError("页面正文无法唯一确定")
    root = trees[0]
    for n in root.xpath(".//script|.//style|.//iframe|.//noscript|.//*[@hidden]|.//*[@style]"):
        if (
            n.tag in ("script", "style", "iframe", "noscript")
            or n.get("hidden") is not None
            or re.search(HIDDEN, n.get("style", ""), re.I)
        ):
            n.drop_tree()
    return root


def cleaned(body):
    lines = [clean(x) for x in body.splitlines() if x.strip()]
    out = []
    for i, line in enumerate(lines):
        if (
            CREDIT.match(line)
            or CUT.match(line)
            or re.fullmatch(r"THE\s+END|END|完", line, re.I)
            or (i >= len(lines) * 0.45 and CREDITS.match(line))
        ):
            break
        if CONTACT_LINE.match(line) and i >= len(lines) * 0.45:
            break
        if CONTACT.search(line) or re.search(r"(?<!\d)\d{7,}(?!\d)", line):
            continue
        out.append(line)
    while out and (
        re.fullmatch(r"[—\s-]*(?:THE\s+)?END[—\s-]*", out[-1], re.I)
        or re.fullmatch(
            r"(?:蓝田(?:学园)?(?:学生会)?[\u4e00-\u9fff]{1,15}(?:部|中心|团)|综合事务管理中心|蔚蓝文化传媒中心)",
            out[-1],
        )
    ):
        out.pop()
    return "\n\n".join(out)


def inline_styles(root):
    """Nearest inline declarations only. Never claim the exact editor schema or computed CSS."""
    attrs = ("font-size", "color", "text-align", "letter-spacing", "line-height", "padding")
    counters = {kind: {k: Counter() for k in attrs} for kind in ["body", "credits"]}
    ending = False
    for t in root.xpath(".//text()[normalize-space()]"):
        line = clean(str(t))
        p = t.getparent()
        if t.is_tail:
            p = p.getparent()
        if not line or p is None:
            continue
        if CREDIT.match(line):
            ending = True
        style = {}
        while p is not None:
            for part in p.get("style", "").split(";"):
                prop, _, v = part.partition(":")
                prop = prop.strip().lower()
                v = clean(v.lower())
                if prop not in attrs or not re.fullmatch(r"(?:[a-z0-9.,()#% +\-]{1,65})", v):
                    continue
                if prop == "color" and (
                    m := re.fullmatch(r"rgb\(\s*(\d{1,3}),\s*(\d{1,3}),\s*(\d{1,3})\s*\)", v)
                ):
                    v = "#" + "".join(f"{min(int(x), 255):02X}" for x in m.groups())
                if prop == "padding" and re.fullmatch(r"(?:0(?:px)?\s*){1,4}", v):
                    continue
                style.setdefault(prop, v)
            if p is root:
                break
            p = p.getparent()
        for k, v in style.items():
            counters["credits" if ending else "body"][k][v] += len(line)
    return {
        kind: {k: c.most_common(1)[0][0] for k, c in entries.items() if c}
        for kind, entries in counters.items()
    }


def recognize(root, archive, executable):
    """Use only the actual assigned image source, not an arbitrary attachment or external URL."""
    images = {
        str(p.get("Content-Location", "")): p
        for p in archive.walk()
        if p.get_content_type() in ("image/png", "image/jpeg", "image/webp", "image/gif")
        and p.get("Content-Location")
    }
    rows = []
    for n, img in enumerate(root.xpath(".//img"), 1):
        entry = dict(position=n, status="未内嵌", lines=[])
        rows.append(entry)
        if n > 35:
            entry["status"] = "超过单篇识别张数"
            continue
        part = images.get(img.get("src"))
        if part is None:
            continue
        data = part.get_payload(decode=True)
        if not data or len(data) > 15_000_000:
            entry["status"] = "文件为空或过大"
            continue
        try:
            p = subprocess.run(
                [str(executable)], input=data, capture_output=True, check=True, timeout=45
            )
            fragments = json.loads(p.stdout)
        except (subprocess.SubprocessError, ValueError, OSError):
            entry["status"] = "识别失败"
            continue
        for f in fragments:
            s = clean(f["text"])
            if (
                not s
                or CONTACT.search(s)
                or re.search(r"[\d -]{7,}|@|邮箱|联系[人方电]|QQ|电话|微信号", s, re.I)
            ):
                continue
            entry["lines"].append(dict(text=s, score=round(float(f["confidence"]), 3)))
        entry["status"] = "首帧待核" if part.get_content_type() == "image/gif" else "待核"
    return rows


def inspect_file(path, account, ocr=None):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 50_000_000:
        raise ValueError("不是普通文件或超过 50 MB")
    archive = None
    if path.suffix.lower() in ARCHIVE:
        archive = BytesParser(policy=policy.default).parsebytes(path.read_bytes())
        raw, url = html_part(archive)
    else:
        raw, url = saved_page(path)
    if not url:
        raise ValueError("缺少可核对的原文地址")
    a = parse(raw, url, allow_short=True)
    if a["account"] != account:
        raise ValueError("非目标账号")
    root = visible_root(raw)
    text = html.tostring(root, encoding="unicode")
    # Parse only visible text, leaving the account and title as independent requirements.
    for el in root.xpath(".//br|.//p|.//h1|.//h2|.//h3|.//li|.//section|.//div"):
        el.text = "\n" + (el.text or "")
        el.tail = "\n" + (el.tail or "")
    body = cleaned(root.text_content())
    n_images = len(root.xpath(".//img"))
    qualifies = len(key(body)) >= 75 and len(re.sub(r"\s", "", body)) >= 80
    mode = label(a["title"], body)
    if re.search("报名|招募|纳新|招新|征集", a["title"]):
        mode = "预告"
    if re.search("指南|使用说明|须知", a["title"]):
        mode = "通知"
    obs = dict(
        account=account,
        title=a["title"],
        date=page_date(a["date"]),
        source_time=a["date"],
        url=url,
        category=mode,
        picture_count=n_images,
        chars=len(re.sub(r"\s", "", body)),
        styles=inline_styles(root),
        related=[u for u in article_links(text) if u != url],
        kind="文字达标" if qualifies else ("图片或短稿" if n_images else "短稿"),
    )
    article = None
    pending = []
    if qualifies:
        article = dict(
            a,
            body=body,
            category=mode,
            kind="本地微信网页",
            date=obs["date"],
            visible_account=account,
            image_count=n_images,
            id=digest(re.sub(r"\s", "", body))[:20],
        )
    elif ocr and archive is not None and n_images:
        pending = recognize(root, archive, ocr)
    return obs, article, pending


def abstract(source, dest):
    """Share aggregates and anonymous shape vectors. Exclude text, contacts, raw URLs and OCR."""
    stats = read(source / "profile.json")
    stats["sources"] = {k: v for k, v in stats["sources"].items() if k not in ("title_matches",)}
    stats["sources"]["kind"] = (
        "本地公开文章页核对账号与发布时间。标题含图片稿，段落统计仅用可提取文字。"
    )
    dump(dest / "profile.json", stats)
    with (dest / "primary.jsonl").open("w", encoding="utf8") as f:
        for a in load_docs(source / "primary.jsonl"):
            row = {k: a[k] for k in ("account", "category", "id", "outline")}
            row["title_shape"] = shapes(a["title"])[:-1]
            print(json.dumps(row, ensure_ascii=False), file=f)


def run(files, account, out, ocr=None, labels=None):
    records = {}
    failed = []
    dest = Path(out)
    if dest.exists():
        raise ValueError("目录已存在，请保留旧版并指定新目录")
    if not files:
        raise ValueError("未找到离线网页")
    if labels is not None and (
        not isinstance(labels, dict)
        or any(v not in ("回顾", "预告", "通知", "其他") for v in labels.values())
    ):
        raise ValueError("类型标注格式有误")
    dest.mkdir(parents=True)
    for path in files:
        try:
            obs, article, pending = inspect_file(path, account, ocr)
        except (ValueError, OSError, TypeError) as exc:
            failed.append([path.name, str(exc)[:70]])
            continue
        uid = digest(obs["url"])[:16]
        if obs["url"] in records:
            failed.append([path.name, "重复原文地址"])
            continue
        if obs["url"] in (labels or {}):
            obs["category"] = labels[obs["url"]]
            obs["local_label"] = True
            if article:
                article["reviewed_category"] = obs["category"]
        records[obs["url"]] = obs
        if article:
            dump(dest / "articles" / (uid + ".json"), article)
        if pending:
            dump(
                dest / "图片待核" / (uid + ".json"),
                dict(title=obs["title"], url=obs["url"], images=pending),
            )
    table(dest / "待查.csv", [["本地文件", "原因"], *failed])
    rows = sorted(records.values(), key=lambda r: r["date"], reverse=True)
    titles = dest / "标题目录.csv"
    table(
        titles,
        [["账号", "标题", "日期", "微信原文", "类型初筛", "文本状态", "提取字符", "图片标签"]]
        + [
            [
                r[k]
                for k in (
                    "account",
                    "title",
                    "date",
                    "url",
                    "category",
                    "kind",
                    "chars",
                    "picture_count",
                )
            ]
            for r in rows
        ],
    )
    dump(dest / "来源与格式.json", rows)
    others = sorted({u for row in rows for u in row["related"]} - set(records))
    (dest / "关联候选.txt").write_text("".join(u + "\n" for u in others), encoding="utf8")
    if (dest / "articles").is_dir():
        corpus(dest / "articles", dest / "library", account, titles)
        abstract(dest / "library", dest / "reference")
    return dict(
        verified=len(rows),
        with_text=sum(r["kind"] == "文字达标" for r in rows),
        pending=len(failed),
        related=len(others),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--folder", type=Path, required=True)
    p.add_argument("--account", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--labels", type=Path, help="可选，文章网址到已校对类型的 JSON 对象")
    p.add_argument(
        "--ocr", action="store_true", help="macOS 上用 Vision 阅读已内嵌图片，文字只进待核目录"
    )
    a = p.parse_args()
    files = sorted(f for f in a.folder.iterdir() if f.suffix.lower() in ARCHIVE | {".html", ".htm"})
    with tempfile.TemporaryDirectory() as tmp:
        binary = None
        if a.ocr:
            binary = Path(tmp) / "recognize"
            subprocess.run(
                [
                    "swiftc",
                    "-module-cache-path",
                    str(Path(tmp) / "modules"),
                    str(Path(__file__).with_name("ocr.swift")),
                    "-o",
                    str(binary),
                ],
                check=True,
                timeout=150,
            )
        print(run(files, a.account, a.out, binary, read(a.labels) if a.labels else None))


if __name__ == "__main__":
    main()
