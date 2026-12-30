"""Replay unstructured briefs through the real local reader and writer.

No network, clipboard, confirmation UI, corpus lookup or mutable project. All
answers are bound to one exact request, and the harness only makes test drafts.
See 原文试写.md for the on-disk contract and the limits of simulated confirmation.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import tempfile

from model import editor, source_reader, text_api


def _key(name, stage, prompt):
    # Bind even cosmetic prompt changes. The editor also checks all previous
    # answers so a revision cannot be replayed against a different first draft.
    raw=json.dumps([name,stage,prompt],ensure_ascii=False,separators=(",",":"))
    return name+"."+stage+"."+hashlib.sha256(raw.encode()).hexdigest()[:16]


def _accept(text,fields):
    """Verify the returned UTF-16 slices independently before test replay."""
    lines=re.split(r"\r\n?|\n",text)
    result={}
    for row in fields:
        quotes=[]
        for ref in row["refs"]:
            n=ref["line"]
            if not (1<=n==ref["end"]<=len(lines)):
                raise ValueError("原文引用行越界。")
            raw=lines[n-1].encode("utf-16-le")
            a,b=2*ref["left"],2*ref["right"]
            if not 0<=a<b<=len(raw):
                raise ValueError("原文引用位置越界。")
            quotes.append(raw[a:b].decode("utf-16-le"))
        if not quotes or "\n".join(quotes)!=row["value"] or row["field"] in result:
            raise ValueError("原文引用与所选字段不一致。")
        result[row["field"]]=row["value"]
        if row["field"]=="detail" and "keepLines" in row:
            result["keepLines"]=row["keepLines"]
    return result


def _run_one(name,case,unused,tasks,proof,jobs,outputs):
    text,mode,part=case["text"],case["mode"],case.get("part")
    try:
        prepared=source_reader.prepare(text,mode,part=part)
    except ValueError as error:
        return dict(state="check_source",reason=str(error))
    key=_key(name,"read",prepared["prompt"])
    record=dict(id=prepared["id"],omitted=prepared["omitted"])
    if key not in unused:
        tasks[key]=prepared["prompt"]
        return dict(record,state="needs_reader")
    # An invalid or misbound reader response is an input error, not silence.
    selection=source_reader.check(text,mode,prepared["id"],unused.pop(key),part=part)
    approved=_accept(text,selection["suggestions"])
    proof[name]=selection
    record.update(fields=list(approved),references=sum(len(s["refs"]) for s in selection["suggestions"]))
    record["missing"]=[k for k in ("name","date","place","account","detail") if not approved.get(k)]
    if not approved.get("name") or not approved.get("detail"):
        return dict(record,state="check_evidence",reason="缺少可定位的活动名或活动记录。")
    # The input cannot override the provider, flag an exercise as production,
    # pass raw text to a URL, or set any of the editor's confirmation fields.
    facts=dict(approved,mode=mode,demo=True,confirmed=True)
    if mode=="预告":
        facts["past_event"]=True
    job=dict(facts=facts,layout="mobile",reader="club",lineStrategy="campus",source="answers",answers=[])
    for n in range(editor.MAX_CALLS+1):
        try:
            run=editor.run(job)
        except ValueError as error:
            return dict(record,state="check_material",reason=str(error),calls=n)
        if run["state"]!="needs_answer":
            jobs[name]=job
            outputs[name]=run
            log=run.get("guidance",{}).get("club",{})
            return dict(record,state=run["state"],calls=n,origin=log.get("source","unspecified"),
                        fixed=log.get("cards",0),verified=log.get("verified"))
        if n==editor.MAX_CALLS:
            raise ValueError("超过编辑器允许的最大轮次。")
        request=run["task"]
        key=_key(name,"write"+str(n+1),request["id"]+"\n"+request["prompt"])
        if key not in unused:
            tasks[key]=request["prompt"]
            return dict(record,state="needs_writer",calls=n)
        job["answers"].append(dict(id=request["id"],reply=unused.pop(key)))


def replay(cases,*replies):
    if not isinstance(cases,dict) or not 1<=len(cases)<=100:
        raise ValueError("每次请提供 1 至 100 份材料。")
    unused={}
    for batch in replies:
        if not isinstance(batch,dict) or unused.keys() & batch.keys() or not all(
                isinstance(x,(str,dict)) for x in batch.values()):
            raise ValueError("每批答卷应为对象，题号不可重复。")
        unused.update(batch)
    tasks,proof,jobs,outputs,states={},{},{},{},{}
    for name,case in cases.items():
        if not isinstance(name,str) or not re.fullmatch(r"[\w-]{1,40}",name):
            raise ValueError("试题编号仅用 1 至 40 位文字、数字、下划线或短线。")
        if not isinstance(case,dict) or set(case) not in ({"text","mode"},{"text","mode","part"}):
            raise ValueError("每份材料只接受 text、mode 和可选的分场起始行 part。")
        states[name]=_run_one(name,case,unused,tasks,proof,jobs,outputs)
    if unused:
        raise ValueError("答卷中有过期、错批、错序或多余的题号。请从变化的第一轮起重新取题。")
    return dict(tasks=tasks,proof=proof,jobs=jobs,outputs=outputs,states=states)


def _load(path):
    return text_api.loads(path.read_text(encoding="utf-8-sig"))


def save(data,dest):
    if dest.exists() or dest.is_symlink():
        raise ValueError("请指定新的输出目录。")
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        work=Path(temp)/"round"
        work.mkdir(mode=0o700)
        for key in ("tasks","proof","jobs","outputs","states"):
            payload=json.dumps(data[key],ensure_ascii=False,indent=2,allow_nan=False)
            (work/(key+".json")).write_text(payload+"\n",encoding="utf-8")
        work.rename(dest)


def main():
    cli=argparse.ArgumentParser(description="在本机逐轮试写脱敏材料。只模拟核对，不批准发布，不调用任何模型。")
    cli.add_argument("cases",type=Path)
    cli.add_argument("answers",type=Path,nargs="*")
    cli.add_argument("-o","--out",type=Path,required=True)
    args=cli.parse_args()
    try:
        data=replay(_load(args.cases),*map(_load,args.answers))
        save(data,args.out)
    except (OSError, ValueError, UnicodeError) as exc:
        cli.error(str(exc))
    print(f"共 {len(data['states'])} 份，待答 {len(data['tasks'])} 题，有试读结果 {len(data['outputs'])} 份。")
    print("请在 states.json 看每份停在哪一步。仅供内部试写，未经人工核实。")


if __name__=="__main__":
    main()
