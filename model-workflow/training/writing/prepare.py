"""Build a fixed, authored short-copy exercise set. Never read user drafts or network data."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

from model import guided_draft, guidance, line_edit, publication, visual

SOURCE=Path(__file__).with_name("改句练习.tsv")
SIZES={"train":60,"valid":10,"test":10}


def example(row):
    part,mode,name,detail,number,reply,title,poster,theme,note=row
    n=int(number)
    if (part not in SIZES or mode not in ("预告","回顾") or len(poster)>14 or theme not in visual.THEMES
            or not note or bool(n)!=bool(reply) or len(title)>38):
        raise ValueError("请核对分组、标题、海报和改句编号："+name)
    facts={"name":name,"mode":mode,"detail":detail,"account":name.split("·")[0]}
    public=guided_draft.public_lines(detail)
    sheet=line_edit.prepare(facts,public,"")
    if not sheet or (n and n not in sheet.edits):
        raise ValueError("材料不适合改写或选中了锁定句："+name)
    # Same assembly as the studio, with a plain publication profile. Use a
    # fully independent set of events for the end-to-end comparison.
    recipe=publication.guidance("feature" if mode=="预告" else "album",publication.resolve("club"))
    text="\n".join((guidance.directions("copy"),guided_draft.purpose(facts),recipe,line_edit.prompt(sheet,facts,"")))
    answer=dict(title=title,body=[dict(id=n,text=reply)] if n else [],poster=poster,theme=theme)
    return part,dict(name=name,prompt=text,answer=json.dumps(answer,ensure_ascii=False,separators=(",",":")),
                     checks=note,mode=mode)


def dataset():
    parts={k:[] for k in SIZES}
    with SOURCE.open(encoding="utf8",newline="") as stream:
        items=csv.reader(stream,delimiter="\t")
        next(items)
        for cells in items:
            group,entry=example(cells)
            parts[group].append(entry)
    rows=[entry for rows in parts.values() for entry in rows]
    if {k:len(items) for k,items in parts.items()}!=SIZES:
        raise ValueError("样例数与预先固定的划分不符")
    for field in ("name","prompt","answer"):
        if len({entry[field] for entry in rows})!=len(rows):
            raise ValueError("存在重复字段："+field)
    return parts


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("dest",type=Path)
    args=ap.parse_args()
    parts=dataset()
    if args.dest.exists():
        ap.error("请换一个空目录名")
    args.dest.mkdir(parents=True)
    signature={}
    for key,rows in parts.items():
        buf="".join(json.dumps(row,ensure_ascii=False)+"\n" for row in rows).encode()
        (args.dest/(key+".jsonl")).write_bytes(buf)
        signature[key]=dict(rows=len(rows),sha256=hashlib.sha256(buf).hexdigest(),
                            keep=sum(not json.loads(row["answer"])["body"] for row in rows))
        print(key,len(rows),signature[key]["keep"])
    (args.dest/"manifest.json").write_text(json.dumps(signature,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":
    main()
