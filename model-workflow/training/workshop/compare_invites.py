"""Build paired v3 tasks and rescore local replies without running or loading an LLM."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from training.workshop.cases import inputs, pre
from model import editorial, invitation, story, workshop_copy


def transfer():
    """Invented material, independent of the exercises. Two exchanges and four other workshops."""
    for name,quote,front,back,n,direction in [
        ("一封没投的稿","我又搞砸了吧","在 A5 纸上写或画一次投稿没选上的经历。",
         "在纸背面写下如果是朋友投稿，或想象开学后再看，会怎样谈这一次经历。",5,"顺时针"),
        ("留在操场的一幕","","在白纸上写下或画出一场比赛里难忘的一刻。",
         "在白纸背面写下如果是队长或观众，会如何描述这一刻。",7,"逆时针")]:
        example = f"2. 情景引导：主持人以自身经历示范，如何把“{quote}”具体成一件小事。\n" if quote else ""
        detail=(f"1. 入座：{n} 人一桌。\n"+example+f"3. 创作：{front}\n"
                f"4. 传阅：作品{direction}传递 {n-1} 轮，每人贴一张贴纸并写一句匿名留言。\n"
                f"5. 换位重写：{back}\n6. 讨论：自愿发言，不打分、不外传、可以不分享、不点名、不轮流。")
        yield name,dict(name=name+"——换位成长工作坊",mode="预告",detail=detail,signup="线上登记")
    for name,intro,one,two in [
        ("窗花","一张纸可以剪出对称的窗花。","把红纸对折，沿折边剪出半个花瓣。","打开红纸，对照左右两边的花瓣。"),
        ("毛笔","一支毛笔可以写出粗细不同的横画。","蘸墨，在宣纸上轻轻写一道横画。","手上多用一点力，再写一道横画，对照粗细。"),
        ("胶片配色","黄、蓝两张透明胶片可以叠放。","把黄色胶片盖在蓝色胶片的一半上。","举到白墙前，比较重叠处和两侧的颜色。"),
        ("走廊回声","走廊两端都能听到拍手声。","在走廊入口拍一下手，听回声。","走到尽头再拍一下手，比较两次回声。")]:
        yield name,dict(name=name+"工作坊",mode="预告",signup="线上登记",detail=f"{intro}\n1. {one}\n2. {two}")


def build(plan=None,extra=False,*,compact=False):
    if extra:
        items={name:(f,story.spine(f) if editorial.paper_exchange(f) else story.workshop_scene(f))
               for name,f in transfer()}
    else:
        items=inputs(plan)
    result=[]
    for name,(f,scene) in items.items():
        if not invitation.eligible(scene):
            raise ValueError(f"{name} 未匹配本次的工作坊写作任务")
        message=(invitation.desk_prompt(invitation.brief(scene)) if compact else pre(f)+"\n"+invitation.prompt(invitation.brief(scene)))
        result.append(dict(id=name,prompt=message,scene=scene))
    return result


def score(item,row):
    if row["prompt_hash"]!=hashlib.sha256(item["prompt"].encode()).hexdigest():
        raise ValueError("素材和提示不匹配，拒绝评分")
    text=re.sub(r"^\s*\x60{3}(?:json)?\s*|\s*\x60{3}\s*$","",row["s"],flags=re.I)
    try:
        answer=json.loads(text)
    except ValueError:
        answer=None
    scene=item["scene"]
    audit={"writing":{}}
    original=workshop_copy.guided_outline(scene,story.outline(scene))
    base=invitation.material_copy(scene,original)
    kept=invitation.edit(scene,answer,base,audit)
    labels=invitation.labels(scene)
    log=audit["writing"]
    lead="".join(answer[k] for k in ("opening","turn") if isinstance(answer,dict) and isinstance(answer.get(k),str))
    activity=invitation.brief(scene)
    echo=workshop_copy.repeats(lead,[activity["first"],activity["last"],activity["hook"]])
    return dict(id=item["id"],seed=row["seed"],kind=activity["kind"],shape=log["shape"],
                intact=len(kept)==len(invitation.KEYS),intro="opening" in kept and "turn" in kept,
                body="front" in kept and "back" in kept,echo10=echo,
                accepted=len(kept),adopted=len(log["adopted"]),adoptedKeys=[k for k in kept if labels[k] in log["adopted"]],
                rejected=log["rejected"])


def stats(rows):
    summary={k:sum(r[k] for r in rows) for k in ("intact","shape","intro","body","echo10","accepted","adopted")}
    return dict(n=len(rows),paragraphs=len(rows)*len(invitation.KEYS),**summary)


def compare(cases, paths, seeds, *, assess=score, summarize=stats, kinds=('paper','craft')):
    if len(cases) != len({item['id'] for item in cases}):
        raise ValueError('重复题号')
    cases = {item['id']: item for item in cases}
    if not cases or not seeds or len(set(seeds))!=len(seeds):
        raise ValueError("请核对题号和种子")
    expected={(k,seed) for k in cases for seed in seeds}
    results={}
    for path in paths:
        answers=[json.loads(line) for line in path.read_text(encoding="utf8").splitlines() if line.strip()]
        counts=Counter((r["id"],r["seed"]) for r in answers)
        if set(counts)!=expected or set(counts.values())!={1}:
            raise ValueError("题目或种子缺失、重复或不匹配")
        rows = [assess(cases[r['id']], r) for r in answers]
        groups = {kind:summarize([r for r in rows if r["kind"] == kind]) for kind in kinds}
        results[path.name] = dict(all=summarize(rows), **groups, rows=rows)
    if not results or len(results)!=len(paths):
        raise ValueError("回答文件为空或重名")
    return results


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    task=parser.add_subparsers(dest="task",required=True)
    create=task.add_parser("cases")
    create.add_argument("out",type=Path)
    create.add_argument("--compact",action="store_true")
    src=create.add_mutually_exclusive_group()
    src.add_argument("--plan",type=Path)
    src.add_argument("--transfer",action="store_true")
    report=task.add_parser("score")
    report.add_argument("cases",type=Path)
    report.add_argument("answers",nargs="+",type=Path)
    report.add_argument("--seeds",type=int,nargs="+",default=[42,93])
    a=parser.parse_args()
    if a.task=="cases":
        rows=build(a.plan,a.transfer,compact=a.compact)
        with a.out.open("x",encoding="utf8") as f:
            json.dump(rows,f,ensure_ascii=False,indent=2)
    else:
        rows=json.loads(a.cases.read_text(encoding="utf8"))
        if len(rows)!=len({r["id"] for r in rows}):
            raise ValueError("重复题号")
        print(json.dumps(compare(rows,a.answers,a.seeds),ensure_ascii=False,indent=2))
