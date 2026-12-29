"""Cross two fixed briefs with base and adapted authors on new fictional events.

Raw replies, rule acceptance and editorial preferences are separate. Names of
the models and the rules can be hidden for an independent first reading.
"""
import argparse
import hashlib
import json
import random
from collections import Counter
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from model import reader_line
from training.workshop import compare_readers

# No original article or user plan in these exercises. Do not use them for fitting.
FRESH = (
    ("杂志", "从过刊里挑一幅封面，给这期杂志换个名字。", "过刊|封面|杂志"),
    ("弦乐", "每人选一小段想听的曲子，乐团按票数排演。", "乐团|曲子|想听"),
    ("明信片", "你来决定把明信片寄给谁，社员演示怎么盖纪念戳。", "明信片|寄给|纪念戳"),
    ("夜读", "从书架上挑一本书，读书会的同学会念书里的第一句。", "书架|书里|读书|第一句"),
    ("队服", "队服背后的号码由你自己选，美术组帮忙印好。", "队服|号码"),
    ("晚餐", "每人写下一道想加进食堂夜宵菜单的菜，交给食堂的师傅。", "食堂|夜宵|菜单"),
    ("侧光", "固定机位，换两种打光方向，对照人像鼻子旁边的阴影。", "打光|阴影|人像"),
    ("水面", "在桥上和水边各拍一张倒影，把两张照片并排比较。", "水边|倒影|照片|桥上"),
    ("双簧", "给同一段动画配上两种笑声，听听主角的语气。", "动画|笑声|语气|主角"),
    ("发音", "同一句话试着把重音放在不同的字上，听听意思有没有变化。", "意思|重音|同一句"),
    ("触感", "把两张厚度不同的纸对折，摸摸折痕。", "折痕|厚度|对折"),
    ("信号旗", "从看台最前排和最后排看同一面信号旗，比较它的图案。", "信号旗|图案|看台"),
    ("木工", "木工社员教大家用砂纸打磨木勺的手柄。", "木勺|手柄|砂纸"),
    ("候场", "和后台的师姐一起给待演的戏服缝一颗扣子。", "戏服|扣子|师姐|后台"),
    ("合奏", "鼓手在一旁打拍子，大家跟着节奏弹一段贝斯。", "鼓手|节奏|贝斯|拍子"),
    ("标本", "跟社员把晒干的小草夹进标本册，写好采集地点。", "小草|标本|采集"),
    ("排字", "沿着铅字盘找出社刊的名字，排出刊头。", "铅字|刊头|社刊"),
    ("电影", "在剪辑室请学长示范怎样给片尾加字幕。", "字幕|剪辑室|片尾|学长"),
)


def build():
    seen={s for _,s,_ in compare_readers.CAMPUS}
    cases=compare_readers.build(FRESH)
    if any(c["text"] in seen for c in cases):
        raise ValueError("与既有测试材料重复")
    return [dict(c, id=mode+"-"+c["id"], version=mode,
                 prompt=c["prompt"] if mode=="first" else reader_line.direct(c["text"],c["aim"]))
            for mode in ("first","direct") for c in cases]


def inspect(cases,files,seeds):
    source=build()
    if cases!=source or len(files)!=2 or not seeds or len(set(seeds))!=len(seeds):
        raise ValueError("提示词、两个答卷文件或随机种子不匹配")
    by_id={c["id"]:c for c in source}
    expected={(k,s) for k in by_id for s in seeds}
    result=[]
    for name,path in zip(("base","adapted"),files):
        used=set()
        for row in path.read_text(encoding="utf8").splitlines():
            x=json.loads(row)
            key=x["id"],x["seed"]
            if key in used or key not in expected:
                raise ValueError("重复或额外的回答")
            c=by_id[x["id"]]
            if hashlib.sha256(c["prompt"].encode()).hexdigest()!=x["prompt_hash"]:
                raise ValueError("提示词与回答不配对")
            used.add(key)
            try:
                item=json.loads(x["s"])
            except ValueError:
                item=None
            ok=isinstance(item,dict) and set(item)=={"lead"} and isinstance(item["lead"],str)
            text=item["lead"].strip() if ok else ""
            issue=("原答无效" if not ok else "主动留空" if not text else
                   reader_line.validate_direct(text,c["text"],c["aim"]))
            result.append(dict(name=x["id"].split("-",1)[1],version=c["version"],model=name,
                               seed=x["seed"],evidence=c["text"],aim=c["aim"],raw=x["s"],lead=text,
                               issue=issue,admitted=not issue))
        if used!=expected:
            raise ValueError("缺少回答，不能减少分母")
    return result


def blind(result,seed):
    """Keep duplicates as repeated votes in the full ledger but read them only once."""
    unique=list(dict.fromkeys((item["name"],item["evidence"],item["lead"]) for item in result))
    random.Random(seed).shuffle(unique)
    return [dict(id=i,name=name,source=fact,line=line)
            for i,(name,fact,line) in enumerate(unique,1)]


def ledger(answers,review,labels):
    if (set(labels)!=set(range(1,len(review)+1)) or set(labels.values())-set("ABCD")
            or any((labels[r["id"]]=="D") != (not r["line"]) for r in review)):
        raise ValueError("每项均须逐句判断，只有无句可读时标为 D，另查原答是否有效")
    table={(item["name"],item["source"],item["line"]):labels[item["id"]] for item in review}
    return [dict(row,rating=table[(row["name"],row["evidence"],row["lead"])]) for row in answers]


def summary(answers):
    totals={}
    for mode in ("first","direct"):
        for model in ("base","adapted"):
            rows=[r for r in answers if r["version"]==mode and r["model"]==model]
            totals[mode+"-"+model]=dict(total=len(rows),program=sum(r['admitted'] for r in rows),
                empty=sum(r["issue"]=="主动留空" for r in rows),
                invalid=sum(r["issue"]=="原答无效" for r in rows),
                rating=dict(Counter(r["rating"] for r in rows)),
                admitted=dict(Counter(r["rating"] for r in rows if r['admitted'])))
    return totals


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    s=p.add_subparsers(dest="task",required=True)
    s.add_parser("cases").add_argument("dest",type=Path)
    for name in ("blind","score"):
        cmd=s.add_parser(name)
        cmd.add_argument("cases",type=Path)
        cmd.add_argument("folder",type=Path)
        cmd.add_argument("--seeds",type=int,nargs="+",default=[42,93])
        cmd.add_argument("--shuffle",type=int,default=151)
        if name=="score":
            cmd.add_argument("ratings",type=Path)
    a=p.parse_args()
    if a.task=="cases":
        with a.dest.open("x",encoding="utf8") as stream:
            json.dump(build(),stream,ensure_ascii=False,indent=2)
    else:
        raw=inspect(json.loads(a.cases.read_text(encoding="utf8")),
                    [a.folder/(name+".jsonl") for name in ("base","adapted")],a.seeds)
        batch=blind(raw,a.shuffle)
        if a.task=="blind":
            for row in batch:
                print(json.dumps(row,ensure_ascii=False))
        else:
            labels={}
            for entry in a.ratings.read_text(encoding="utf8").splitlines():
                row=json.loads(entry)
                if row["id"] in labels or batch[row["id"]-1]!={k:v for k,v in row.items() if k!="rating"}:
                    raise ValueError("请保留原始盲读记录，核对重复编号")
                labels[row["id"]]=row["rating"]
            print(json.dumps(summary(ledger(raw,batch,labels)),ensure_ascii=False,indent=2))
