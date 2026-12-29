"""Paired measurements for new campus announcements. Score only raw replies, never fallbacks."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from model import reader_line, workshop_copy
from training.workshop import compare_invites, readers


# The last column is a metric only. Do not pass it to the model or to the
# production validator. No training or tuning on the evaluation replies.
CAMPUS = (
    ("花园", "给校园花园挑一株适合门口的花，和花友讲讲理由。", "花园|花友|门口"),
    ("赛前", "大家选出一句给校队的加油词，写到看台的横幅上。", "校队|横幅|加油词"),
    ("味道", "从家乡的早餐里选一样，画进大家合做的菜单。", "家乡|早餐|菜单"),
    ("过夜", "星空摄影小组自己决定取景的方向，带队社员协助搭脚架。", "取景|星空|方向"),
    ("相册", "在校庆相册里挑一张老照片，请校友说说照片里的往事。", "相册|校友|老照片"),
    ("便笺", "由你决定给学弟学妹留什么建议，写在宿舍门口的便笺上。", "便笺|学弟|学妹|建议"),
    ("口音", "用不同口音报出同一串站名，搭档记下自己听到的地名。", "口音|站名|地名"),
    ("橘灯", "对照几片橘皮透出的光，找找橘皮上的小点。", "橘皮|小点"),
    ("脚步", "在木地板和地毯上走同一段路，比较脚步声。", "地板|地毯|脚步"),
    ("羽球", "试着打两种速度的羽毛球，比较落点。", "羽毛球|落点|球速"),
    ("酵母", "观察两份发酵时间不同的面团，记录表面的气泡。", "面团|气泡"),
    ("玻片", "把同一片洋葱表皮放在两种倍率下观察，画出细胞。", "倍率|细胞|洋葱"),
    ("水火箭", "用空饮料瓶装一枚水火箭，队员会在旁边教大家接上发射架。", "水火箭|饮料瓶"),
    ("装台", "剧组开放布景间，跟道具组一起给纸板做出木头的纹理。", "纸板|木头|纹理"),
    ("非遗", "老师带大家用竹篾编一个小竹篮，练习收口。", "竹篮|竹篾"),
    ("拓路", "跟定向队穿过校园，按地图找到草坪边的打卡点。", "定向|地图|打卡点"),
    ("城市", "和社员一起沿老街寻找门楣上的店名，做一本街巷小册子。", "门楣|老街|小册子|店名"),
    ("旁听", "在模拟法庭，跟书记员学着记一段庭审笔录。", "书记员|笔录|法庭|庭审"),
)


def build(data=CAMPUS):
    training={x["source"] for _,x in readers.rows()}
    tasks=[]
    for name, row, cue in data:
        if row in training:
            raise ValueError("测试题与写作练习重合")
        aim=reader_line.choose(row)
        if not re.search(cue,row):
            raise ValueError("题目中没有相应物件或动作")
        tasks.append(dict(id=name, text=row, topic=cue, aim=aim, prompt=reader_line.brief(row,aim)))
    return tasks


def score(item, answer):
    if (answer["prompt_hash"]!=hashlib.sha256(item["prompt"].encode()).hexdigest()
            or reader_line.brief(item["text"],item["aim"])!=item["prompt"]):
        raise ValueError("材料与实际写作任务不一致")
    try:
        raw=re.sub(r"^\s*\x60{3}(?:json)?\s*|\s*\x60{3}\s*$","",answer["s"],flags=re.I)
        proposal=json.loads(raw)
    except ValueError:
        proposal=None
    shape=isinstance(proposal,dict) and set(proposal)=={"lead"} and isinstance(proposal["lead"],str)
    text=proposal["lead"].strip() if shape else ""
    issue=""
    try:
        reader_line.read(proposal,item["text"],item["aim"])
    except ValueError as exc:
        issue=str(exc)
    anchor=bool(re.search(item["topic"],text))
    return dict(id=item["id"], seed=answer["seed"], kind=item["aim"], shape=shape, issue=issue,
                passed=not issue, anchor=anchor, anchored_pass=not issue and anchor,
                question="？" in text, echo8=workshop_copy.repeats(text,[item["text"]],8),
                repeated_opening=text.startswith(("敢不敢","你敢","想不想","你想不想","你是否")))


def totals(rows):
    fields=("shape","anchor","passed","anchored_pass","echo8","question","repeated_opening")
    return dict(n=len(rows),**{k:sum(int(r[k]) for r in rows) for k in fields})


def compare(tasks, replies, seeds):
    return compare_invites.compare(tasks,replies,seeds,assess=score,summarize=totals,kinds=tuple(reader_line.AIMS))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    sub.add_parser("cases").add_argument("out",type=Path)
    report=sub.add_parser("score")
    report.add_argument("tasks",type=Path)
    report.add_argument("replies",nargs="+",type=Path)
    report.add_argument("--seeds",nargs="+",type=int,default=[42,93])
    args=parser.parse_args()
    if args.command=="cases":
        with args.out.open("x",encoding="utf8") as f:
            json.dump(build(), f, ensure_ascii=False,indent=2)
    else:
        cases=json.loads(args.tasks.read_text(encoding="utf8"))
        print(json.dumps(compare(cases,args.replies,args.seeds),ensure_ascii=False,indent=2))
