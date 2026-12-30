"""Offline intake evaluation. Never count a clickable hint as an automatic fill.

Run after freezing the extractor and independent labels. Saved predictions may
come from another checkout. Summary reports carry IDs and counts only.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from . import plan_pool

FIELDS=("name","account","date","place","detail","signup")
STATES=("explicit","ambiguous","multiple","missing")
COUNTS=("explicit","auto","exact","hint","hintExact","line","hintLine",
        "uncertain","uncertainFilled","uncertainHint")


def _normal(s):
    # Do not normalize negatives, ranges, punctuation, quotes or qualifiers.
    return re.sub(r"\s+","",s)


def _read(file):
    return json.loads(Path(file).read_text(encoding="utf-8"))


def _span(lines,ref):
    """Read the same 1-based lines and UTF-16 offsets as the browser."""
    a,b=ref["line"],ref["end"]
    if not (type(a) is type(b) is int and 1<=a<=b<=len(lines)):
        raise ValueError("原文行号越界")
    value="\n".join(lines[a-1:b])
    if "left" in ref or "right" in ref:
        data=value.encode("utf-16-le")
        lo,hi=ref["left"],ref["right"]
        if not (type(lo) is type(hi) is int and 0<=lo<hi<=len(data)//2):
            raise ValueError("原文选择范围越界")
        value=data[2*lo:2*hi].decode("utf-16-le")
    if not value.strip():
        raise ValueError("原文选择为空")
    return value


def evaluate(lines,labels,item):
    """Score six labelled fields. Evidence overlap is not semantic accuracy."""
    if set(labels["fields"])!=set(FIELDS):
        raise ValueError("独立复核须标明六个字段")
    proof=item.get("proof",{})
    out={}
    for key in FIELDS:
        truth=labels["fields"][key]
        state=truth["state"]
        marked=truth["lines"]
        value=item.get(key,"")
        if (state not in STATES or not isinstance(marked,list) or
                any(type(n) is not int or n<1 or n>len(lines) for n in marked) or
                not isinstance(value,str) or not isinstance(truth.get("value"),str)):
            raise ValueError("请核对复核状态、行号与字段类型")
        target=_normal(truth["value"])
        if state=="explicit" and not (target and marked):
            raise ValueError("明确字段须有参考值和原文行号")
        value=_normal(value)
        refs=[r for r in proof.get("locations",[]) if r["field"]==key and r.get("used")]
        hints=[r for r in proof.get("supplements",[]) if r["field"]==key and not value]
        spans=[_span(lines,r) for r in hints]
        def touched(r):
            return any(r["line"]<=n<=r["end"] for n in marked)
        counter=Counter()
        if state=="explicit":
            counter["explicit"]=1
            if value:
                counter["auto"]=1
                counter["exact"]=int(value==target)
                counter["line"]=int(any(touched(r) and value in _normal(_span(lines,r)) for r in refs))
            elif hints:
                counter["hint"]=1
                counter["hintExact"]=int(any(target==_normal(v) for v in spans))
                counter["hintLine"]=int(any(touched(r) for r in hints))
        else:
            counter["uncertain"]=1
            counter["uncertainFilled"]=int(bool(value))
            counter["uncertainHint"]=int(bool(hints))
        out[key]=dict(counter)
    return out


def run(manifest,labels,stored=None):
    """Check hashes before scoring and reject differing ID sets."""
    manifest=Path(manifest).resolve()
    records=plan_pool.load(manifest)
    ids={r["id"] for r in records}
    if ids!=set(labels) or (stored is not None and ids!=set(stored)):
        raise ValueError("材料、答案、预测编号不一致")
    per={key:Counter({k:0 for k in COUNTS}) for key in FIELDS}
    counts=Counter({"compound":0,"detected":0,"otherSelected":0,"parts":0})
    by_id={}
    if stored is None:
        from model import center
    for record in records:
        key=record["id"]
        text=(manifest.parent/record["path"]).read_text(encoding="utf-8")
        item=stored[key] if stored is not None else center.extract(text,False,with_proof=True)
        annotated=labels[key]
        multi=annotated["sourceType"] in ("多场","混合")
        parts=bool(item.get("proof",{}).get("parts"))
        counts.update(compound=int(multi),detected=int(multi and parts),
                      otherSelected=int(not multi and parts),parts=int(parts))
        result=evaluate(text.splitlines(),annotated,item)
        by_id[key]=dict(compound=multi,parts=parts,fields=result)
        for k,v in result.items():
            per[k].update(v)
    totals=Counter({k:0 for k in COUNTS})
    for counter in per.values():
        totals.update(counter)
    return dict(schema="sqtp.intake-eval.v1",documents=len(records),grouping=counts,
                counts=totals,fields=per,records=by_id)


def main():
    parser=argparse.ArgumentParser(description="本机核对策划书原文定位、实际填入和待选项")
    parser.add_argument("manifest",type=Path)
    parser.add_argument("labels",type=Path)
    parser.add_argument("--predictions",type=Path,help="可用相同材料旧版本的离线提取结果")
    parser.add_argument("--out",type=Path,help="仅写汇总和各编号判定，不含原文")
    args=parser.parse_args()
    result=run(args.manifest,_read(args.labels),_read(args.predictions) if args.predictions else None)
    if args.out:
        if args.out.exists():
            raise ValueError("结果文件已存在，请选新路径")
        args.out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:result[k] for k in ("documents","grouping","counts")},ensure_ascii=False))


if __name__=="__main__":
    main()
