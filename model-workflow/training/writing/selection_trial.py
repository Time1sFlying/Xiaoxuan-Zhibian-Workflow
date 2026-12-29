"""Same candidates, same local model, two editorial requests. No network / raw text exports."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import median
import subprocess

from model import guided_draft, local_writer, opening
from . import openings


def token(text):
    return sha256(text.encode("utf8")).hexdigest()


def clean(text):
    return re.sub(r"\s+", "", text)


def history(sources, skip=(), *, mode="回顾"):
    """Replay the sentence selection step only. Never turn a historical article into a plan."""
    seen=set()
    def read(path):
        with path.open(encoding="utf8") as fp:
            for line in fp:
                if not line.strip():
                    continue
                item=json.loads(line)
                title=item.get("title","")
                blocks=item.get("blocks")
                if blocks is None:
                    blocks=item.get("body","").splitlines()
                if not isinstance(blocks,list) or not all(b is None or isinstance(b,str) for b in blocks):
                    raise ValueError("请使用正文段落为字符串的 JSONL 文件。")
                text="\n".join(b.strip() for b in blocks if b and b.strip() and b.strip()!=title)
                if not text or len(text)>30000:
                    continue
                keys={token("text/"+clean(text))}
                for kind,v in [("title",title),("source",item.get("source") or item.get("url") or "")]:
                    if isinstance(v,str) and v.strip() and (kind=="title" or v.startswith(("http://","https://"))):
                        keys.add(token(kind+"/"+clean(v)))
                duplicate=bool(keys&seen)
                seen.update(keys)
                if not duplicate:
                    yield title,text
    for path in skip:
        for _ in read(path):
            pass
    for file in sources:
        for title,text in read(file):
            if mode=="回顾" and re.search("关于开展|通知|启事|预告|招募|招新|报名|征集令|征稿|招收",title):
                continue
            public=guided_draft.public_lines(text)
            body="\n\n".join(s for s in public.splitlines() if s.strip())
            rows,_,_=opening.select(dict(name=title,mode=mode),dict(body=body),public,screen=True)
            yield dict(name=token(text),mode=mode,rows=rows)


def result(item, request, seed):
    rows=item["rows"]
    record=dict(id=item["name"],seed=seed,count=len(rows),kind=item["mode"])
    if len(rows)<2:
        return record
    for label,fn in [("copy",opening.brief),("pick",opening.number_brief)]:
        prompt=fn(item["mode"],rows)
        res=request(prompt,seed)
        if res.get("adapted") is not False or res.get("seed")!=seed:
            raise ValueError("请用相同的原模型和随机种子对照。")
        answer=res["answer"]
        if label=="copy":
            line=opening.parse(answer,rows)
            idx=rows.index(line)+1 if line else None
        else:
            idx=opening.pick(answer,len(rows))
        row=record[label]=dict(index=idx,promptHash=token(prompt),inputTokens=res["n"],elapsed=res["elapsed"])
        if item.get("answer"):
            row["reference"]=idx is not None and idx>0 and rows[idx-1]==opening.parse(item["answer"],rows)
    return record


def summarize(records):
    out=[]
    for seed in sorted({r["seed"] for r in records}):
        group=[r for r in records if r["seed"]==seed]
        row=dict(seed=seed,cases=len(group),none=sum(not r["count"] for r in group),
                 single=sum(r["count"]==1 for r in group))
        for key in ("copy","pick"):
            trials=[r[key] for r in group if key in r]
            counts=Counter("invalid" if r["index"] is None else "abstain" if not r["index"] else "original" for r in trials)
            row[key]=dict(n=len(trials),**{k:counts[k] for k in ("original","invalid","abstain")})
            if trials:
                row[key]["medianSeconds"]=round(median(r["elapsed"] for r in trials),3)
            if trials and all("reference" in r for r in trials):
                row[key]["reference"]=sum(r["reference"] for r in trials)
        out.append(row)
    return out


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    choice=ap.add_mutually_exclusive_group(required=True)
    choice.add_argument("--exercises",action="store_true")
    choice.add_argument("--history",nargs="+",type=Path)
    ap.add_argument("--skip",nargs="+",type=Path,default=[])
    ap.add_argument("--mode",choices=("预告","回顾"),default="回顾")
    ap.add_argument("--seed",nargs="+",type=int,default=[42])
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--limit",type=int)
    ap.add_argument("--inspect",action="store_true",help="只检查候选数量，不加载模型")
    args=ap.parse_args()
    if len(set(args.seed))!=len(args.seed) or (args.limit is not None and args.limit<1):
        ap.error("请核对种子和文章数。")
    cases=openings.dataset()["test"] if args.exercises else list(history(args.history,args.skip,mode=args.mode))
    cases=cases[:args.limit]
    if not cases:
        ap.error("没有可读的文章。")
    if args.inspect:
        print(dict(cases=len(cases),candidates=dict(Counter(min(len(r["rows"]),2) for r in cases))))
        return
    if not local_writer.lines_ready():
        ap.error("请检查本地 9B 运行环境。")
    args.out.mkdir(parents=True,exist_ok=False)
    cmd=[str(local_writer.PYTHON),"-I",str(Path(__file__).with_name("run.py")),"worker",
         str(local_writer.HOME/local_writer.FULL)]
    records=[]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,encoding="utf8") as child:
        def run(prompt,seed):
            msg=dict(prompt=prompt,seed=seed,reader=True)
            child.stdin.write(json.dumps(msg,ensure_ascii=False)+"\n")
            child.stdin.flush()
            return json.loads(child.stdout.readline())
        try:
            if not json.loads(child.stdout.readline()).get("ready"):
                raise ValueError("本机选句模型未能启动。")
            with (args.out/"records.jsonl").open("x",encoding="utf8") as fp:
                for seed in args.seed:
                    for item in cases:
                        row=result(item,run,seed)
                        records.append(row)
                        print(json.dumps(row,ensure_ascii=False),file=fp,flush=True)
        finally:
            child.stdin.close()
    if child.returncode:
        raise ValueError("模型未正常结束，请保留不完整记录并另行复测。")
    summary=json.dumps(summarize(records),ensure_ascii=False,indent=2)
    (args.out/"summary.json").write_text(summary,encoding="utf8")
    print(summary)


if __name__=="__main__":
    main()
