"""A blinded, paired test of a plain request, an editorial brief and an adapted model.

Rebuild all input hashes before producing a reading sheet and before scoring.
Never grade a regenerated or repaired response as the original generation.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random

from model import paragraph
from . import paragraphs


METHODS=("plain","base","adapted")
SEEDS=(42,93)


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def fingerprint(text):
    return hashlib.sha256(text.encode("utf8")).hexdigest()


def collect(data,weights,folder):
    manifest=read(data/"manifest.json")
    rows=paragraphs.dataset()
    stats=read(weights/"metrics.json")
    if (not stats.get("best_epoch") or stats.get("allowed_repeat") or manifest.get("version")!=paragraph.VERSION
            or not all((weights/name).is_file() for name in ("adapter_config.json","adapters.safetensors"))):
        raise ValueError("缺少这轮实验的有效记录或权重")
    for part,group in rows.items():
        expected="".join(paragraphs.encode(q)+"\n" for q in group)
        if (expected.encode()!=(data/(part+".jsonl")).read_bytes() or
                stats["exercise_sha256"][part]!=fingerprint(expected)
                or manifest["groups"][part]!={"sha256":fingerprint(expected),"size":len(group)}):
            raise ValueError("题目、训练或拆分记录不一致")
    tasks={q["name"]:dict(mode=q["mode"],source=q["evidence"]) for q in rows["test"]}
    answers=[]
    for method in METHODS:
        plain=method=="plain"
        prompts=read(data/("plain.json" if plain else "guided.json"))
        wanted=[dict(id=k,prompt=paragraph.brief(x["mode"],x["source"],plain=plain)) for k,x in tasks.items()]
        if prompts!=wanted:
            raise ValueError("采样提示或题目顺序与方案不同")
        hashes={q["id"]:fingerprint(q["prompt"]) for q in prompts}
        expected={(key,n) for key in tasks for n in SEEDS}
        for line in (folder/(method+".jsonl")).read_text(encoding="utf8").splitlines():
            row=json.loads(line)
            key,seed,raw=row["id"],row["seed"],row["s"]
            if ((key,seed) not in expected or type(seed) is not int or row["prompt_hash"]!=hashes.get(key)
                    or not isinstance(raw,str)):
                raise ValueError("答卷重复、种子或题目不符合记录")
            expected.remove((key,seed))
            text=paragraph.parse(raw)
            answers.append(dict(key=key,method=method,seed=seed,text=text or raw,invalid=not text))
        if expected:
            raise ValueError("答卷不完整")
    return tasks,answers


def hide(tasks,answers,seed=127975):
    """Keep all original utterances, but mark equivalent answers to the same passage once."""
    rng=random.Random(seed)
    keys=sorted(tasks)
    rng.shuffle(keys)
    groups=[]
    refs={}
    for n,key in enumerate(keys,1):
        unique=sorted({(r["invalid"],r["text"]) for r in answers if r["key"]==key})
        rng.shuffle(unique)
        candidates=[]
        for invalid,text in unique:
            code=f"{len(refs)+1:03d}"
            refs[(key,invalid,text)]=code
            candidates.append(dict(no=code,text=text,invalid=invalid))
        groups.append(dict(no=n,**tasks[key],candidates=candidates))
    return groups,[dict(r,no=refs[(r["key"],r["invalid"],r["text"])]) for r in answers]


def score(records,ratings,*,methods=METHODS,compare=None):
    table={}
    for line in ratings.splitlines():
        row=line.split("\t")
        if (len(row)!=3 or row[0] in table or row[1] not in ("A","B","C") or not row[2].strip()):
            raise ValueError("请逐行填写唯一编号、A/B/C 和具体说明")
        table[row[0]]=dict(grade=row[1],comment=row[2])
    if set(table)!={x["no"] for x in records}:
        raise ValueError("评分编号与盲读版本不符")
    marked=[dict(r,**table[r["no"]]) for r in records]
    if any(x["invalid"] and x["grade"]!="C" for x in marked):
        raise ValueError("格式错误的原答按退回处理")
    grades={}
    pairs={}
    by={}
    for method in methods:
        rows=[x for x in marked if x["method"]==method]
        counts=Counter(x["grade"] for x in rows)
        by[method]={(x["key"],x["seed"]):x["grade"] for x in rows}
        if len(rows)!=len(by[method]) or not rows:
            raise ValueError("分组只有完整、无重复的同题比较才有效")
        grades[method]=dict(n=len(rows),cases=len({x["key"] for x in rows}),
                            rejected_cases=len({x["key"] for x in rows if x["grade"]=="C"}),
                            invalid=sum(x["invalid"] for x in rows),**{k:counts[k] for k in "ABC"})
    if compare is None:
        compare=(("plain","base"),("base","adapted"),("plain","adapted"))
    for left,right in compare:
        if by[left].keys()!=by[right].keys():
            raise ValueError("无法配对")
        trends=Counter("better" if by[left][k]>by[right][k] else "worse" if by[left][k]<by[right][k] else "same"
                       for k in by[left])
        pairs[left+"-"+right]={k:trends[k] for k in ("better","same","worse")}
    return dict(unique=len(table),grades=grades,pairs=pairs,records=marked)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("data","weights","answers","out"):
        p.add_argument(name,type=Path)
    p.add_argument("--ratings",type=Path)
    args=p.parse_args()
    groups,rows=hide(*collect(args.data,args.weights,args.answers))
    locked=args.out/"blind.json"
    if not args.ratings:
        args.out.mkdir(parents=True,exist_ok=False)
        locked.write_text(json.dumps(groups,ensure_ascii=False,indent=2),encoding="utf8")
        print(len(groups),"道题，",sum(len(x["candidates"]) for x in groups),"份不同的答案")
    else:
        if read(locked)!=groups:
            raise ValueError("盲读表被改动或不同，请重新准备")
        results=score(rows,args.ratings.read_text(encoding="utf8"))
        with (args.out/"rated.json").open("x",encoding="utf8") as f:
            json.dump(results,f,ensure_ascii=False,indent=2)
        print(results["grades"],results["pairs"])


if __name__=="__main__":
    main()
