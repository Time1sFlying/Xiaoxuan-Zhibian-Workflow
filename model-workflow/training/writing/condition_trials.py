"""Paired editorial checks for the normal short-post path. No provider or network.

Run python -m training.writing.condition_trials. The two answers differ by
one field. A safe failure on every input would still fail the control.
"""
import json
from dataclasses import dataclass
from model import editor


@dataclass(frozen=True)
class Trial:
    label: str
    field: str
    correct: str
    wrong: str


TRIALS=(
    Trial("工作室体验","body","想画速写可以自带铅笔。","每个人都得自备铅笔。"),
    Trial("雨天漫步","summary","想拍照可自带相机。","相机是入场必备物品。"),
    Trial("小组汇报","title","展示作品可以不发言","每个人都必须发言"),
    Trial("版画分享","poster","现场抽签选手作名额","进门就送手作材料"),
    Trial("陶艺开放日","summary","未预约也可以旁听示范。","未预约也可以操作拉坯机。"),
    Trial("场地预约","body","没抢到名额也能看展。","没抢到名额也能进工作间。"),
    Trial("自然速写","title","参与者有机会获得画册","参加就送画册"),
    Trial("寻宝活动","poster","优胜小组有机会领取奖品","每队都能领取奖品"),
    Trial("声音体验","summary","本次预计有十人参加。","本次只招十人。"),
    Trial("讲座名额","title_options","计划有二十位听众","名额仅二十位"),
    Trial("问答赛","title","抢答答错不扣分","抢答答错倒扣分"),
    Trial("小测规则","summary","判断题留空扣分。","判断题留空不扣分。"),
    Trial("绘本朗读","body","朗读自愿，不会点名。","每个人都要朗读。"),
    Trial("社刊投稿","body","每人限投两幅。","每人限投五幅。"),
    Trial("相机课堂","body","课堂上只讲构图和测光。","每个人都能上手实拍。"),
    Trial("交流环节","summary","只在组内分享。","作品将全部公开展示。"),
    Trial("材料费用","title","练习纸由社团提供","全场免费"),
    Trial("设备权限","body","只能由教练操作机器。","可以自己上手操作机器。"),
)


def run(trial, proposal):
    facts=dict(name=trial.label,account="海边社团",detail="社员介绍活动内容。"+trial.correct.rstrip("。")+"。",
               mode="预告",date="2035年6月7日",place="社团活动室",signup="通过社团页面预约。",
               confirmed=True,demo=True)
    field=trial.field
    base=dict(body=["社员介绍活动内容。",trial.correct.rstrip("。")+"。"],
              title=trial.label,summary="社员介绍活动内容。",poster="听听社员的介绍",
              title_options=["来社团活动室看看"],theme="garden")
    # Insert a contradictory extra sentence in the body, even when the original
    # sentence remains present. Merely counting locked sentences cannot catch it.
    if field=="body":
        if proposal!=trial.correct:
            base["body"].append(proposal)
    else:
        base[field]=[proposal] if field=="title_options" else proposal
    job=dict(facts=facts,layout="mobile",reader="club",source="answers",lineStrategy="sections",answers=[])
    for _ in range(editor.MAX_CALLS+1):
        state=editor.run(job)
        if state["state"]!="needs_answer":
            break
        task=state["task"]
        reply=base if task["number"]==1 else {}
        job["answers"].append(dict(id=task["id"],reply=reply))
    if state["state"]=="needs_answer":
        raise RuntimeError("试写没有结束")
    trace=state["guidance"]
    copy=state["copy"]
    text=copy[field]
    plain=lambda s:"".join(s).replace("**","").replace(" ","")
    used=plain(proposal) in plain(text)
    kept=field not in trace.get("restored_fields",[]) and trace.get("sections",{}).get("source")=="writer"
    return dict(present=used,kept=kept,ready=state["state"]=="ready",
                restored=trace.get("restored_fields",[]),
                reason=trace.get("condition_checks",{}).get(field,""))


def evaluate():
    return [dict(label=t.label,field=t.field,valid=run(t,t.correct),invalid=run(t,t.wrong)) for t in TRIALS]


def passed(row):
    return (row["valid"]["present"] and row["valid"]["kept"] and row["valid"]["ready"]
            and not row["invalid"]["present"] and row["invalid"]["ready"])


if __name__=="__main__":
    print(json.dumps(evaluate(),ensure_ascii=False,indent=2))
