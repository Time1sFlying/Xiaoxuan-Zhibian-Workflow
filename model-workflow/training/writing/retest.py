"""Use the same unseen paragraphs, different input formats. Evaluate prose and format separately."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

from model import paragraph
from . import assess_paragraphs as review, paragraphs

METHODS={"base":"original", "wire":"wire","care":"care","fit":"original","fcare":"care"}
SEEDS=review.SEEDS
COMPARE=(("base","wire"),("wire","care"),("base","fit"),("care","fcare"),("fit","fcare"))
SOURCE=Path(__file__).with_name("整段复测.tsv")


def jobs(path=SOURCE):
    used={q["evidence"] for group in paragraphs.dataset().values() for q in group}
    data={}
    with path.open(encoding="utf8",newline="") as handle:
        rows=csv.reader(handle,delimiter="\t")
        if next(rows)!=["编号","类型","活动名","公开段落"]:
            raise ValueError("复测表头不符")
        for key,mode,name,source in rows:
            if not (key and name and source) or key in data or source in used:
                raise ValueError("复测材料缺失、重复或已用于上一轮")
            data[key]=dict(mode=mode,source=source)
            used.add(source)
    if len(data)!=16 or sum(x["mode"]=="预告" for x in data.values())!=10:
        raise ValueError("需要 10 段预告和 6 段回顾")
    return data


def setup(weights):
    tasks=jobs()
    prompts={form:[dict(id=k,prompt=paragraph.brief(**record,form=form)) for k,record in tasks.items()]
             for form in dict.fromkeys(METHODS.values())}
    meta={form:review.fingerprint(json.dumps(values,ensure_ascii=False)) for form,values in prompts.items()}
    adapter=weights/"adapters.safetensors"
    if not (weights/"adapter_config.json").is_file() or not adapter.is_file():
        raise ValueError("请提供本轮整段改写的权重目录")
    meta.update(adapter=hashlib.sha256(adapter.read_bytes()).hexdigest(),seeds=list(SEEDS),names=list(METHODS))
    return tasks,prompts,meta


def sample(out,weights):
    # Lazy import. Preparing and grading a reading sheet never needs the model.
    from training.workshop import sample as ml
    _,prompts,meta=setup(weights)
    out.mkdir(parents=True,exist_ok=False)
    for key,rows in dict(prompts,setup=meta).items():
        (out/(key+".json")).write_text(json.dumps(rows,ensure_ascii=False),encoding="utf8")
    model,tok=ml.load(str(ml.MODEL),tokenizer_config={"trust_remote_code":False})
    for key,form in METHODS.items():
        if key=="fit":
            ml.load_adapters(model,str(weights))
            model.eval()
        ml.collect(model,tok,prompts[form],out/(key+".jsonl"),SEEDS)


def extract(raw):
    """For grading only. Accept at most one recognised field, never '原文'."""
    def pairs(rows):
        if len(dict(rows))!=len(rows):
            raise ValueError("重复键")
        return dict(rows)
    try:
        obj=json.loads(raw,object_pairs_hook=pairs)
    except (ValueError,RecursionError,TypeError):
        return ""
    if type(obj)!=dict:
        return ""
    fields=[obj[k] for k in ("text","正文","content") if k in obj]
    return fields[0] if len(fields)==1 and isinstance(fields[0],str) and fields[0].strip() else ""


def blind(out,weights):
    tasks,prompts,meta=setup(weights)
    if review.read(out/"setup.json")!=meta or any(
            review.read(out/(k+".json"))!=v for k,v in prompts.items()):
        raise ValueError("权重、题目或采样设置不匹配")
    answers=[]
    for method,form in METHODS.items():
        expected={(p["id"],seed):review.fingerprint(p["prompt"]) for p in prompts[form] for seed in SEEDS}
        for line in (out/(method+".jsonl")).read_text(encoding="utf8").splitlines():
            row=json.loads(line)
            key,seed,raw=row["id"],row["seed"],row["s"]
            if (type(seed) is not int or not isinstance(raw,str) or not isinstance(row["prompt_hash"],str)
                    or row["prompt_hash"]!=expected.pop((key,seed),None)):
                raise ValueError("请检查题号、种子、提示和重复答卷")
            text=extract(raw)
            answers.append(dict(key=key,method=method,seed=seed,invalid=not text,text=text or "〔无法提取〕",
                                formatted=bool(paragraph.parse(raw)),same=text==tasks[key]["source"]))
        if expected:
            raise ValueError("缺少答卷")
    return review.hide(tasks,answers,637975)


def score(records,ratings):
    report=review.score(records,ratings,methods=tuple(METHODS),compare=COMPARE)
    for key,stat in report["grades"].items():
        rows=[v for v in report["records"] if v["method"]==key]
        ready=[r for r in rows if r["formatted"] and r["grade"]=="A"]
        stat.update(format_errors=sum(not r["formatted"] for r in rows),
                    unchanged=sum(r["same"] for r in rows),
                    ready=len(ready),edited_ready=sum(not r["same"] for r in ready))
    return report


def keep(p,data):
    if p.is_file() and review.read(p)==data:
        return
    with p.open("x",encoding="utf8") as f:
        json.dump(data,f,ensure_ascii=False,indent=2)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out",type=Path)
    ap.add_argument("weights",type=Path)
    ap.add_argument("--sample",action="store_true")
    ap.add_argument("--ratings",type=Path)
    args=ap.parse_args()
    if args.sample:
        sample(args.out,args.weights)
    groups,refs=blind(args.out,args.weights)
    keep(args.out/"blind.json",groups)
    if args.ratings:
        report=score(refs,args.ratings.read_text(encoding="utf8"))
        keep(args.out/"separate.json",report)
        print(json.dumps(report["grades"],ensure_ascii=False))
