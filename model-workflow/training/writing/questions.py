"""Train a single, answerable question or deliberate abstention on original fictional exercises."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
from model import reader_question


SOURCE=Path(__file__).with_name("读者追问.tsv")
EXPECTED={"train":(72,18),"valid":(12,5),"test":(16,4)}


def dataset(path=SOURCE):
    parts={name:[] for name in EXPECTED}
    used={k:set() for k in ("name","prompt","answer_text","question")}
    with path.open(encoding="utf8",newline="") as stream:
        lines=csv.reader(stream,delimiter="\t")
        if next(lines)!=["分组","题号","上文","答复原文","问题"]:
            raise ValueError("题表列名无效。")
        for n,(part,name,context,answer,q) in enumerate(lines,2):
            if (part not in parts or not name or not context or not answer or
                    (q!="—" and (not 7<=len(q)<=20 or not q.endswith("？") or q.count("？")!=1))):
                raise ValueError(f"第 {n} 行的材料、长度或标点不符合约定。")
            prompt=reader_question.brief(context,answer)
            question="" if q=="—" else q
            for key,value in zip(used,(name,prompt,answer,question)):
                if value and value in used[key]:
                    raise ValueError(f"第 {n} 行有重复的 {key}。")
                used[key].add(value)
            parts[part].append(dict(name=name,context=context,evidence=answer,prompt=prompt,
                                    answer=json.dumps({"question":question},ensure_ascii=False,separators=(",",":"))))
    summary={k:(len(v),sum(not json.loads(x["answer"])["question"] for x in v)) for k,v in parts.items()}
    if summary!=EXPECTED:
        raise ValueError(f"分组与约定不同 {summary}")
    return parts


def export(folder):
    jobs=dataset()
    folder.mkdir(parents=True,exist_ok=False)
    meta={"version":reader_question.VERSION,"groups":{}}
    for part,rows in jobs.items():
        data="".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rows).encode()
        (folder/(part+".jsonl")).write_bytes(data)
        meta["groups"][part]=dict(sha256=hashlib.sha256(data).hexdigest(),size=len(rows),skip=EXPECTED[part][1])
    # Neither the expected answer nor the grading decision enters sampling.
    cases=[dict(id=f"q{n:02d}",prompt=r["prompt"]) for n,r in enumerate(jobs["test"],1)]
    (folder/"prompts.json").write_text(json.dumps(cases,ensure_ascii=False),encoding="utf8")
    (folder/"manifest.json").write_text(json.dumps(meta,indent=2),encoding="utf8")
    return meta


if __name__=="__main__":
    options=argparse.ArgumentParser(description=__doc__)
    options.add_argument("folder",type=Path)
    print(export(options.parse_args().folder))
