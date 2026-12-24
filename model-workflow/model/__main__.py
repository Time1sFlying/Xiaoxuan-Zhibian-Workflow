import json
from argparse import ArgumentParser
from pathlib import Path

from .corpus import dump, read
from .materials import intake
from .review import check
from .studio import STAGES, brief, package


def main():
    p = ArgumentParser(description="校宣智编 · 本地模型联调")
    sub = p.add_subparsers(dest="op", required=True)
    c = sub.add_parser("intake", help="提取资料与冲突，需人工确认")
    c.add_argument("files", nargs="+", type=Path)
    c.add_argument("--out", required=True, type=Path)
    for op in ("brief", "finish", "check"):
        c = sub.add_parser(op)
        c.add_argument("--facts", type=Path, required=True)
        if op != "check":
            c.add_argument("--library", type=Path)
            c.add_argument("--out", required=True, type=Path)
        if op == "brief":
            c.add_argument("--stage", choices=STAGES, default="retrieval")
            c.add_argument("--previous", type=Path)
            c.add_argument("--feedback", default="")
            c.add_argument("--only", nargs="+")
        else:
            c.add_argument("--answer", type=Path, required=True)
            if op == "finish":
                c.add_argument("--art", type=Path, help="本地 PNG 或 JPG，提供后同时生成海报与封面")
                c.add_argument("--article-only", action="store_true", help="保留主图，仅排推文")
                c.add_argument("--theme", type=Path)
                c.add_argument("--svg-only", action="store_true")
                c.add_argument("--request", type=Path, required=True)
                c.add_argument("--provider", default="人工导入")
    a = p.parse_args()
    try:
        if a.op == "intake":
            data = intake(a.files)
            dump(a.out, data)
            print("缺项", data["missing"], "冲突", data["conflicts"], "警告", data["warnings"])
        elif a.op == "brief":
            req = brief(
                read(a.facts),
                a.library,
                a.out,
                stage=a.stage,
                previous=read(a.previous) if a.previous else None,
                feedback=a.feedback,
                only=a.only,
            )
            print(a.out / "交给Codex.md", "参考样本", len(req["input"]["references"]))
        elif a.op == "check":
            report = check(read(a.facts), read(a.answer))
            print(json.dumps(report, ensure_ascii=False, indent=2))
            if report["errors"]:
                raise SystemExit(1)
        else:
            r = package(
                read(a.facts),
                read(a.answer),
                read(a.request),
                a.out,
                a.library,
                a.provider,
                art=a.art,
                theme=read(a.theme) if a.theme else None,
                posters=bool(a.art) and not a.article_only,
                png=not a.svg_only,
            )
            print(r["state"], a.out, r["warnings"])
    except (ValueError, OSError, KeyError, TypeError) as e:
        p.error(str(e))


if __name__ == "__main__":
    main()
