"""A second, title-and-copy-only exercise. Never include assessment prompts or past articles."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

from model import guided_draft, line_edit, writing_lesson
from . import prepare, blind

ADD=Path(__file__).with_name("焦点练习.tsv")
EXPECTED={"train":84,"valid":16,"test":12}
RUBRIC={
    "A":"可采用。标题有本场细节，文句通顺，人物、动作和条件准确。原句好读允许不改。",
    "B":"需小改。大意无错，标题空泛、生硬、问而不答或重复。正文有孤立编号、漏改或语序问题。",
    "C":"退回。添加、删掉或错配事实、范围、选择、责任或角色，或者没有可使用的输出。"
}


def exercises():
    with prepare.SOURCE.open(encoding="utf8",newline="") as f:
        reader=csv.reader(f,delimiter="\t")
        next(reader)
        for part,mode,name,detail,index,text,title,_,_,reason in reader:
            if part!="test":
                items=[dict(id=int(index),text=text)] if int(index) else []
                yield part,mode,name,detail,items,title,reason
    with ADD.open(encoding="utf8",newline="") as f:
        reader=csv.reader(f,delimiter="\t")
        next(reader)
        for part,mode,name,detail,edits,title,reason in reader:
            items=[]
            if edits:
                for pair in edits.split("|"):
                    i,s=pair.split(" ",1)
                    items.append(dict(id=int(i),text=s))
            yield part,mode,name,detail,items,title,reason


def dataset():
    parts={k:[] for k in EXPECTED}
    for split,mode,name,detail,items,title,reason in exercises():
        f=dict(mode=mode,name=name,account=name.split("·")[0],detail=detail)
        sheet=line_edit.prepare(f,guided_draft.public_lines(detail),"")
        if (not sheet or len(items)>2 or not reason or not title or len(title)>28
                or len({i["id"] for i in items})!=len(items)
                or any(i["id"] not in sheet.edits or not i["text"].endswith("。") for i in items)):
            raise ValueError("核对焦点练习 "+name)
        answer=dict(title=title,body=items)
        parts[split].append(dict(name=name,mode=mode,prompt=writing_lesson.training_prompt(sheet,f,""),
             lens=writing_lesson.lens(f,sheet.rows,"",legacy=True),checks=reason,
             answer=json.dumps(answer,ensure_ascii=False,separators=(",",":"))))
    all_items=sum(parts.values(),[])
    if ({k:len(v) for k,v in parts.items()}!=EXPECTED or
        any(len(set(r[k] for r in all_items))!=len(all_items) for k in ("name","prompt","answer"))):
        raise ValueError("请检查重复项、样本数和训练划分。")
    return parts


def export(dest):
    groups=dataset()
    dest.mkdir(parents=True)
    manifest={}
    for k,items in groups.items():
        buf="".join(json.dumps(s,ensure_ascii=False)+"\n" for s in items).encode("utf8")
        (dest/(k+".jsonl")).write_bytes(buf)
        manifest[k]=dict(rows=len(items),sha256=hashlib.sha256(buf).hexdigest(),
                         keep=sum(not json.loads(r["answer"])["body"] for r in items))
        print(k,len(items),manifest[k]["keep"])
    blind.put(dest/"manifest.json",manifest)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("dest",type=Path)
    args=p.parse_args()
    if args.dest.exists():
        p.error("请选择新的输出目录")
    export(args.dest)
