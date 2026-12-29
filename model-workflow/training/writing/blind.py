"""Shuffle final articles within identical fictional briefs. Merge exact repeats only.

Use a clean directory for every round. Show read.jsonl to reviewers, keep
mapping.json away from them until the ratings have been submitted.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import random

from .run import requests_for

RATINGS={
    "A":"可以试读。事实和角色无误，起笔具体，段落自然，末尾的行动信息好找。",
    "B":"需要小改。关键约定可用，仍有模板话、代词不清、重复、分段或信息顺序问题。",
    "C":"需要重写或回查。改变事实或角色，遗漏重要环节或关键条件，夹带内部安排，虚构场景，正文几乎没有实质信息，或未生成。",
}
FIELDS=("title","body","summary","poster","title_options")


def read(path):
    return Path(path).read_text(encoding="utf8")


def put(path,obj):
    with path.open("x",encoding="utf8") as f:
        json.dump(obj,f,ensure_ascii=False,indent=2)
        f.write("\n")


def prepare(groups, jobs, seed, dest, *, rubric=RATINGS, body_only=False):
    if not 2<=len(groups)<=8:
        raise ValueError("请选择 2 到 8 组不同结果。")
    rng=random.Random(seed)
    packet=[]
    table={}
    for key,source in jobs.items():
        unique={}
        for label,results in groups.items():
            row=results[key]
            # A different revision of the source needs a separate test.
            if "source" in row and row["source"]!=source:
                raise ValueError(f"{key} 的输入资料不同，无法配对。")
            copy=row.get("copy")
            answer={k:copy.get(k) for k in FIELDS} if copy else None
            if body_only and answer:
                answer=dict(body=answer["body"],title="",summary="",poster="",title_options=[])
            nonce=json.dumps(answer,sort_keys=True,ensure_ascii=False)
            if nonce not in unique:
                unique[nonce]=dict(copy=answer,methods=[])
            unique[nonce]["methods"].append(label)
        trials=list(unique.values())
        rng.shuffle(trials)
        packet.append(dict(key=key,source=source,choices=trials))
    rng.shuffle(packet)
    i=0
    for row in packet:
        for opt in row["choices"]:
            i+=1
            opt["id"]=str(i).zfill(3)
            table[opt["id"]]=dict(key=row["key"],methods=opt.pop("methods"))
    dest.mkdir(parents=True)
    put(dest/"mapping.json",dict(seed=seed,table=table))
    put(dest/"rubric.json",rubric)
    with (dest/"read.jsonl").open("x",encoding="utf8") as file:
        for row in packet:
            file.write(json.dumps(row,ensure_ascii=False)+"\n")
    with (dest/"ratings.tsv").open("x",encoding="utf8") as file:
        file.writelines(f"{code}\t\t\n" for code in table)
    return len(table)


def score(root,ratings):
    table=json.loads(read(root/"mapping.json"))["table"]
    votes={}
    for i,line in enumerate(read(ratings).splitlines(),1):
        cells=line.split("\t")
        if len(cells)!=3 or any(not cell.strip() for cell in cells):
            raise ValueError(f"第 {i} 行应填写编号、等级和一句理由，三项之间用制表符。")
        code,mark,note=(s.strip() for s in cells)
        if code not in table or code in votes or mark not in RATINGS:
            raise ValueError(f"检查第 {i} 行的编号和评语，拒绝重复编号。")
        votes[code]=(mark,note)
    if set(table)!=set(votes):
        raise ValueError("缺少部分评语，暂不汇总。")
    counts={}
    ledger=[]
    for code,row in table.items():
        grade,note=votes[code]
        for label in row["methods"]:
            counts.setdefault(label,Counter())[grade]+=1
            ledger.append(dict(id=code,key=row["key"],method=label,grade=grade,note=note))
    return dict(grades=counts,unique=len(table),ledger=ledger)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    job=parser.add_subparsers(required=True,dest="action")
    prep=job.add_parser("prepare")
    prep.add_argument("folder",type=Path)
    prep.add_argument("groups",nargs="+",help="group=results_folder")
    prep.add_argument("--split",default="unseen",choices=["unseen","develop","all","field","campus"])
    prep.add_argument("--seed",type=int,default=727)
    prep.add_argument("--body-only",action="store_true",help="只对照正文，合并正文相同的成稿")
    tally=job.add_parser("score")
    tally.add_argument("folder",type=Path)
    tally.add_argument("ratings",type=Path)
    tally.add_argument("out",type=Path)
    args=parser.parse_args()
    if args.action=="prepare":
        groups={}
        jobs=requests_for(args.split)
        for name in args.groups:
            key,sep,path=name.partition("=")
            if not sep or not key or key in groups:
                parser.error("每组使用不同名称和路径，例如 a=private/run_a")
            groups[key]={k:json.loads(read(Path(path)/(k+".json"))) for k in jobs}
        print(prepare(groups,jobs,args.seed,args.folder,body_only=args.body_only),"份独立候选")
    else:
        r=score(args.folder,args.ratings)
        put(args.out,r)
        print(json.dumps(r["grades"],ensure_ascii=False))


if __name__=="__main__":
    main()
