"""Local, non-repeating rounds of campus plans. Never call a model or upload a plan."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re


FIELDS = ("name", "date", "place", "account", "audience", "signup", "deadline", "detail")
KINDS = ("策划书", "策划案", "活动方案", "活动通知")
GROUPS = ("轮换", "开发", "留出", "多场", "缺项", "长文")


def load(manifest):
    """Validate every source and reject aliases, edits and path escapes."""
    manifest = Path(manifest).resolve()
    data = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(data,list) or not data:
        raise ValueError("需要非空的来源表")
    seen, digests = set(), set()
    for row in data:
        if (not isinstance(row,dict) or not all(isinstance(row.get(k),str) and row[k].strip()
                for k in ("id","school","kind","split","title","path","sha256"))):
            raise ValueError("请核对材料编号、类型、学校、标题、用途、路径与校验值")
        key = row["id"]
        if (not re.fullmatch(r"[A-Za-z0-9_-]{1,60}",key) or key in seen
                or row["kind"] not in KINDS or row["split"] not in GROUPS):
            raise ValueError("材料编号重复或类型、用途不在来源表约定中")
        path = Path(row["path"])
        location = (manifest.parent / path).resolve()
        if (path.is_absolute() or ".." in path.parts or not location.is_relative_to(manifest.parent)
                or location.suffix.lower() not in (".txt",".md") or not location.is_file()
                or location.stat().st_size > 1_000_000):
            raise ValueError(key+" 请使用来源表目录下的轻量文本")
        raw = location.read_bytes()
        digest = sha256(raw).hexdigest()
        if digest != row["sha256"] or digest in digests or not raw.decode("utf-8").strip():
            raise ValueError(key+" 材料为空、重复或内容已改变")
        seen.add(key)
        digests.add(digest)
    return data


def schedule(data, count=4, group="fresh", notices=False):
    """Order before slicing. Avoid repeats within a round whenever feasible."""
    if type(count) is not int or not 1<=count<=40 or group not in ("fresh","development","holdout","review"):
        raise ValueError("请核对分组和每轮数量（1 到 40）")
    def selected(r):
        bucket=r["split"]
        return {"fresh":bucket not in ("开发","留出"),"development":bucket=="开发",
                "holdout":bucket=="留出","review":bucket!="留出"}[group]
    pool=[r for r in data if selected(r) and (notices or r["kind"]!="活动通知")]
    rounds=[]
    while pool:
        schools, types, groups = Counter(), Counter(), Counter()
        batch=[]
        while pool and len(batch)<count:
            # Prefer a school absent in this round. Prioritise large remaining
            # schools in ties so their examples spread across later rounds.
            frequency=Counter(r["school"] for r in pool)
            item=min(pool,key=lambda r:(schools[r["school"]],types[r["kind"]],groups[r["split"]],
                                        -frequency[r["school"]],r["id"]))
            pool.remove(item)
            schools[item["school"]]+=1
            types[item["kind"]]+=1
            groups[item["split"]]+=1
            batch.append(item)
        rounds.append(batch)
    return rounds


def measure(manifest, records):
    """Return presence of candidate fields. Presence is not accuracy."""
    from model import center
    results=[]
    folder=Path(manifest).resolve().parent
    for rec in records:
        path=(folder/rec["path"]).resolve()
        if not path.is_relative_to(folder):
            raise ValueError("材料路径越界")
        raw=path.read_bytes()
        if sha256(raw).hexdigest()!=rec["sha256"]:
            raise ValueError("材料校验已变化，请重新载入")
        found=center.extract(raw.decode("utf-8"),ai=False,with_proof=True)
        keys=[k for k in FIELDS if found.get(k,"").strip()]
        conflicts=sorted({mark["field"] for mark in found["proof"]["locations"] if mark["conflict"]})
        results.append(dict(id=rec["id"],fields=keys,conflicts=conflicts,checkCount=len(found["checks"])))
    return {"total":len(results),"present":{k:sum(k in r["fields"] for r in results) for k in FIELDS},
            "rows":results}


def main():
    cli=argparse.ArgumentParser(description="在本地轮换已清理的高校材料。默认跳过开发、留出和通知。")
    cli.add_argument("sources",type=Path)
    cli.add_argument("--count",type=int,default=4,help="每轮材料数，换轮时保持一致")
    cli.add_argument("--round",type=int,help="从 1 开始，省略时列出所有轮次")
    cli.add_argument("--group",choices=("fresh","development","holdout","review"),default="fresh",
                     help="fresh 轮换，development 开发，holdout 留出，review 除留出外的材料")
    cli.add_argument("--notices",action="store_true",help="另外纳入通知对照样本")
    cli.add_argument("--report",type=Path,help="另存本地提取统计 JSON，不含原文或字段值")
    args=cli.parse_args()
    try:
        rounds=schedule(load(args.sources),args.count,args.group,args.notices)
        if args.round is not None and not 1<=args.round<=len(rounds):
            cli.error("这个分组没有该轮次，未重复使用旧稿。")
        selected=[]
        for n,batch in enumerate(rounds,1):
            if args.round is not None and n!=args.round:
                continue
            print(f"第 {n} 轮")
            for item in batch:
                print("　".join(item[k] for k in ("id","kind","school","title","split")))
                selected.append(item)
        if not selected:
            cli.error("没有符合条件的材料")
        if args.report:
            if args.report.suffix.lower()!=".json" or args.report.exists():
                cli.error("请提供新的 .json 报告名，以免覆盖已有记录。")
            report=measure(args.sources,selected)
            with args.report.open("x",encoding="utf-8") as fh:
                json.dump(report,fh,ensure_ascii=False,indent=2)
                fh.write("\n")
            print(f"已核对 {len(selected)} 份。统计的是有候选值的份数，准确性要逐项核对。")
    except (ValueError,OSError) as exc:
        cli.error(str(exc))


if __name__=="__main__":
    main()
