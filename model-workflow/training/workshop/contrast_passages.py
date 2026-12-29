"""Compare two writing briefs on new cases without changing weights or looking at the labels."""
import argparse
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from model import reader_pair
from training.workshop import assess_passages as paired


TRIAL = (
    ("封套","选","自己选一首喜欢的歌，给这首歌设计一张唱片封套。","歌/唱片/封套"),
    ("墙报","选","每人挑一张社刊里的照片，写一句新图注贴到墙报上。","社刊/照片/图注/墙报"),
    ("路线","选","从三条校园小路里挑一条，领队陪大家画出这条路的地图。","三条/小路/领队/地图"),
    ("印章","选","你来选印章的形状，篆刻社的同学现场示范怎么刻出这个轮廓。","印章/形状/篆刻社/示范/轮廓"),
    ("豆花","选","给自己的豆花挑一种浇头，豆花由食堂师傅提前做好。","豆花/浇头/食堂/师傅/提前|做好|备好"),
    ("点播","选","每组从戏单里选一折，昆曲社的同学现场演唱。","组/戏单/一折/昆曲社/唱"),
    ("倒影","察","在池塘边同一处拍两次树的倒影，第二次拍之前轻轻拨一下水。","池塘/倒影/拨/水/两次|再拍|第二"),
    ("灯影","察","保持台灯的位置不动，把剪纸移近和移远，对照墙上的影子。","台灯/剪纸/近/远/影"),
    ("纸杯","察","把同一段录音用两只大小不同的纸杯扩音，比较人声。","录音/纸杯/大小|大杯/人声"),
    ("线迹","察","拿两块相同的布，分别用粗线和细线缝一排，看看针脚。","布/粗线/细线/针脚"),
    ("轨迹","察","同一只球分别滚过地毯和木地板，用卷尺量它滚了多远。","球/地毯/木地板/卷尺"),
    ("光斑","察","把同一束光先后照在磨砂板和白纸上，看看光斑边缘。","光/磨砂板/白纸/边缘"),
    ("押花","邀","植物社的学姐用镊子示范如何把一朵干花夹进书签。","植物社/学姐/镊子/示范/干花/书签"),
    ("照片","邀","跟修图组的同学用扫描仪把老照片扫进电脑，再把划痕修掉。","修图组/扫描仪/老照片/电脑/划痕"),
    ("赶集","邀","社员教大家用布条给旧菜篮编一个新提手。","社员/布条/菜篮/提手"),
    ("走位","邀","舞台监督现场示范演员怎样顺着地上的标记走到追光灯下。","舞台监督/示范/演员/标记/追光"),
    ("木架","邀","大家用竹片搭一座桥，再把硬币一枚枚放在桥面上。","竹片/桥/硬币/一枚枚|一枚一枚|逐枚"),
    ("绿植","邀","和园艺社的同学一起给薄荷换盆，先松土，再把整株薄荷移到新盆里。","园艺社/薄荷/松土/整株/新盆"),
)
PROMPTS = {"first": reader_pair.brief, "grounded": reader_pair.grounded}


def build():
    existing = [row["source"] for row in paired.build()]
    existing.extend(item["source"] for _,item in (*paired.connected.rows(), *paired.readers.rows()))
    existing.extend(r[1] for r in (*paired.field.FRESH,*paired.compare_readers.CAMPUS))
    seen, data = set(existing), []
    for name, aim, source, cues in TRIAL:
        if source in seen or not all(re.search(x, source) for x in cues.split("/")):
            raise ValueError("重复题目或核对项与材料不符 "+name)
        seen.add(source)
        for version, brief in PROMPTS.items():
            data.append(dict(id=f"{name}/{version}", aim=aim, source=source, prompt=brief(source,aim)))
    if len({x["id"] for x in data})!=len(data):
        raise ValueError("题目编号重复")
    return data


def answers(cases, folder, seeds=(42,93)):
    items=paired.answers(cases,folder,seeds,expected=build)
    for row in items:
        row["name"],row["version"]=row["name"].split("/")
    return items


def score(items, review):
    return paired.score(items,review,trial=TRIAL)


def report(rows):
    return {k:paired.summary([row for row in rows if row["version"]==k]) for k in PROMPTS}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="task",required=True)
    sub.add_parser("cases").add_argument("cases",type=Path)
    for task in ("blind","score"):
        cmd=sub.add_parser(task)
        cmd.add_argument("cases",type=Path)
        cmd.add_argument("folder",type=Path)
        cmd.add_argument("--seeds",type=int,nargs="+",default=[42,93])
        if task=="score":
            cmd.add_argument("ratings",type=Path)
            cmd.add_argument("--ledger",type=Path)
    args=parser.parse_args()
    if args.task=="cases":
        with args.cases.open("x",encoding="utf8") as file:
            json.dump(build(),file,ensure_ascii=False,indent=2)
        return
    items=answers(json.loads(args.cases.read_text(encoding="utf8")),args.folder,args.seeds)
    if args.task=="blind":
        for row in paired.blind(items):
            print(json.dumps(row,ensure_ascii=False))
        return
    ratings=[json.loads(s) for s in args.ratings.read_text(encoding="utf8").splitlines()]
    ledger=score(items,ratings)
    if args.ledger:
        with args.ledger.open("x",encoding="utf8") as file:
            json.dump(ledger,file,ensure_ascii=False,indent=1)
    print(json.dumps(report(ledger),ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
