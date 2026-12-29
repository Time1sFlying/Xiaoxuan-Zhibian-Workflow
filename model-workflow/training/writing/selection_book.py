"""Package selected fictional trials, or tally offline sentence preferences. No accounts or network."""
import argparse
import base64
from collections import Counter
from hashlib import sha256
from io import BytesIO
from tempfile import TemporaryDirectory
import json
from pathlib import Path
from zipfile import ZipFile

from model import balance_word, guided_draft, mobile, opening, showcase, studio, word
from . import desk_checks, submissions

SCHEMA="sqtp.sentence-review.v1"
HIDDEN="先读来稿"
VISIBLE="看过推荐"
LABELS=("原模型","本机规则","微调模型")


def digest(text):
    return sha256(text.encode("utf8")).hexdigest()


def task(case,folder,key):
    data=studio.read(folder/(key+".json"))
    if not case or data.get("source")!=case or not case["facts"].get("demo") or data.get("errors") or data.get("error"):
        raise ValueError("只打包和预设虚构来稿完全一致、已核对的输出。")
    op=data["guidance"]["scene_opening"]
    if op.get("version") not in (opening.VERSION,opening.NUMBERED) or not op.get("accepted") or op["line"]!=data["copy"]["summary"]:
        raise ValueError("没有经过核对的完整选句。")
    return data,op


def question(base,key,rules=None,adapted=None):
    if key not in both():
        raise ValueError("请使用已收录的虚构稿编号")
    case=both()[key]
    data,op=task(case,base,key)
    if len(data["calls"])!=1 or data["calls"][0].get("adapted") is not False:
        raise ValueError("主稿需要一次独立的原模型选句。")
    call=data["calls"][0]
    prompt=call["prompt"]
    facts=case["facts"]
    material=guided_draft.public_lines(facts["detail"])
    rows=prompt.partition("<候选原句>\n")[2].partition("\n</候选原句>")[0].splitlines()
    numbered=op["version"]==opening.NUMBERED
    if numbered:
        rows=[s.partition("）")[2] for s in rows]
        idx=opening.pick(call["answer"],len(rows))
        returned=rows[idx-1] if idx and idx==op.get("pick") else ""
    else:
        returned=opening.parse(call["answer"],rows)
    template=opening.number_brief if numbered else opening.brief
    if (prompt!=template(facts["mode"],rows) or digest(prompt)!=call["sha256"]
            or not all(material.count(s)==1 for s in rows)
            or returned!=op["line"]):
        raise ValueError("候选句或实际回答不能对应到公开材料。")
    picks=[rows.index(op["line"])]
    if rules:
        local,r=task(case,rules,key)
        if r["version"]!=op["version"] or local["calls"] or r["origin"]!="本机规则" or r["line"]!=max(rows,key=opening._rank):
            raise ValueError("本机规则的记录不匹配。")
        picks.append(rows.index(r["line"]))
    if adapted:
        other,r=task(case,adapted,key)
        if (numbered or not rules or r["version"]!=op["version"] or len(other["calls"])!=1 or not other["calls"][0].get("adapted")
                or other["calls"][0]["prompt"]!=prompt or other["calls"][0]["seed"]!=call["seed"]
                or opening.parse(other["calls"][0]["answer"],rows)!=r["line"]):
            raise ValueError("微调记录与原模型采用的输入或采样条件不一致。")
        picks.append(rows.index(r["line"]))
    return dict(key=key,mode=facts["mode"],name=facts["name"],material=material,rows=rows,picks=picks,
                contract=op["version"],id=digest(prompt+"\n"+material),reason=op["reason"],caption=data["copy"]["poster"].splitlines()[1])


def both():
    return {**desk_checks.requests(),**submissions.requests()}


def same_word(rendered,doc):
    from zipfile import BadZipFile
    try:
        with ZipFile(doc) as item, ZipFile(rendered) as expected:
            if (sorted(item.namelist())!=sorted(expected.namelist()) or
                    any(item.getinfo(k).file_size!=expected.getinfo(k).file_size or
                        item.read(k)!=expected.read(k) for k in expected.namelist())):
                raise ValueError("Word 与校验版不一致。请用同一版本的程序重新导出。")
    except (BadZipFile,RuntimeError,OSError) as exc:
        raise ValueError("无法核对这份 Word，请重新导出。") from exc


def attach(base,q,assets):
    """Rebuild only mobile markup from the checked plan. Never use raw provider HTML."""
    k=q["key"]
    root=base/"exports"/k
    record=studio.read(base/(k+".json"))
    proof=studio.read(root/"审核.json")
    plan=studio.read(root/"版式.json")
    facts=studio.read(root/"project.json")["facts"]
    if (proof["errors"] or not plan.get("demo") or not plan.get("reader") or
            studio.checksum(facts)!=proof.get("facts_hash") or
            any(facts.get(k,"")!=v for k,v in record["source"]["facts"].items()) or
            plan["event_id"]!=proof["event_id"] or studio.checksum(plan)!=proof["layout"]["hash"] or
            studio.read(root/"稿件.json")!=record["copy"] or studio.checksum(record["copy"])!=proof["response_hash"] or
            plan["summary"]!=q["rows"][q["picks"][0]]):
        raise ValueError("试读版式与这轮自动结果不一致。")
    src={}
    page=mobile.edition_data(root,plan,{},src)
    for sha,uri in src.items():
        if sha not in assets:
            blob=word.compact_picture(base64.b64decode(uri.partition(",")[2],validate=True))
            mime="image/png" if blob.startswith(b"\x89PNG") else "image/jpeg"
            assets[sha]="data:"+mime+";base64,"+base64.b64encode(blob).decode("ascii")
    # A compact office export with native, editable text from this very generation.
    doc=root/"秀米轻量稿.docx"
    if not doc.is_file() or doc.is_symlink() or doc.stat().st_size>4_500_000:
        raise ValueError("需要同批的轻量 Word 文件。")
    # A matching place and summary do not rule out an unrelated paragraph,
    # a swapped image, tracked edits or an extra attachment. Re-render and
    # compare every member before passing the original to the offline reader.
    rendered=BytesIO()
    word.document(plan,{name:src[sha] for name,sha in page["media"].items()},rendered,light=True)
    same_word(rendered,doc)
    q.update(article=page["article"],media=page["media"],poster=showcase._picture(root/"海报与封面","海报",(1200,1800)),
             doc=base64.b64encode(doc.read_bytes()).decode("ascii"))
    return doc


def questions(args):
    if not 1<=len(args.only)<=12 or len(set(args.only))!=len(args.only):
        raise ValueError("每份校读页选一至十二篇不同的来稿。")
    batch=[question(args.base,key,args.rules,args.adapted) for key in args.only]
    if len({q['contract'] for q in batch})>1:
        raise ValueError('请用同一轮选句方式打包。')
    return batch


def build(args):
    data=questions(args)
    if args.out.suffix.lower()!=".html" or args.out.exists():
        raise ValueError("请另存一份新的 HTML。")
    assets={}
    docs=[attach(args.base,q,assets) for q in data]
    if args.balance:
        with TemporaryDirectory() as tmp:
            targets=[Path(tmp)/(q["key"]+".docx") for q in data]
            report=balance_word.checked_copies(docs,targets)
            for q,file,result in zip(data,targets,report):
                q["doc"]=base64.b64encode(file.read_bytes()).decode("ascii")
                q["adjusted"]=len(result["changed"])
                q["issues"]=sum(len(x["issues"]) for x in result["after"])
    web=Path(__file__).with_name("selection.html").read_text(encoding="utf8")
    web=web.replace("/*MOBILE*/",mobile.CSS).replace("__DATA__",mobile.json_safe(dict(
        schema=SCHEMA,labels=LABELS[:len(data[0]["picks"])],cases=data,assets=assets)))
    if args.blind:
        web=web.replace("get('first')??'0'","get('first')??'1'")
    if len(web.encode())>45_000_000:
        raise ValueError("素材过多，请拆成两组试读。")
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open("x",encoding="utf8") as f:
        f.write(web)


def score(data,files):
    """Count independent first choices separately. Files identify sessions, never people."""
    import re
    groups={s:Counter()for s in (HIDDEN,VISIBLE)}
    by_id={r["id"]:r for r in data}
    seen=set()
    counts=Counter()
    if not 1<=len(files)<=500:
        raise ValueError("每次汇总 1 到 500 份反馈。")
    for file in files:
        if file.stat().st_size>20_000:
            raise ValueError("意见文件过大。")
        obj=json.loads(file.read_text(encoding="utf8"))
        if (not isinstance(obj,dict) or set(obj)!={"schema","round","picks"} or obj["schema"]!=SCHEMA or
                not isinstance(obj["round"],str) or not re.fullmatch("[0-9a-f]{24}",obj["round"]) or obj["round"] in seen
                or not isinstance(obj["picks"],list) or not 1<=len(obj["picks"])<=len(data)):
            raise ValueError("意见重复或来源不符。同一页多次导出时只选最后一份。")
        seen.add(obj["round"])
        used=set()
        for pick in obj["picks"]:
            if (not isinstance(pick,dict) or set(pick)!={"id","index","before"} or not isinstance(pick["id"],str)
                    or pick["id"] not in by_id or pick["id"] in used
                    or type(pick["before"]) is not bool or type(pick["index"]) is not int
                    or not -1<=pick["index"]<len(by_id[pick["id"]]["rows"])):
                raise ValueError("意见编号、题目或选择超出范围。")
            item=by_id[pick["id"]]
            used.add(pick["id"])
            group=groups[HIDDEN if pick["before"] else VISIBLE]
            group["选择数"]+=1
            group["都不选"]+=int(pick["index"]==-1)
            counts[(item["key"],pick["index"],pick["before"])]+=1
            for label,index in zip(LABELS,item["picks"]):
                group[label+"一致"]+=int(index==pick["index"])
    return dict(文件数=len(seen),说明="同一人可以多次打开网页。记录单位为一次页面内的最终选择，不推断独立人数。",
                分组={k:dict(v) for k,v in groups.items()},
                明细=[dict(稿号=k,候选序号=i+1,先读来稿=b,数量=n)for (k,i,b),n in sorted(counts.items())])


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base",type=Path)
    cli.add_argument("--rules",type=Path)
    cli.add_argument("--adapted",type=Path)
    cli.add_argument("--blind",action="store_true",help="默认先选再看，隐藏推荐句和汇总入口")
    cli.add_argument("--balance",action="store_true",help="用本机浏览器复核下载稿的五档换行")
    cli.add_argument("--only",nargs="+",required=True)
    action=cli.add_mutually_exclusive_group(required=True)
    action.add_argument("--out",type=Path)
    action.add_argument("--score",nargs="+",type=Path)
    args=cli.parse_args()
    if args.score:
        print(json.dumps(score(questions(args),args.score),ensure_ascii=False,indent=2))
    else:
        build(args)


if __name__=="__main__":
    main()
