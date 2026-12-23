"""Read only public title listings, never members-only stories or snapshots."""

import argparse
import re
from pathlib import Path
from urllib.parse import urljoin

from lxml import html

from .collect import ROOT, PublicReader, clean, digest
from .corpus import table


def listings(raw, account):
    tree = html.fromstring(raw)
    if not clean(tree.findtext("head/title", "")).startswith(account + " - 公众号"):
        raise ValueError("专栏账号名不一致或页面不可用")
    titles = [
        clean(e.text_content())
        for e in tree.xpath('//*[contains(concat(" ",normalize-space(@class)," ")," item_title ")]')
    ]
    return [s for s in titles if s], set(tree.xpath("//a/@href"))


def main():
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("--account", default="浙江大学")
    cmd.add_argument("--column", default="PDYDArJMT0")
    cmd.add_argument("--pages", type=int, default=4)
    cmd.add_argument("--start", type=int, default=1)
    cmd.add_argument("--out", type=Path, default=ROOT / "private" / "titles.csv")
    args = cmd.parse_args()
    if not re.fullmatch("[a-zA-Z0-9_-]+", args.column):
        cmd.error("专栏标识无效")
    base = "https://www.jintiankansha.com/column/" + args.column
    if not 1 <= args.start <= 60:
        cmd.error("start 范围 1–60")
    url = base if args.start == 1 else base + "?page=" + str(args.start)
    seen = set()
    reader = PublicReader(4)
    rows = []
    for page in range(args.start, args.start + min(args.pages, 24)):
        try:
            raw = reader.read(url)
            titles, links = listings(raw, args.account)
        except ValueError as e:
            print("已停止，保留此前已读标题", e)
            if not rows:
                raise
            break
        before = len(seen)
        for rank, title in enumerate(titles, 1):
            key = digest(re.sub(r"\s", "", title))
            if key in seen:
                continue
            seen.add(key)
            rows.append([args.account, title, url, rank, "仅有标题"])
        print("page", page, "added", len(seen) - before, flush=True)
        if rows:
            temp = args.out.with_suffix(".part")
            table(temp, [["账号", "标题", "目录页", "页内顺序", "类型"], *rows])
            temp.replace(args.out)
        nxt = f"?page={page + 1}"
        if len(seen) == before or nxt not in links:
            break
        url = urljoin(base, nxt)
    print("共", len(rows), "条标题")


if __name__ == "__main__":
    main()
