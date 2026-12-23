"""Prepare provenance-separated analysis sets; no raw text in the shareable report."""

import argparse
import csv
import json
import re
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .collect import classify, digest, public_wx
from .style import key, outline, profile


def dump(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def table(path, rows):
    # Do not turn untrusted strings into spreadsheet formulas.
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f).writerows(
            [
                [
                    "'" + v
                    if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@"))
                    else v
                    for v in row
                ]
                for row in rows
            ]
        )


CREDITS = re.compile(
    r"^(?:特别鸣谢|鸣谢|图文|文字|文案|文字整编|内容|来源|图片|摄影|插图|视频|活动策划|策划|绘制|设计|表情包|模版|模板|出品|今日编辑|编辑|责任编辑|审核|制作|排版|封面|供图|图片资料|图源|主编|文字记者|部分图片|素材|海报|视觉)[^，。？！]{0,10}?(?:[：:丨|]|来源于|来自)"
)
CUT = re.compile(
    r"^(?:精彩推荐|往期回顾|推荐阅读|延伸阅读|往期推荐|相关阅读|编辑团队|特别声明|阅读原文|点分享|原标题|[（(]转自浙江大学|版权声明)"
)
CONTACT = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)|[\w.+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}|https?://\S+")


def sanitize(body):
    rows = [p.strip() for p in body.splitlines() if p.strip()]
    keep = []
    for i, p in enumerate(rows):
        if i >= len(rows) * 0.45 and (CREDITS.match(p) or CUT.match(p)):
            break
        keep.append(CONTACT.sub("〔联系方式已移除〕", p))
    return "\n\n".join(keep)


def label(title, body=""):
    if re.search("指南|使用说明|须知", title):
        return "通知"
    if re.search("报名|招募|纳新|招新|征集", title) and not re.search("回顾|结束|圆满|结果", title):
        return "预告"
    if re.search(
        "现场直击|现场回顾|现场纪实|开学典礼|总有你的舞台|直击|分享成长|创新方案|校运会|成功现身|修文物|喜报|开幕",
        title,
    ):
        return "回顾"
    if re.search(
        "蔚蓝文化传媒中心|看展|校园开放日|相约|共赏|在等你|欢迎你来|开抢|创作者|征稿|音乐会门票|纳新|报名开启|马上开启|体验日|邀您|招募|即将开赛",
        title,
    ):
        return "预告"
    if re.search(
        "校历|攻略|在哪里自习|自习|上新|什么时候寄到|服务指南|暑期来|预约|常见问题|通知|小问号",
        title,
    ):
        return "通知"
    if re.search("活动时间|报名方式|活动地点|招募对象", body):
        return "预告"
    return classify(title)


def prepare(item):
    article = dict(item)
    article["body"] = sanitize(item["body"])
    article["outline"] = outline(article["body"])
    article["category"] = item.get("reviewed_category") or label(item["title"], article["body"])
    ref = public_wx(item.get("wechat_url", "")) or public_wx(item.get("url", ""))
    if item.get("wechat_url") and not ref:
        raise ValueError("微信原文地址无效")
    if ref:
        article["wechat_url"] = ref
        biz = parse_qs(urlsplit(ref).query).get("__biz", [""])[0]
        article["evidence"] = "原文长链可核账号" if biz else "原文短链，未核微信账号"
        if (
            article.get("kind") == "本地微信网页"
            and article.get("visible_account") == article["account"]
        ):
            article["evidence"] = "已核网页显示的发布账号"
        article["biz"] = biz
    elif item.get("kind") == "高校官网转载":
        article["evidence"] = "官网明示转载来源"
    elif item.get("kind", "").startswith("浙江大学潮新闻"):
        article["evidence"] = "同机构其他渠道，仅供对照"
    else:
        article["evidence"] = "用户提供，需核实来源"
    article["comparison_only"] = bool(
        item.get("comparison_only") or "其他渠道" in article["evidence"]
    )
    return article


def unique(items):
    selected = []
    dup = []
    for a in items:
        title = key(a["title"])
        content = key(a["body"])
        if len(content) < 75:
            dup.append([a["url"], "", "有效正文过短"])
            continue
        for b in selected:
            similar = (
                abs(len(content) - len(b["_clean"])) < 0.22 * len(content)
                and content[:16] == b["_clean"][:16]
                and SequenceMatcher(None, content, b["_clean"], autojunk=False).ratio() > 0.90
            )
            if (
                (title and title == b["_title"])
                or content == b["_clean"]
                or similar
                or (a.get("wechat_url") and a["wechat_url"] == b.get("wechat_url"))
            ):
                dup.append([a["url"], b["url"], "同题或正文重复"])
                break
        else:
            a.update(_title=title, _clean=content)
            selected.append(a)
    for item in selected:
        del item["_title"], item["_clean"]
    return selected, dup


def load_docs(path):
    path = Path(path)
    if path.is_dir():
        return [read(f) for f in sorted(path.glob("*.json"))]
    return [json.loads(s) for s in path.read_text(encoding="utf8").splitlines() if s.strip()]


def corpus(folder, out, account, title_file=None, other=None):
    docs = load_docs(folder)
    if other:
        docs += [dict(row, comparison_only=True) for row in load_docs(other)]
    if not docs or any(d.get("account") != account for d in docs):
        raise ValueError("需要同一个组织的文章，请检查账号或输入目录")
    docs = sorted((prepare(d) for d in docs), key=lambda d: d["date"], reverse=True)
    docs.sort(key=lambda d: 2 if d["comparison_only"] else 0 if d.get("wechat_url") else 1)
    biz = {d.get("biz") for d in docs if not d["comparison_only"] and d.get("biz")}
    if len(biz) > 1:
        raise ValueError("原文长链出现多个公众号标识，需人工拆分")
    cleaned, dups = unique(docs)
    primary = [d for d in cleaned if not d["comparison_only"]]
    if not primary:
        raise ValueError("无合格的主样本")
    titles = []
    if title_file:
        with open(title_file, encoding="utf-8-sig") as f:
            titles = [r["标题"] for r in csv.DictReader(f) if r.get("账号") == account]
        if not titles:
            raise ValueError("没有该账号的标题")
    title_set = {key(t) for t in titles}
    extra = [d for d in cleaned if d["comparison_only"]]
    cross = [d["id"] for d in cleaned if key(d["title"]) in title_set]
    for d in cleaned:
        d["catalog_match"] = d["id"] in cross
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for group, entries in [("primary", primary), ("comparison", extra)]:
        (out / (group + ".jsonl")).write_text(
            "".join(json.dumps(d, ensure_ascii=False) + "\n" for d in entries), encoding="utf8"
        )
    titles = titles or [d["title"] for d in primary]
    fitted = profile(account, titles, primary)
    fitted["sources"] = {
        "raw": len(docs),
        "unique": len(cleaned),
        "duplicates_or_short": len(dups),
        "primary": len(primary),
        "comparison": len(extra),
        "title_matches": cross,
        "evidence": dict(Counter(d["evidence"] for d in cleaned)),
        "modes_auto": dict(Counter(d["category"] for d in primary)),
    }
    dump(out / "profile.json", fitted)
    table(
        out / "来源索引.csv",
        [
            [
                "集合",
                "依据",
                "标题",
                "日期",
                "类型初筛",
                "有效字符",
                "官微目录同题",
                "来源",
                "微信链接",
                "编号",
            ]
        ]
        + [
            [
                "主样本" if d in primary else "独立对照",
                d["evidence"],
                d["title"],
                d["date"],
                d["category"],
                d["outline"]["chars"],
                "是" if d["catalog_match"] else "未匹配",
                d.get("url", ""),
                d.get("wechat_url", ""),
                d["id"],
            ]
            for d in cleaned
        ],
    )
    table(out / "排除记录.csv", [["原始页面", "保留版本", "原因"]] + dups)
    return fitted


def legacy(index, metrics, out):
    from .style import shapes

    stats = {x["url"]: x for x in read(metrics) if x["complete"] and x["blocks"] >= 3}
    with open(index, encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if r["页面来源"] == "蓝田学园"]
    docs, others = [], []
    for row in rows:
        url = row["链接"]
        if url not in stats:
            continue
        m = stats[url]
        target = others if m.get("other_source") else docs
        target.append(
            dict(
                account="蓝田学园",
                title=row["标题"],
                id=digest(url)[:20],
                category=m.get("category") or label(row["标题"]),
                title_shape=shapes(row["标题"])[:-1],
                kind="历史搜狐号结构统计",
                url=url,
                date=row["搜狐发布日期"],
                outline={
                    k: m[k]
                    for k in (
                        "blocks",
                        "chars",
                        "median",
                        "short",
                        "second_person",
                        "questions",
                        "numbered",
                    )
                },
            )
        )
    out = Path(out)
    fitted = profile("蓝田学园", [r["标题"] for r in rows], docs)
    fitted["sources"] = {
        "kind": "2017—2020 年搜狐号历史样本，当前微信原文未核验。标题按发布渠道统计，其他单位供稿的段落特征单列。",
        "titles": len(rows),
        "outlines": len(docs) + len(others),
        "primary_outlines": len(docs),
        "other_source_outlines": len(others),
    }
    dump(out / "profile.json", fitted)
    (out / "primary.jsonl").write_text(
        "".join(json.dumps(d, ensure_ascii=False) + "\n" for d in docs), encoding="utf8"
    )
    (out / "comparison.jsonl").write_text(
        "".join(json.dumps(d, ensure_ascii=False) + "\n" for d in others), encoding="utf8"
    )
    return fitted


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--account", required=True)
    p.add_argument("--titles", type=Path)
    p.add_argument("--other", type=Path)
    args = p.parse_args()
    stats = corpus(args.input, args.out, args.account, args.titles, args.other)
    print({k: v for k, v in stats.items() if k != "model"})
