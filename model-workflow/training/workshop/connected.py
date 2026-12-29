"""Small original exercises about writing two paragraphs that carry different facts."""
from pathlib import Path
import json
import argparse
from collections import Counter
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from model import reader_pair
from training.workshop import compare_readers, field, readers


def rows(file=HERE/"两段接写.tsv"):
    seen=[set() for _ in range(5)]
    seen[1].update(s for _,s,_ in (*compare_readers.CAMPUS,*field.FRESH))
    seen[1].update(ex["source"] for _,ex in readers.rows())
    for no,raw in enumerate(file.read_text(encoding="utf8").splitlines(),1):
        if not raw.strip() or raw.startswith("#"):
            continue
        group,name,aim,fact,opening,after=raw.split("\t")
        answer=json.dumps(dict(opening=opening,next=after),ensure_ascii=False,separators=(",",":"))
        if group not in ("train","valid","test") or aim not in reader_pair.MOVES:
            raise ValueError(f"第 {no} 行分组有误")
        if (not opening.endswith("。" if aim=="邀" else "？") or not after.endswith("。")
                or any("。" in s[:-1] or "？" in s[:-1] for s in (opening,after))):
            raise ValueError(f"第 {no} 行需要前后两句")
        for bucket,value in zip(seen,(name,fact,opening,after,answer)):
            if not value.strip() or value in bucket:
                raise ValueError(f"第 {no} 行有空行或重合")
            bucket.add(value)
        try:
            prompt=reader_pair.brief(fact,aim)
        except ValueError as exc:
            raise ValueError(f"请检查第 {no} 行") from exc
        yield group,dict(name=name,source=fact,aim=aim,prompt=prompt,answer=answer)


def build(folder):
    items=list(rows())
    groups=Counter((part,ex["aim"]) for part,ex in items)
    counts=Counter(part for part,_ in items)
    for group in ("train","valid","test"):
        if len({groups[group,m] for m in reader_pair.MOVES})!=1 or not counts[group]:
            raise ValueError("每组需要等量的三种写法")
    folder.mkdir(parents=True,exist_ok=False)
    for split in counts:
        with (folder/(split+".jsonl")).open("x",encoding="utf8") as stream:
            for part,row in items:
                if part==split:
                    print(json.dumps(row,ensure_ascii=False),file=stream)
    return dict(counts)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    print(build(parser.parse_args().folder))
