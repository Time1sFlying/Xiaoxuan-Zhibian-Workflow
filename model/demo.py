"""Reproduce the confirmed, offline demo using recorded Codex answers."""

import argparse
from datetime import datetime
from pathlib import Path

from .collect import ROOT
from .corpus import dump, read, table
from .handoff import write_index
from .materials import intake
from .poster import render
from .studio import STAGES, brief, package

SAMPLE = ROOT / "examples" / "leaf"


def run(out, png=True, library=SAMPLE / "current"):
    out = Path(out)
    if out.exists():
        raise ValueError("输出已存在，请指定一个新的目录")
    out.mkdir(parents=True)
    trials = []
    inputs = intake([SAMPLE / "策划摘要.md", SAMPLE / "未核实的群聊摘录.txt"])
    if "date" not in inputs["conflicts"] or inputs["facts"]["confirmed"]:
        raise RuntimeError("样例中的日期冲突未被识别")
    dump(out / "资料核对.json", inputs)
    for task, name in [("preview", "01 预告"), ("recap", "02 回顾"), ("notice", "03 领取通知")]:
        f = read(SAMPLE / (task + ".json"))
        c = read(SAMPLE / (task + ".answer.json"))
        for stage in STAGES:
            req = brief(f, library, out / "模型请求" / name / stage, stage=stage)
        settings = dict(
            art=SAMPLE / "art.png" if task != "notice" else None, theme=read(SAMPLE / "theme.json")
        )
        report = package(
            f, c, req, out / name, library, "Codex 会话生成的虚构示例，离线回放", **settings
        )
        trials.append(
            [name, len(report["sources"]), report["state"], "、".join(report["warnings"])]
        )
        if task == "preview":
            render(
                f, c, SAMPLE / "art.png", out / "04 海报与封面", read(SAMPLE / "theme.json"), png
            )
            new_name = "05 近期样本试写"
            next_request = brief(
                f,
                library,
                out / "模型请求" / new_name,
                previous=c,
                feedback="让读者先摸叶背，再介绍如何拓印。把要自带的东西说清楚，报名信息放在最后。保持海报原稿。",
                only=["title", "title_options", "summary", "body"],
            )
            alt = package(
                f,
                read(SAMPLE / "preview.current.json"),
                next_request,
                out / new_name,
                library,
                "Codex 参考本期结构统计试写，离线回放",
                **settings,
            )
            trials.append([new_name, len(alt["sources"]), alt["state"], "、".join(alt["warnings"])])
        if task == "recap":
            req = brief(
                f,
                library,
                out / "模型请求" / "回顾改稿",
                previous=c,
                feedback="缩短摘要与正文，保留废纸去墨的动作。标题、备选、海报不动。",
                only=["summary", "body"],
            )
            updated = read(SAMPLE / "recap.revised.json")
            revision = package(
                f,
                updated,
                req,
                out / "02 回顾修订",
                library,
                "Codex 局部改写，离线回放",
                **settings,
            )
            if set(revision["changed"]) != {"body", "summary"}:
                raise RuntimeError("字段锁定验证失败")
            trials.append(
                [
                    "02 回顾修订",
                    len(revision["sources"]),
                    revision["state"],
                    "、".join(revision["warnings"]),
                ]
            )
    table(out / "交接清单.csv", [["类型", "参考样本数", "状态", "待办"], *sorted(trials)])
    write_index(
        out,
        [
            ("预告初稿", "01 预告"),
            ("预告试写", "05 近期样本试写"),
            ("回顾", "02 回顾"),
            ("回顾修订", "02 回顾修订"),
            ("领取通知", "03 领取通知"),
        ],
        "04 海报与封面",
    )
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--out", type=Path, default=ROOT / "model-output" / datetime.now().strftime("%Y%m%d-%H%M%S")
    )
    p.add_argument("--svg-only", action="store_true")
    a = p.parse_args()
    print(run(a.out, not a.svg_only))
