"""Materialise invitation exercises. No documents or historical accounts are inputs."""
import argparse
import csv
from collections import Counter
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from model import guidance, guided_draft, invitation, publication


def exercise_prefix(kind, with_host, layout, reader):
    # Supply the same high-level directions and reading preferences as the studio.
    # No names, institutional identities, private plans or dates enter the answers.
    material = ("每人写一张画纸。同桌传阅并写一句匿名留言。翻到背面换位重写。可以不分享。"
                if kind == "paper" else "动手体验")
    if with_host:
        material += "主持人将示范。"
    task = dict(name="成长工作坊" if kind == "paper" else "手作体验", mode="预告",
                signup="填表", detail=material)
    import_context = guided_draft.purpose(task)
    return "\n".join([guidance.directions("copy"), import_context,
                     publication.guidance(layout,publication.resolve(reader))])


def exercises(*,compact=False):
    seen = set()
    for kind, filename in (("paper", "传纸邀请.tsv"),("craft","动手邀请.tsv")):
        lines = (HERE / filename).read_text(encoding="utf8").splitlines()
        for index, row in enumerate(csv.reader(lines,delimiter="\t",quoting=csv.QUOTE_NONE),1):
            if not row or row[0].startswith("#"):
                continue
            if len(row)!=9:
                raise ValueError(f"{filename} 第 {index} 行字段数错误")
            split, name, hook, first, last, *copy = row
            if split not in ("train","valid","test") or name in seen:
                raise ValueError("分组或题名重复 " + name)
            seen.add(name)
            item = dict(kind=kind, hook="" if hook=="－" else hook, first=first, last=last)
            answer = dict(zip(invitation.KEYS,copy))
            if not all(3<=len(v)<=invitation.LIMITS[k] and v.endswith(("。","？")) for k,v in answer.items()):
                raise ValueError("段落长度或标点异常 " + name)
            if "".join(copy).count("？")>1:
                raise ValueError("反复提问 " + name)
            if kind=="paper" and item["hook"] and not ("“"+hook+"”" in copy[0].replace("。”","”") and "".join(copy).count(hook)==1):
                raise ValueError("示例引用错误 " + name)
            layout, reader = [("letter","yunfeng"), ("letter","club"), ("feature","lantian"),
                              ("letter","yunfeng")][index%4]
            shared = exercise_prefix(kind, index%3!=0 and kind=="paper", layout,reader)
            msg = invitation.desk_prompt(item) if compact else shared + "\n" + invitation.prompt(item)
            yield split, dict(name=name, prompt=msg, answer=json.dumps(answer,ensure_ascii=False,separators=(",",":")))


def build(out,*,compact=False):
    rows = list(exercises(compact=compact))
    for key in ("prompt","answer"):
        if len({row[key] for _,row in rows})!=len(rows):
            raise ValueError("重复的训练素材或答案")
    groups = Counter(split for split,row in rows)
    if set(groups)!={"train","valid","test"}:
        raise ValueError("需要三个独立分组")
    out.mkdir(parents=True,exist_ok=False)
    for group in groups:
        with (out/(group+".jsonl")).open("x",encoding="utf8") as f:
            for split,item in rows:
                if split==group:
                    print(json.dumps(item,ensure_ascii=False),file=f)
    return dict(groups)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    parser.add_argument("--compact",action="store_true",help="只给写手叙事提纲，不夹带排版和核对要求")
    args=parser.parse_args()
    print(build(args.out,compact=args.compact))
