"""Make a local reading copy of a provenance-checked corpus. Never feed it back as new data."""

import argparse
import html
import re
from pathlib import Path
from urllib.parse import urlsplit

from .collect import public_wx, usable
from .corpus import load_docs, read


def plain(value):
    return re.sub(r"([\\`*_{}\[\]#|!])", r"\\\1", html.escape(str(value), quote=False))


def export(source, dest):
    source, dest = Path(source), Path(dest)
    stats = read(source / "profile.json")["stats"]
    sections = []
    for key, label in [("primary", "主样本"), ("comparison", "独立对照")]:
        if not (source / (key + ".jsonl")).exists():
            continue
        rows = load_docs(source / (key + ".jsonl"))
        if any(d.get("account") != stats["account"] or not d.get("body") for d in rows):
            raise ValueError("只接受同一组织的完整正文，不能把结构统计当作正文")
        sections.append((label, rows))
    dest.mkdir(parents=True, exist_ok=False)
    links = {}
    index = [
        "# " + plain(stats["account"]) + " · 公开稿阅读目录",
        "",
        "只供组内核对。下列文本来自公开页面，保留原始分段，已初步清理署名与联系方式。可能仍含个人信息。请打开来源核实，勿对外发布、复制为新稿或作为审核通过的微调数据。",
        "",
    ]
    i = 0
    for label, rows in sections:
        index.extend(["## " + label + " · " + str(len(rows)) + " 篇", ""])
        for d in rows:
            i += 1
            name = f"{i:03}.md"
            meta = " · ".join(
                plain(s)
                for s in [label, d.get("date", ""), d.get("category", ""), d.get("evidence", "")]
                if s
            )
            url = d.get("url", "")
            original = public_wx(d.get("wechat_url", ""))
            anchor = []
            if url and usable(url) and urlsplit(url).scheme == "https":
                anchor.append("[来源页面](" + url + ")")
            if original:
                links[original] = None
                anchor.append("[微信原文链接](" + original + ")")
            title = plain(d["title"])
            index.append("- [" + title + "](" + name + ") · " + meta)
            page = [
                "# " + title,
                "",
                meta,
                "",
                " · ".join(["[返回目录](目录.md)", *anchor]),
                "",
                "> 这是已清理的历史参考文本。分段以可读页面为准，未还原秀米组件。",
                "",
            ]
            page.extend(plain(p.strip()) for p in d["body"].splitlines() if p.strip())
            (dest / name).write_text("\n\n".join(s for s in page if s) + "\n", encoding="utf-8")
        index.append("")
    (dest / "目录.md").write_text("\n".join(index) + "\n", encoding="utf-8")
    (dest / "微信原文链接.txt").write_text("".join(link + "\n" for link in links), encoding="utf-8")
    return i, len(links)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--library", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    print("整理正文数、微信链接数", export(a.library, a.out))
