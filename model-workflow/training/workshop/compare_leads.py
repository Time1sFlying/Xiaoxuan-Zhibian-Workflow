"""Build pairs and check both opening lines together. No local inference needed for scoring."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from training.workshop import compare_invites as bench
from model import invitation, lead, story, workshop_copy


def fresh():
    # These topics and counts are held out of all writing exercises.
    for name, n, front, back in [
        ("谢幕", 7, "在 A4 纸上写下或画出一次谢幕时记住的动作。", "在纸背面写下如果自己是观众或是场务会怎样记录。"),
        ("家乡的味道", 3, "把小时候闻过的一种味道写或画在纸上。", "在纸背面写下想象自己长大后或家人会如何描述这种味道。"),
        ("雨停之后", 5, "在纸上写或画一件最近被天气打乱的小事。", "在纸背面想象是朋友经历过或等一个月再看，写下想法。")
    ]:
        detail = (f"1. 入座：{n + 1} 人一桌。\n2. 创作：{front}\n"
                  f"3. 传阅：作品逆时针传递 {n} 轮，每人贴一张贴纸并写一句匿名留言。\n4. 重写：{back}")
        yield name, story.spine(dict(name=name+"工作坊", detail=detail, mode="预告"))
    for name, intro, start, end in [
        ("盲摸石头", "同一块石头的两面摸上去不同。", "闭眼摸石头的两面。", "睁眼看看哪一面粗糙。"),
        ("旧墙测色", "墙上的颜色有新有旧。", "在墙边摊开色卡。", "分别给两块墙面找最接近的色卡。"),
        ("拟音", "捏纸团时能听到细碎的声音。", "在话筒前慢慢把纸捏成团。", "给一段踩雪的画面配上这段声音。")
    ]:
        yield name, story.workshop_scene(dict(name=name+"工作坊", mode="预告",
                                             detail=f"{intro}\n1. {start}\n2. {end}"))


def held_out():
    """Independent fictional workshop prompts. Never use these to update the weights."""
    for name, n, topic, viewpoints in [
        ("换一条赛道", 4, "比赛时临时替补的一刻", "旁边的队友或场上的对手"),
        ("早餐", 5, "小时候最盼着的一顿早饭", "掌勺的人或同桌吃饭的人"),
        ("辩论", 3, "参加一场自由辩论的情景", "主持人或计时员"),
        ("看台", 7, "舞台上接过话筒的一刻", "递话筒的人或台下的朋友"),
        ("缺席的合照", 4, "一次错过集体合照的经历", "摄影师或举着横幅的人"),
        ("午后", 6, "家乡午后的一种声音", "初次到访的客人或隔壁的邻居"),
        ("窗台薄荷", 8, "一次照料薄荷的经历", "园丁或同寝的室友"),
        ("小组作业", 5, "一次意见没被采纳的经历", "同组同学或指导老师"),
    ]:
        detail = (f"1. 入座：{n} 人一桌。\n2. 创作：在纸上写下或画出{topic}。\n"
                  f"3. 传阅：作品顺时针传递 {n-1} 轮，每人贴一张贴纸并写一句匿名留言。\n"
                  f"4. 换位重写：在纸背面写下如果是{viewpoints}，会怎样讲述。")
        yield name, story.spine(dict(name=name+"工作坊", detail=detail, mode="预告"))
    for name, intro, first, last in [
        ("配字幕", "一段采访有两种字幕断句。", "播放两版带字幕的采访。", "标出自己需要暂停才能读完的地方。"),
        ("合奏", "同一段旋律有两个声部。", "分开听两个声部。", "一起播放，标出第二个声部加入的地方。"),
        ("织带", "黑白两色的线可以交错排列。", "把线一上一下穿过织板。", "把织好的小段取下来当手环。"),
        ("同一盏灯", "台灯照着一个纸杯。", "让纸杯靠近台灯。", "把纸杯移远，对照墙上的两道影子。"),
        ("路边的字", "同一个字在两块店招上写得不同。", "用透明纸描下两种写法。", "叠起两张纸，找出不同的笔画。"),
        ("藏书票", "书页里可以贴一张藏书票。", "在橡皮上刻出自己的名字。", "蘸上印泥，把名字印在藏书票上。"),
        ("停格", "一只木偶抬起手臂。", "每移动一点木偶的手臂就拍一张照片。", "把照片连起来播放，观察抬手的动作。"),
        ("敲杯", "两只杯子的水位不同。", "用筷子分别轻敲杯沿。", "对比两只杯子发出的音高。"),
    ]:
        yield name, story.workshop_scene(dict(name=name+"工作坊", mode="预告",
                                              detail=f"{intro}\n1. {first}\n2. {last}"))


def build(plan=None, *, extra=False, new=False, one=False, focus=False, held=False):
    if held:
        items = held_out()
    elif new:
        items = fresh()
    else:
        items = ((row["id"], row["scene"]) for row in bench.build(plan, extra))
    output = []
    for name, scene in items:
        if focus and not lead.supports_one(scene):
            raise ValueError("该题不适用单句试写 " + name)
        if focus:
            assignment = lead.scoped_brief
        else:
            assignment = lead.one_brief if one else lead.brief
        output.append(dict(id=name, prompt=assignment(scene), scene=scene))
    return output


def score(item, row):
    if row["prompt_hash"] != hashlib.sha256(item["prompt"].encode()).hexdigest():
        raise ValueError("写作材料或任务有变，拒绝配对")
    scene = item["scene"]
    text = re.sub(r"^\s*\x60{3}(?:json)?\s*|\s*\x60{3}\s*$", "", row["s"], flags=re.I)
    try:
        proposed = json.loads(text)
    except ValueError:
        proposed = None
    focus = item["prompt"].startswith(lead.FOCUS)
    one = focus or item["prompt"].startswith((lead.ONE_INSTRUCTION, lead.LOOK))
    keys = ("opening",) if one else lead.KEYS
    shape = isinstance(proposed, dict) and set(proposed) == set(keys)
    pair = "".join(proposed[k] for k in keys if shape and isinstance(proposed[k], str))
    reason = ""
    try:
        check = lead.check_focus if focus else lead.check_one if one else lead.check
        check(scene, proposed)
    except ValueError as e:
        reason = str(e)
    data = invitation.brief(scene)
    material = json.loads(item["prompt"].splitlines()[-1])
    echo = workshop_copy.repeats(pair, material.values())
    return dict(id=item["id"], seed=row["seed"], kind=data["kind"], shape=shape, passed=not reason,
                echo10=echo, question="？" in pair, issue=reason)


def summarize(rows):
    return dict(n=len(rows), **{key: sum(r[key] for r in rows) for key in ("shape", "passed", "echo10", "question")})


def compare(cases, answers, seeds):
    return bench.compare(cases, answers, seeds, assess=score, summarize=summarize)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prepare = sub.add_parser("cases")
    prepare.add_argument("out", type=Path)
    method = prepare.add_mutually_exclusive_group()
    method.add_argument("--one", action="store_true", help="保留下句，只写首句")
    method.add_argument("--focus", action="store_true", help="按创作中心的当前任务写首句")
    kind = prepare.add_mutually_exclusive_group()
    kind.add_argument("--plan", type=Path)
    kind.add_argument("--transfer", action="store_true")
    kind.add_argument("--fresh", action="store_true")
    kind.add_argument("--held", action="store_true", help="另外 16 道留出素材")
    metrics = sub.add_parser("score")
    metrics.add_argument("tasks", type=Path)
    metrics.add_argument("replies", type=Path, nargs="+")
    metrics.add_argument("--seeds", type=int, nargs="+", default=[42, 93])
    args = parser.parse_args()
    if args.command == "cases":
        data = build(args.plan, extra=args.transfer, new=args.fresh, one=args.one, focus=args.focus, held=args.held)
        with args.out.open("x", encoding="utf8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
    else:
        data = json.loads(args.tasks.read_text(encoding="utf8"))
        print(json.dumps(compare(data, args.replies, args.seeds), ensure_ascii=False, indent=2))
