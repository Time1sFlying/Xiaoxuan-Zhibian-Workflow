"""Paired, offline diagnostics for three-line responses. No model call or text-quality grade."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from model import story, workshop_copy


def read_cases(file):
    cases = {}
    for item in json.loads(Path(file).read_text(encoding="utf8")):
        if item["id"] in cases:
            raise ValueError("重复测试编号")
        cases[item["id"]] = item
    return cases


def score(row, item):
    if row["prompt_hash"] != hashlib.sha256(item["prompt"].encode()).hexdigest():
        raise ValueError("样本与提示词不匹配")
    scene = item["scene"]
    text = re.sub(r"^\s*\x60{3}(?:json)?\s*|\s*\x60{3}\s*$", "", row["s"], flags=re.I)
    try:
        answer = json.loads(text)
    except ValueError:
        answer = None
    shape = (isinstance(answer, dict) and set(answer) == set(story.BRIDGE)
             and all(isinstance(v, str) and v.strip() for v in answer.values()))
    original = workshop_copy.guided_outline(scene, story.outline(scene))
    audit = {"writing": {"adopted": []}}
    try:
        story.keep_frame(scene, answer, original, audit)
    except ValueError:
        pass
    log = audit["writing"]
    lines = list(answer.values()) if shape else []
    words = "".join(lines)
    actions = scene.get("actions", [])
    result = dict(id=item["id"], seed=row["seed"], shape=bool(shape),
                  atMostOneQuestion=bool(shape and sum(words.count(c) for c in "？?") <= 1),
                  intact=bool(shape and not audit.get("restored_prose") and not log.get("issue")),
                  adopted=len(log["adopted"]), issue=log.get("issue", ""))
    if actions:
        result["noRepeatedStep"] = bool(shape and not any(workshop_copy.repeats(t, actions) for t in lines))
    if scene.get("cue"):
        result["cueOnce"] = bool(shape and words.count(scene["cue"]) == 1 and scene["cue"] in answer["opening"])
    return result


def evaluate(cases, path):
    rows = [json.loads(line) for line in Path(path).read_text(encoding="utf8").splitlines() if line]
    if not rows:
        raise ValueError("没有可对照的回答")
    pairs = {(r["id"], r["seed"]) for r in rows}
    if len(pairs) != len(rows):
        raise ValueError("同一素材和种子有重复记录")
    diagnostics = [score(r,cases[r["id"]]) for r in rows]
    fields = ("shape", "atMostOneQuestion", "intact", "noRepeatedStep", "cueOnce")
    stats = {k:[sum(bool(d.get(k)) for d in diagnostics),sum(k in d for d in diagnostics)] for k in fields}
    stats["adopted"] = [sum(d["adopted"] for d in diagnostics), 3*len(diagnostics)]
    stats["issues"] = dict(Counter(d["issue"] for d in diagnostics if d["issue"]))
    return pairs, dict(stats=stats, cases=diagnostics)


def compare(cases, paths):
    expected, results = None, {}
    for path in paths:
        pairs, report = evaluate(cases, path)
        if expected is not None and pairs != expected:
            raise ValueError("各组的测试编号或随机种子不同，不能作配对比较")
        if Path(path).name in results:
            raise ValueError("输出文件重名")
        results[Path(path).name] = report
        expected = pairs
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=Path)
    parser.add_argument("answers", type=Path, nargs="+")
    args = parser.parse_args()
    print(json.dumps(compare(read_cases(args.cases),args.answers), ensure_ascii=False, indent=2))
