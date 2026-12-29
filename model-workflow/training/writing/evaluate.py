"""Pair model answers before assembly, keeping evaluation targets out of generation."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

from . import blind

RUBRIC={
    "A":"可以采用。标题、海报和句子符合材料，具体且好读。没有必要改的句子可以原样保留。",
    "B":"小改后采用。没有重要事实错误，但有生硬、重复、逻辑不清或漏改的地方。",
    "C":"必须退回。角色、条件、步骤或事实出错，凭空增加信息，或输出无法使用。",
}


def readlines(path):
    return [json.loads(s) for s in blind.read(path).splitlines() if s.strip()]


def cases(folder):
    raw=(folder/"test.jsonl").read_bytes()
    info=json.loads(blind.read(folder/"manifest.json"))["test"]
    if hashlib.sha256(raw).hexdigest()!=info["sha256"]:
        raise ValueError("测试题已变化，请使用同一份划分。")
    rows=readlines(folder/"test.jsonl")
    if not rows or len(rows)!=info["rows"]:
        raise ValueError("测试题数量不同。")
    return {f"x{i:02}":r for i,r in enumerate(rows,1)}


def parse(raw):
    try:
        obj=json.loads(re.sub(r"^\s*\x60{3}(?:json)?\s*|\s*\x60{3}\s*$","",raw.strip(),flags=re.I))
        if isinstance(obj,dict):
            return obj
    except (TypeError,ValueError):
        pass
    return None


def pair(data, outputs, seeds, group_names=("base","adapted"), *, focus_only=False):
    if not seeds or len(set(seeds))!=len(seeds):
        raise ValueError("需要互不重复的种子。")
    source={k:json.loads(v["prompt"].rsplit("\n材料\n",1)[1]) for k,v in data.items()}
    groups={}
    stats={}
    for name in group_names:
        rows=readlines(outputs/(name+".jsonl"))
        index={(r["id"],r["seed"]):r for r in rows}
        if len(index)!=len(rows) or set(index)!={(k,s) for k in data for s in seeds}:
            raise ValueError("存在重复、缺失或额外的题号与种子组合。")
        counts=Counter()
        for (key,seed),row in index.items():
            t=data[key]
            if row["prompt_hash"]!=hashlib.sha256(t["prompt"].encode()).hexdigest():
                raise ValueError("两轮提示词必须完全一致。")
            counts["outputs"]+=1
            obj=parse(row["s"])
            ref=json.loads(t["answer"])
            label=f"{name}.{seed}"
            copy=None
            if obj is not None:
                counts["json"]+=1
                items=obj.get("body")
                allowed=source[key]["可提改句的编号"]
                if (isinstance(items,list) and len(items)<=2 and
                        all(isinstance(p,dict) and type(p.get("id"))==int and p["id"] in allowed
                            and isinstance(p.get("text"),str) and p["text"].strip() for p in items)
                        and len(set(p["id"] for p in items))==len(items)):
                    counts["valid_edits"]+=1
                    counts["same_action"]+=int([p["id"] for p in items]==[p["id"] for p in ref["body"]])
                counts["exact_body"]+=int(items==ref["body"])
                counts["full_match"]+=int(obj==ref)
                counts["kept"]+=int(items==[])
                if not focus_only:
                    counts["poster_length"]+=int(isinstance(obj.get("poster"),str) and 4<=len(obj["poster"])<=14)
                keys=("title","body") if focus_only else ("title","body","poster")
                copy={k:obj.get(k) for k in keys}
            # Text only. Do not expose weights, latency, theme, seed or reference answers.
            groups.setdefault(label,{})[key]=dict(copy=copy)
        stats[name]=dict(counts)
    return groups,source,stats


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    cmd=ap.add_subparsers(dest="action",required=True)
    cases_cmd=cmd.add_parser("cases")
    cases_cmd.add_argument("dataset",type=Path)
    cases_cmd.add_argument("target",type=Path)
    mask=cmd.add_parser("pair")
    mask.add_argument("dataset",type=Path)
    mask.add_argument("outputs",type=Path)
    mask.add_argument("target",type=Path)
    mask.add_argument("--seeds",nargs="+",type=int,default=[42,93])
    mask.add_argument("--shuffle",type=int,default=32671)
    mask.add_argument("--focus",action="store_true",help="只看标题和改句，不评价海报。")
    args=ap.parse_args()
    data=cases(args.dataset)
    if args.action=="cases":
        blind.put(args.target,[dict(id=k,prompt=r["prompt"]) for k,r in data.items()])
        return
    rubric=RUBRIC
    if args.focus:
        from . import focus
        rubric=focus.RUBRIC
    if any(("poster" in json.loads(t["answer"]))==args.focus for t in data.values()):
        ap.error("试题范围与命令参数不匹配。只评标题和改句时需指定 --focus。")
    groups,jobs,stats=pair(data,args.outputs,args.seeds,focus_only=args.focus)
    count=blind.prepare(groups,jobs,args.shuffle,args.target,rubric=rubric)
    blind.put(args.target/"metrics.json",stats)
    print(count,"份不同的文字提案，匿名评阅请只读 read.jsonl 和 rubric.json。")


if __name__=="__main__":
    main()
