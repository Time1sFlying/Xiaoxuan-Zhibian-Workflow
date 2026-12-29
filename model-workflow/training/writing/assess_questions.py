"""Paired, blind reader-question assessment. Neither loss nor a parser scores style."""
import argparse
import hashlib
import json
import random
from collections import Counter
from pathlib import Path

from . import questions
from model import reader_question


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def collect(exercises, fit, output):
    cases = questions.dataset()
    meta = read(exercises/"manifest.json")
    stats = read(fit/"metrics.json")
    if (meta["version"] != reader_question.VERSION or stats.get("allowed_repeat") != '{"question":""}'
            or stats["best_epoch"] <= 0):
        raise ValueError("请使用读者问题专用练习和有效权重")
    for part, rows in cases.items():
        data = (exercises/(part+".jsonl")).read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if (digest != meta["groups"][part]["sha256"] or stats["exercise_sha256"][part] != digest
                or [json.loads(s) for s in data.splitlines()] != rows):
            raise ValueError(f"{part} 的训练记录与题库不一致")
    jobs = {f"q{i:02d}": r for i,r in enumerate(cases["test"],1)}
    if read(exercises/"prompts.json") != [dict(id=k,prompt=j["prompt"]) for k,j in jobs.items()]:
        raise ValueError("题目不一致")
    samples = []
    for method in ("base","adapted"):
        want = {(k,seed) for k in jobs for seed in (42,93)}
        for s in (output/(method+".jsonl")).read_text(encoding="utf8").splitlines():
            r = json.loads(s)
            key = (r["id"],r["seed"])
            if (key not in want or type(r["seed"]) is not int or not isinstance(r["s"],str) or
                    hashlib.sha256(jobs[r["id"]]["prompt"].encode()).hexdigest() != r["prompt_hash"]):
                raise ValueError("组别、种子或问题不一致")
            want.remove(key)
            samples.append(dict(method=method,id=r["id"],seed=r["seed"],raw=r["s"],
                                text=reader_question.parse(r["s"])))
        if want:
            raise ValueError(f"{method} 缺 {len(want)} 条结果")
    return jobs, samples


def prepare(jobs, samples, seed=91227):
    """Deduplicate by task and unmodified answer. Preserve repetitions at scoring time."""
    unique = sorted({(r["id"],r["text"] is None,r["text"] if r["text"] is not None else r["raw"])
                     for r in samples})
    random.Random(seed).shuffle(unique)
    refs = {}
    items = []
    for i, (key,invalid,text) in enumerate(unique,1):
        no = f"{i:03d}"
        refs[(key,invalid,text)] = no
        task = jobs[key]
        items.append(dict(no=no,context=task["context"],evidence=task["evidence"],
                          text=text,invalid=invalid))
    answers = []
    for r in samples:
        ineligible = not json.loads(jobs[r["id"]]["answer"])["question"]
        invalid = r["text"] is None
        answers.append(dict(r,no=refs[(r["id"],invalid,r["raw"] if invalid else r["text"])],
                            skip=ineligible))
    return items,answers


def score(answers, tsv):
    marks = {}
    for s in tsv.splitlines():
        no, grade, reason = s.split("\t")
        if no in marks or grade not in ("A","B","C") or not reason.strip():
            raise ValueError("编号重复、等级不明或没有说明")
        marks[no] = dict(grade=grade,comment=reason)
    if set(marks) != {r["no"] for r in answers}:
        raise ValueError("评阅单与盲读编号不同")
    rows = [dict(r,**marks[r["no"]]) for r in answers]
    counter = {g:Counter() for g in ("base","adapted")}
    for r in rows:
        c = counter[r["method"]]
        valid = r["text"] is not None
        empty = r["text"]==""
        c[r["grade"]] += 1
        c["n"] += 1
        c["format"] += int(valid)
        c["keep" if r["skip"] else "ask"] += int(valid and empty == r["skip"])
        if (not valid and r["grade"]!="C" or r["grade"]=="A" and (empty != r["skip"]
                or (not empty and not reader_question.shape(r["text"])))):
            raise ValueError(f'评阅等级与硬条件冲突，查看 {r["no"]}')
    return dict(rows=rows,counts={g:{k:c[k] for k in ("n","format","ask","keep","A","B","C")}
                                  for g,c in counter.items()})


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    for arg in ("exercises","fit","samples","out"):
        ap.add_argument(arg,type=Path)
    ap.add_argument("--ratings",type=Path)
    ns = ap.parse_args()
    items, answers = prepare(*collect(ns.exercises,ns.fit,ns.samples))
    blind = ns.out/"blind.json"
    if ns.ratings:
        if read(blind) != items:
            raise ValueError("评阅期间原始答卷变化，请重新盲读")
        result = score(answers,ns.ratings.read_text(encoding="utf8"))
        (ns.out/"rated.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
        print(result["counts"])
    else:
        ns.out.mkdir(parents=True,exist_ok=False)
        blind.write_text(json.dumps(items,ensure_ascii=False,indent=2),encoding="utf8")
        print(f"共 {len(answers)} 次回答。按题去重后 {len(items)} 份，填三列制表符分隔的编号、等级、理由。")
