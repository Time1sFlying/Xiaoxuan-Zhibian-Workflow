"""Export and evaluate the short, source-locked opening exercise."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import random

from model import opening

INPUT = Path(__file__).with_name("开场选句.tsv")
PARTS = {"train":60, "valid":12, "test":20}


def dataset(path=INPUT):
    result = {k: [] for k in PARTS}
    seen, texts = set(),set()
    rng = random.Random(7492)
    with path.open(encoding="utf8",newline="") as f:
        reader = csv.reader(f,delimiter="\t")
        if next(reader)!=["分组","题号","稿型","推荐句","同篇其他句"]:
            raise ValueError("选句练习字段不完整")
        for split,key,mode,want,others in reader:
            rows = [want,*others.split("|")]
            if (split not in result or key in seen or not key or not 3<=len(rows)<=6
                    or set(rows)&texts or len(set(rows))!=len(rows)):
                raise ValueError(f"选句练习 {key} 有重复或缺项")
            texts.update(rows)
            seen.add(key)
            rng.shuffle(rows)
            try:
                prompt = opening.brief(mode,rows)
            except ValueError as e:
                raise ValueError(f"请核对选句练习 {key}") from e
            result[split].append(dict(name=key, rows=rows, mode=mode, prompt=prompt,
                answer=json.dumps({"lead":want},ensure_ascii=False,separators=(",",":"))))
    if {k:len(v) for k,v in result.items()}!=PARTS:
        raise ValueError("选句练习分组有改动，请先建立新的测试集")
    return result


def export(folder):
    table = dataset()
    folder.mkdir(parents=True,exist_ok=False)
    manifest = dict(version=opening.VERSION,parts={})
    for split,rows in table.items():
        raw="".join(json.dumps(r,ensure_ascii=False)+"\n"for r in rows).encode()
        (folder/(split+".jsonl")).write_bytes(raw)
        manifest["parts"][split]=dict(count=len(rows),sha256=hashlib.sha256(raw).hexdigest())
    cases=[dict(id=r["name"],prompt=r["prompt"]) for r in table["test"]]
    (folder/"prompts.json").write_text(json.dumps(cases,ensure_ascii=False),encoding="utf8")
    (folder/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf8")
    return manifest


def evaluate(folder,samples):
    manifest=json.loads((folder/"manifest.json").read_text(encoding="utf8"))
    raw=(folder/"test.jsonl").read_bytes()
    if manifest["version"]!=opening.VERSION or hashlib.sha256(raw).hexdigest()!=manifest["parts"]["test"]["sha256"]:
        raise ValueError("练习题版本或校验值不一致")
    items={r["name"]:r for r in map(json.loads,raw.splitlines())}
    expected={k:opening.parse(row["answer"],row["rows"]) for k,row in items.items()}
    if not all(expected.values()):
        raise ValueError("参考句不完整")
    first=sum(expected[k]==r["rows"][0]for k,r in items.items())
    longest=sum(expected[k]==max(r["rows"],key=len) for k,r in items.items())
    scores={}
    pairs=None
    for arm in ("base","adapted"):
        totals,lit,hits=Counter(),Counter(),Counter()
        keys=set()
        for line in (samples/(arm+".jsonl")).read_text(encoding="utf8").splitlines():
            row=json.loads(line)
            k,seed=row["id"],row["seed"]
            if (k,seed) in keys or k not in items or row["prompt_hash"]!=hashlib.sha256(items[k]["prompt"].encode()).hexdigest():
                raise ValueError("题号重复、输入变化或分组不符")
            keys.add((k,seed))
            chosen=opening.parse(row["s"],items[k]["rows"])
            totals[seed]+=1
            lit[seed]+=bool(chosen)
            hits[seed]+=chosen==expected[k]
        if (pairs is not None and keys!=pairs or not keys or any(t!=len(items)for t in totals.values())):
            raise ValueError("两组输出不齐")
        pairs=keys
        scores[arm]={s:dict(n=totals[s],verbatim=lit[s],reference=hits[s]) for s in totals}
    return dict(n=len(items),first=first,longest=longest,scores=scores)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("data",type=Path)
    cli.add_argument("--samples",type=Path,help="读取成对的 base 和 adapted 两组输出")
    args=cli.parse_args()
    print(json.dumps(evaluate(args.data,args.samples) if args.samples else export(args.data),ensure_ascii=False,indent=2))
