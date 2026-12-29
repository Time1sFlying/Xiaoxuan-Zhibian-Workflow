"""One passage, three ways to edit it. Only original, fictional materials are included."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from model import paragraph

SOURCE=Path(__file__).with_name("整段练习.tsv")
EXPECTED={"train":64,"valid":12,"test":16}


def dataset(path=SOURCE):
    parts={k:[] for k in EXPECTED}
    seen=set()
    with path.open(encoding="utf8",newline="") as stream:
        rows=csv.reader(stream,delimiter="\t")
        if next(rows)!=["分组","题号","稿型","活动原文","改写参考"]:
            raise ValueError("题表列名无效")
        for n,row in enumerate(rows,2):
            if len(row)!=5:
                raise ValueError(f"第 {n} 行字段数不符")
            part,key,mode,source,answer=row
            if part not in parts or not key or any(s in seen for s in (source,key,answer)):
                raise ValueError(f"第 {n} 行材料或编号重复")
            prompt=paragraph.brief(mode,source)
            reply=json.dumps(dict(text=answer),ensure_ascii=False,separators=(",",":"))
            if paragraph.parse(reply)!=answer or source.count("。") not in (2,3):
                raise ValueError(f"第 {n} 行原段或答复与约定不符")
            seen.update((key,source,answer))
            parts[part].append(dict(name=key,mode=mode,evidence=source,prompt=prompt,answer=reply))
    if {k:len(v) for k,v in parts.items()}!=EXPECTED:
        raise ValueError("请检查题目划分")
    return parts


def encode(value):
    return json.dumps(value,ensure_ascii=False,separators=(",",":"))


def export(folder):
    parts=dataset()
    folder.mkdir(parents=True,exist_ok=False)
    meta=dict(version=paragraph.VERSION,groups={})
    for k,rows in parts.items():
        data="".join(encode(r)+"\n" for r in rows).encode()
        (folder/(k+".jsonl")).write_bytes(data)
        meta["groups"][k]=dict(sha256=hashlib.sha256(data).hexdigest(),size=len(rows))
    for version in ("plain","guided"):
        items=[dict(id=x["name"],prompt=paragraph.brief(x["mode"],x["evidence"],plain=version=="plain"))
               for x in parts["test"]]
        (folder/(version+".json")).write_text(encode(items),encoding="utf8")
    (folder/"manifest.json").write_text(encode(meta),encoding="utf8")
    return meta


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    print(export(p.parse_args().folder))
