"""Turn numeric profiles into instructions without reusing another club's facts."""
from functools import lru_cache
import json
from pathlib import Path
import re

from . import voice


# The library contains only public, non-identifying aggregate counts. No
# article, title, site, account, author name, venue or prompt is read here.
_RULES={
    "预告":(
        ("collect",r"征稿|征文|投稿|作品征集|征集作品|笔记征集|院刊|校刊"),
        ("notice",r"见面会|导师双选|导学|新生说明会|新生交流"),
        ("tech",r"开源|编程|算法|代码|[Ll]inux|网络技术|技术分享|软件自由日"),
        ("stage",r"演出|音乐会|民谣弹唱|舞剧|话剧|剧场|晚会|歌手赛|合唱|抢票|观演"),
        ("culture",r"游园会|嘉年华|工作坊|体验营|手作|旧物|创意集市|旧书|好书推荐|市集|跳蚤市场|文化节"),
    ),
    "回顾":(
        ("people",r"人物专访|对谈|人物访谈|榜样访谈|新生之友"),
        ("meet",r"导学|导师双选|师生见面|新生见面"),
        ("well",r"心理|心协|团体辅导|沙盘|减压|正念"),
        ("star",r"观星|天文|望远镜|天体观测"),
        ("science",r"开源|[Ll]inux|软件自由日|技术交流|编程"),
        ("trip",r"研学|社会实践|暑期调研|支教|参访|走访|乡村实践"),
        ("show",r"演出|音乐会|合唱|音乐社|歌会|剧场|晚会|[篮足排网]球|羽毛球|飞盘|运动会"),
        ("festival",r"艺术节|游园会|社团节|嘉年华|文化节|校园节"),
    ),
}
_STOP=re.compile(r"(?:不参考|忽略|不要沿用|不沿用|不使用|不用).{0,8}(?:模板|旧稿|范文|往期|其他社团|写法库)")
_PROSE=re.compile(r"口吻|人称|公文|正式|你[们好]|第二人称|第三人称|问号|问句|提问|疑问|全篇陈述")
_TITLE=re.compile(r"标题|题目|栏目|主标|副标|不要分栏")
_SECTIONS=re.compile(r"分节|序号|编号|小标题|节题|分段|不分|小节|连续叙述")


@lru_cache(maxsize=1)
def _catalog():
    items=json.loads(Path(__file__).with_name("club_profiles.json").read_text(encoding="utf-8"))
    required={name for rules in _RULES.values() for name,_ in rules}
    mapping={i["id"]:i for i in items}
    if set(mapping)!=required or len(items)!=len(mapping):
        raise ValueError("写法库的类型与成套统计不一致")
    for mode,rules in _RULES.items():
        for key,_ in rules:
            item=mapping[key]
            if not re.fullmatch(r"[\u4e00-\u9fff]{2,14}",item["label"]):
                raise ValueError("写法标签异常")
            voice.validate(item["card"],mode)
    return mapping


def _features(card,style):
    """Require agreement, distinguish silence from a positive style preference."""
    hits=card["hits"]
    n=card["count"]
    def common(tag):
        return hits[tag]>=3 and hits[tag]*3>=2*n
    tips=[]
    if not voice._LENGTH_PREF.search(style):
        # Short source blocks can also be image captions or hard line breaks.
        # A long web paragraph is not a goal for phone reading.
        if card["typical"]<=22 and common("以短段为主"):
            tips.append(("短段","把一个完整意思放在同一段。动作有变化再停顿，避免按屏幕字数硬断句。"))
            if card["mode"]=="回顾":
                tips.append(("现场片段","用记录里先后发生的动作转场。单独一行点出最后留下的物件、声音或场景，避免概括意义。"))
            elif card["mode"]=="预告":
                tips.append(("轻开场","用一个短句入题。材料中能选的内容分开写，每一小段都能帮读者作决定。"))
        elif card["typical"]>=55 and not common("以短段为主"):
            tips.append(("连贯叙述","同一环节可用相邻两句写清动作和变化。一段约四五十字，换人、换场才分开。"))
            if card["mode"]=="回顾":
                tips.append(("过程叙述","让主要参与者贯穿首段和结尾。动作和实际结果放在同一段，用时间或环节衔接，不切成图注。"))
    if not _PROSE.search(style) and card["mode"]!="通知":
        if n>=5 and hits["含问句"]==0:
            tips.append(("陈述语气","从真实动作或事物开头，用陈述句推进。"))
        elif card["mode"]=="预告" and common("含问句") and common("使用第二人称"):
            tips.append(("读者视角","可以说“你”，挑一个本稿能回答的疑问。正文直接给出答案，别连问。"))
        if n>=5 and hits["使用第二人称"]==0:
            tips.append(("第三人称","用人物的真实身份或动作串起段落，少用对读者的喊话。"))
    if not _SECTIONS.search(style) and common("数字分节"):
        tips.append(("分节","写到不同现场时再换节，用 ## 标记。小节编号由程序添加。"))
    if not _TITLE.search(style) and card["titles"]>=4 and card["column"]*3>=2*card["titles"]:
        tips.append(("栏目标题","给一条有栏目名的题目，另一条可直接说活动。栏目名取自本次稿型或已知社团。"))
    return tips


def select(f,style,existing=None,card=None):
    """Personal instructions > selected card > same account > topical analogues."""
    if _STOP.search(style):
        return {}
    if not card and existing:
        return existing
    topic=None
    if card is None:
        clean=f.get("name","")
        key=next((key for key,rx in _RULES.get(f["mode"],()) if re.search(rx,clean)),None)
        if not key:
            return {}
        try:
            topic=_catalog()[key]
        except (OSError,ValueError,KeyError,TypeError):
            return {"warning":"写法统计暂时不可用，按本场材料写作。"}
        card=topic["card"]
    ref=voice.reference(card,f["mode"],style,past=f.get("past_event",False))
    if topic:
        ref.update(source="library",family=topic["label"])
    tips=ref["tips"]
    # Remove template suggestions that would override an explicit choice.
    if _TITLE.search(style):
        tips=[s for s in tips if not re.search("标题|栏目",s)]
    if _SECTIONS.search(style):
        tips=[s for s in tips if "分节" not in s]
    if _PROSE.search(style):
        tips=[s for s in tips if not re.search("提问|先问|直接对读者",s)]
    hints=_features(card,style)
    if hints:
        tags=[tag for tag,_ in hints]
        ref["features"]=tags
        if "栏目标题" in tags:
            tips=[s for s in tips if "栏目" not in s]
        if "分节" in tags:
            tips=[s for s in tips if "分节" not in s]
        if "短段" in tags:
            tips=[s for s in tips if "简短独立" not in s]
        if "读者视角" in tags:
            tips=[s for s in tips if "直接对读者" not in s]
        tips += [s for _,s in hints]
    ref.update(tips=tips)
    return ref
