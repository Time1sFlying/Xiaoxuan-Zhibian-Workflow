"""Package two matched readings of the same fictional briefs for offline use.

A student sheet contains the public material and the merged alternatives only.
The key, scores, raw calls, paths and notes never enter that document. A second
local report joins the identical sheet with the key and the editor's grades.
"""
from collections import Counter
import argparse
import hashlib
import json
from pathlib import Path
import re

from . import blind
from .run import requests_for

SCHEMA="sqtp.copy-reader.v1"
PARTS=("body","full")
PUBLIC=("name","mode","detail","account","place","date","audience","deadline","signup")
TAGS=("对象或分工","步骤或条件","标题太泛","用词生硬","内容重复","报名难找","其他问题")
TEMPLATE=Path(__file__).with_suffix(".html")


def digest(record):
    raw=json.dumps(record,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()
    return hashlib.sha256(raw).hexdigest()[:24]


def article(raw,part):
    if raw is None:
        return None
    if not isinstance(raw,dict) or not isinstance(raw.get("body"),str):
        raise ValueError("候选正文格式不正确。")
    if part=="body":
        if any(raw.get(k) for k in blind.FIELDS if k!="body"):
            raise ValueError("请先生成一轮只含正文的盲读。")
        return dict(body=raw["body"])
    opt=raw.get("title_options") or []
    if (any(not isinstance(raw.get(k),str) for k in ("title","summary","poster"))
            or not isinstance(opt,list) or not all(isinstance(x,str) for x in opt)):
        raise ValueError("请使用完整成稿，复核标题、摘要、备选标题和海报。")
    return dict(body=raw["body"],title=raw["title"],summary=raw["summary"],poster=raw["poster"],options=opt)


def pack(body,full,jobs,*,graded=False):
    """Verify both blind readings, comparing the body by version before merging."""
    cases={}
    rows={}
    expected=None
    manuscripts={}
    keys={}
    for part,src in zip(PARTS,(Path(body),Path(full))):
        mapping=json.loads(blind.read(src/"mapping.json"))["table"]
        ratings={}
        if graded:
            for g in blind.score(src,src/"ratings.tsv")["ledger"]:
                ratings[g["id"]]=dict(grade=g["grade"],note=g["note"])
        seen=set()
        used=set()
        for line in blind.read(src/"read.jsonl").splitlines():
            task=json.loads(line)
            name=task["key"]
            if name in seen or name not in jobs or task["source"]!=jobs[name]:
                raise ValueError("两轮题号和来源材料必须完全一致。")
            seen.add(name)
            f=jobs[name]["facts"]
            public={k:f[k] for k in PUBLIC if f.get(k)}
            if f["mode"]!="预告":
                public.pop("signup",None)
            if set(("name","mode","detail"))-set(public) or not all(isinstance(x,str) for x in public.values()):
                raise ValueError("活动资料请使用文本。")
            cid=keys.setdefault(name,"q"+str(len(keys)+1).zfill(2))
            entry=cases.setdefault(name,dict(id=cid,facts=public,style=jobs[name].get("style","")))
            options=entry[part]=[]
            methods={}
            unique=set()
            for alt in task["choices"]:
                key=alt["id"]
                item=mapping.get(key)
                if (not re.fullmatch(r"[0-9]{3,6}",key) or not item or item.get("key")!=name
                        or key in used or not item["methods"]):
                    raise ValueError("稿件编号与分组记录不一致。")
                used.add(key)
                copy=article(alt["copy"],part)
                stamp=digest(copy)
                if stamp in unique:
                    raise ValueError("同题相同版本应只出现一次。")
                unique.add(stamp)
                options.append(dict(id=key,copy=copy))
                for method in item["methods"]:
                    if method in methods:
                        raise ValueError("同一流程有多份稿件。")
                    text=copy["body"] if copy else None
                    if part=="body":
                        manuscripts[(method,name)]=text
                    elif (method,name) not in manuscripts or manuscripts[(method,name)]!=text:
                        raise ValueError("两轮正文有变化，不能合并。")
                    methods[method]=dict(id=key,**ratings.get(key,{}))
            if expected is None:
                expected=sorted(methods)
            if sorted(methods)!=expected or not 2<=len(methods)<=8:
                raise ValueError("每题都要提供同样的 2 到 8 组结果。")
            rows.setdefault(cid,{})[part]=methods
        if seen!=set(jobs) or used!=set(mapping):
            raise ValueError("两轮需要覆盖全部题目与稿件。")
    if not cases:
        raise ValueError("未找到题目。")
    public=dict(schema=SCHEMA,cases=list(cases.values()),tags=list(TAGS))
    public["set"]=digest(public)
    private=dict(versions=expected,byCase=rows,graded=graded)
    return public,private


def _js(data):
    return (json.dumps(data,ensure_ascii=False,separators=(",",":"))
            .replace("<",r"\u003c").replace(">",r"\u003e").replace("&",r"\u0026")
            .replace("\u2028",r"\u2028").replace("\u2029",r"\u2029"))


def render(sheet,report=None):
    payload={"sheet":sheet}
    if report is not None:
        payload["report"]=report
    html=TEMPLATE.read_text(encoding="utf8")
    if html.count("@@PAYLOAD@@")!=1:
        raise ValueError("读稿模板不完整。")
    return html.replace("@@PAYLOAD@@",_js(payload))


def verify(sheet,record):
    """Feedback carries only random ballot IDs, choices and fixed reason tags."""
    if (not isinstance(record,dict) or set(record)!={"schema","set","ballot","votes"}
            or record["schema"]!=SCHEMA or record["set"]!=sheet["set"]
            or not isinstance(record["ballot"],str) or not re.fullmatch("[0-9a-f]{32}",record["ballot"])
            or not isinstance(record["votes"],list) or not record["votes"]):
        raise ValueError("反馈不属于这组稿件或缺少选择。")
    allowed={(c["id"],part):{r["id"] for r in c[part] if r["copy"]} for c in sheet["cases"] for part in PARTS}
    seen=set()
    for r in record["votes"]:
        if not isinstance(r,dict) or set(r)!={"case","part","choices","tags"} or any(
                not isinstance(r[s],str) for s in ("case","part")):
            raise ValueError("题号或轮次不正确。")
        k=(r["case"],r["part"])
        if k not in allowed or k in seen:
            raise ValueError("同一题同一轮只能选一次。")
        seen.add(k)
        for field,valid in (("choices",allowed[k]),("tags",set(TAGS))):
            values=r[field]
            if (not isinstance(values,list) or not all(isinstance(x,str) and x in valid for x in values)
                    or len(values)!=len(set(values))):
                raise ValueError("反馈包含重复或不存在的稿件或原因。")
    return record


def tally(sheet,index,records):
    """Count each matched version once per vote, including explicit ties."""
    ids=set()
    results={p:dict(answers=0,none=0,picked={k:0 for k in index["versions"]},tags=Counter()) for p in PARTS}
    for obj in records:
        record=verify(sheet,obj)
        if record["ballot"] in ids:
            raise ValueError("同一份反馈重复导入，请只保留最后导出的版本。")
        ids.add(record["ballot"])
        for vote in record["votes"]:
            part=vote["part"]
            target=results[part]
            target["answers"]+=1
            target["none"]+=not vote["choices"]
            target["tags"].update(vote["tags"])
            for version,entry in index["byCase"][vote["case"]][part].items():
                target["picked"][version]+=entry["id"] in vote["choices"]
    return dict(ballots=len(ids),parts=results)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("body",type=Path,help="正文盲评目录")
    p.add_argument("full",type=Path,help="全稿盲评目录")
    p.add_argument("--split",choices=("field","unseen","develop","all","campus"),default="field")
    p.add_argument("--reader",type=Path,help="发给试读者的独立 HTML，不含答案和评语")
    p.add_argument("--report",type=Path,help="给组织者的 HTML，可在本机导入反馈")
    p.add_argument("--graded",action="store_true",help="将两个 ratings.tsv 中的初评加入组织者报告")
    p.add_argument("--tally",type=Path,nargs="+",help="只读同一组反馈 JSON，打印计票结果")
    args=p.parse_args()
    paths=[x for x in (args.reader,args.report) if x]
    if not paths and not args.tally:
        p.error("请指定试读页、组织者报告或需要汇总的反馈。")
    if any(x.suffix.lower()!=".html" or x.exists() for x in paths) or len({x.resolve() for x in paths})!=len(paths):
        p.error("请为每个输出选择不同且尚不存在的 HTML 路径。")
    try:
        sheet,index=pack(args.body,args.full,requests_for(args.split),graded=args.graded)
        if args.tally:
            if any(x.stat().st_size>512000 for x in args.tally):
                raise ValueError("文件过大，请使用试读页导出的反馈。")
            print(json.dumps(tally(sheet,index,[json.loads(blind.read(x)) for x in args.tally]),ensure_ascii=False,indent=2))
        for dest in paths:
            dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open("x",encoding="utf8") as out:
                out.write(render(sheet,index if dest==args.report else None))
            print(dest.name,len(sheet["cases"]),"场")
    except (ValueError,KeyError,TypeError,OSError) as exc:
        p.error(str(exc))


if __name__=="__main__":
    main()
