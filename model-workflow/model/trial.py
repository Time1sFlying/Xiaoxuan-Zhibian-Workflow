"""Offline regression example. Test the bundled fixture or a local plan without any providers."""
from argparse import ArgumentParser
from datetime import datetime
from pathlib import Path

from .collect import ROOT, digest
from .demo import SAMPLE
from .materials import intake
from .studio import generate


def fixture():
    report = intake([SAMPLE / "长文案策划样例.md"])
    if report["missing"] != ["mode"] or report["conflicts"]:
        raise ValueError("样例结构发生变化，请核对提取结果")
    f = dict(report["facts"], mode="预告", event_id="leaf-long-demo", demo=True, confirmed=True)
    f["departments"] = [f["account"], f["organizer"]]
    f["display_title"] = "把落叶印进书页里"
    copy = {
        "title": "活动预告｜把落叶印进书页里",
        "summary": "校园里捡到的一片叶子，能在书页间留下什么？",
        "body": (
            "**虚构活动，仅供测试。**\n\n"
            "如果只能留下叶子的一面，你会选光滑的正面，还是纹路凸起的背面？\n\n"
            f"## 从叶背开始\n\n来参加**{f['name']}**，试试用叶脉做一块小小的印版。\n\n"
            "挑一片银杏叶或香樟叶，给叶背滚上墨，覆纸压印。等纸干了，裁一张书签带走。\n\n"
            f"## 怎么参加\n\n**时间**　{f['date']}\n\n**地点**　{f['place']}\n\n"
            f"**报名**　{f['signup']}"
        ),
        "poster": "\n".join([f["name"], "给下一本书，印一片叶", f["date"], f["place"], f["signup"]]),
    }
    return f, copy


def plan_fixture(path):
    """Use only layout fields in a throwaway preview. Do not approve the source or write an AI brief."""
    found = intake([path])
    fields = ("name", "account", "date", "place", "signup")
    missing = [key for key in fields if not found["facts"].get(key)]
    if missing:
        labels = dict(name="活动名称", account="主办方", date="活动时间", place="活动地点", signup="报名方式")
        raise ValueError("资料缺失或有冲突，请核对" + "、".join(labels[key] for key in missing))
    f = {key: found["facts"][key] for key in fields}
    # This synthetic copy is only for measuring the confirmed template, not the event.
    f.update(
        mode="预告", demo=True, confirmed=True, event_id="layout-" + digest(str(f))[:16],
        detail="本地排版测试，资料未经审核，请勿发布。",
    )
    copy = {
        "title": f["name"],
        "summary": f["detail"],
        "body": (
            f"**{f['detail']}**\n\n{f['name']}\n\n## 活动信息\n\n"
            f"**时间**　{f['date']}\n\n**地点**　{f['place']}\n\n**报名**　{f['signup']}"
        ),
        "poster": "\n".join([f["name"], "本地排版测试，请勿发布", f["date"], f["place"], f["signup"]]),
    }
    return f, copy, found["warnings"]


def main():
    parser = ArgumentParser(description="离线复现长标题和长报名方式，不连接模型服务")
    parser.add_argument("--plan", type=Path, help="从本地策划案提取预告字段，仅用于测试版面")
    parser.add_argument("--art", type=Path, help="本地 PNG/JPG，默认使用示例叶片图")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--article-only", action="store_true")
    parser.add_argument("--svg-only", action="store_true")
    args = parser.parse_args()
    out = args.out or ROOT / "model-output" / datetime.now().strftime("长文案-%Y%m%d-%H%M%S-%f")
    if args.plan:
        try:
            facts, copy, warnings = plan_fixture(args.plan)
        except (ValueError, OSError) as error:
            parser.error(str(error))
        print("本地排版测试，仅检查预告字段，请勿发布。", *warnings, sep="\n")
    else:
        facts, copy = fixture()
    report = generate(
        facts, lambda _: copy, out, art=args.art or SAMPLE / "art.png", png=not args.svg_only,
        posters=not args.article_only, provider="本地排版测试，未调用模型",
    )
    print(out / "打开预览.html")
    print("海报状态", report["poster_status"], *report["warnings"], sep="\n")
    if report["poster_status"] == "failed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
