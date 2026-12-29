"""Compare connected openings on unrelated campus briefs. No weights or user drafts needed to score."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from model import reader_pair
from training.workshop import connected, field, readers, compare_readers

# The last field is used only for an independent check. It is never shown to the writer.
TRIAL=(
    ("杯套","选","自己挑一幅社团画展的作品，印在纸杯套上，印刷由社员协助。","作品|画展/杯套/社员"),
    ("电影场","选","从本月放映的纪录片里选一部，映后由导演在线回答同学的问题。","纪录片/导演/在线|线上"),
    ("书灯","选","大家自己选定书灯的亮度，电子社的同学负责调试电路。","书灯/亮度/电子社/电路"),
    ("科幻","选","每组从星图里挑一颗星星，给它写一段虚构的天气预报。","组/星/天气预报/虚构|编"),
    ("年册","选","挑一件你舍不得扔的旧物，摄影师帮你拍进毕业年册。","旧物/摄影师/年册"),
    ("点心","选","每人选一种馅料，用面点老师准备好的面团包一只包子。","馅/老师/面团/包子"),
    ("光圈","察","固定相机和花盆，两次拍摄只改光圈，对照照片里花盆后面的字。","光圈/花盆/字/固定|不动|不变"),
    ("呼吸","察","把短笛和长笛演奏的同一小节放给大家听，对比两种乐器的音色。","短笛/长笛/小节/音色"),
    ("胶带","察","拿同一卷胶带，分别贴在玻璃和木板上，再撕下来比较声音。","胶带/玻璃/木板/声音"),
    ("窗花","察","将同一张窗花分别贴在白墙和玻璃窗上，观察花纹的细节。","窗花/白墙/玻璃窗/花纹|纹路"),
    ("铅笔","察","把同一幅铅笔画复印两次，用两种明暗设置，看看画面里的小字。","铅笔画/复印/明暗/小字"),
    ("气象","察","沿湖走到两个测量点，分别读出风向标的方向，跟同伴对比记录。","湖/风向/同伴/记录"),
    ("陶笛","邀","陶笛社学姐示范怎么按住气孔，再带同学们吹出一段长音。","学姐/气孔/长音"),
    ("自行车","邀","修车队的同学带大家给车轮补胎，练习用水寻找漏气的地方。","修车/补胎/水/漏气"),
    ("裁缝","邀","跟服装社学长用旧衬衫裁出两块方布，缝成一只笔袋。","学长/旧衬衫/两块/笔袋"),
    ("布景","邀","社员带大家用旧报纸做一座山，放进舞台模型里。","社员/旧报纸/山/模型"),
    ("博物馆","邀","讲解员现场示范怎样用放大镜找出铜币上的年号。","讲解员/放大镜/铜币/年号"),
    ("游园","邀","和花艺社的同学沿园子找落花，用捡来的花瓣拼一只小鸟。","花艺社/落花/花瓣/小鸟"),
)


def build():
    used={x["source"] for _,x in [*connected.rows(),*readers.rows()]}
    used.update(x for _,x,_ in (*field.FRESH,*compare_readers.CAMPUS))
    output=[]
    for name,aim,source,hints in TRIAL:
        if source in used or not all(re.search(h,source) for h in hints.split("/")):
            raise ValueError("重复的材料或没有依据的观察项")
        used.add(source)
        output.append(dict(id=name,source=source,aim=aim,prompt=reader_pair.brief(source,aim)))
    return output


def answers(questions,folder,seeds=(42,93),*,expected=build):
    cases=expected()
    if cases!=questions or not seeds or len(set(seeds))!=len(seeds):
        raise ValueError("材料和提示词已改变或种子重复")
    table={row["id"]:row for row in cases}
    items=[]
    for model in ("base","adapted"):
        wanted={(k,i) for k in table for i in seeds}
        for line in (folder/(model+".jsonl")).read_text(encoding="utf8").splitlines():
            result=json.loads(line)
            k=result["id"];key=k,result["seed"]
            if key not in wanted or result["prompt_hash"]!=hashlib.sha256(table[k]["prompt"].encode()).hexdigest():
                raise ValueError("回复与问题或种子不配对")
            wanted.remove(key)
            a,b=reader_pair.decode(result["s"]) or ("","")
            items.append(dict(name=k,source=table[k]["source"],model=model,seed=key[1],
                              aim=table[k]["aim"],opening=a,next=b))
        if wanted:
            raise ValueError("回答缺失，不能只评成功的输出")
    return items


def blind(items,seed=211):
    unique=list(dict.fromkeys((r["name"],r["source"],r["opening"],r["next"]) for r in items))
    random.Random(seed).shuffle(unique)
    return [dict(id=i,name=k,source=s,opening=a,next=b) for i,(k,s,a,b) in enumerate(unique,1)]


def score(items,review,*,trial=TRIAL):
    batch=blind(items)
    lookup={(item['name'],item['opening'],item['next']):item for item in batch}
    results={}
    for row in review:
        code=row.get('rating')
        k=(row['name'],row['opening'],row['next'])
        if (code not in tuple("ABCD") or k in results or lookup.get(k)!=
                {key:v for key,v in row.items() if key!='rating'} or (code=='D')!= (not row["opening"])):
            raise ValueError("盲读记录与原答不符，或存在重复/缺失评价")
        results[k]=code
    if len(batch)!=len(results):
        raise ValueError("需检查每组回答")
    cues={k:h.split("/") for k,_,_,h in trial}
    ledger=[]
    for x in items:
        k=x["name"],x["opening"],x["next"]
        pair=x["opening"]+x["next"]
        kept=all(re.search(h,pair) for h in cues[k[0]])
        ledger.append(dict(x,rating=results[k],cues=kept))
    return ledger


def summary(rows):
    report={}
    for m in ("base","adapted"):
        group=[r for r in rows if r["model"]==m]
        report[m]=dict(total=len(group),cues=sum(x['cues'] for x in group),
                       rating=dict(Counter(x["rating"] for x in group)),
                       byAim={aim:dict(Counter(x['rating'] for x in group if x["aim"]==aim))
                              for aim in reader_pair.MOVES})
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="task",required=True)
    sub.add_parser("cases").add_argument("dest",type=Path)
    for key in ("blind","score"):
        mode=sub.add_parser(key)
        mode.add_argument("cases",type=Path)
        mode.add_argument("folder",type=Path)
        mode.add_argument("--seeds",type=int,nargs="+",default=[42,93])
        if key=="score":
            mode.add_argument("ratings",type=Path)
    args=p.parse_args()
    if args.task=="cases":
        tasks=build()
        with args.dest.open("x",encoding="utf8") as stream:
            json.dump(tasks,stream,ensure_ascii=False,indent=2)
    else:
        data=answers(json.loads(args.cases.read_text(encoding="utf8")),args.folder,args.seeds)
        if args.task=="blind":
            for x in blind(data):
                print(json.dumps(x,ensure_ascii=False))
        else:
            ratings=[json.loads(s) for s in args.ratings.read_text(encoding="utf8").splitlines()]
            print(json.dumps(summary(score(data,ratings)),ensure_ascii=False,indent=2))
