"""Extract a reader's itinerary from labelled campus plans, without a model or network."""

from datetime import date
import re

EXTRA = {"audience": "对象", "deadline": "报名截止"}
ARCHIVE = "往期活动试稿，请勿据此报名。"
DUAL = "材料同时提到问卷星和素拓网。请核对活动报名与学分认定是否要分别登记，勿承诺学分。"
PAST = "预告中的活动日期已过。仅供试排，请勿作为新活动发布。"
STEP = re.compile(r"^\s*(?:[（(]?\d{1,2}(?:[.．、)）](?!\d))|[①-⑳])\s*(.+)")
INTERNAL = re.compile(
    r"撤场|清场|场地复原|布置会场|物料清点|布场|流程彩排|人手安排|预算|经费|报销|"
    r"执行分工|工作人员分工|内部(?:备注|流程|安排)|签[到退]表|学号|身份证|联系方式|负责人|"
    r"联系电话|手机号|(?<!\d)1[3-9]\d{9}(?!\d)|[\w.-]+@[\w.-]+|(?:QQ群?|微信号)[：:]"
)
FACILITATOR = re.compile(r"主持人|组长|负责人|工作人员|老师[做作]总结|中场休息|茶歇|签到|签退|分组|开场|收束|收尾")
PAPER = re.compile(r"纸上|纸张|纸背|纸片|纸卡|卡纸|画纸|便签|明信片|信纸|书签|拼贴|拓印|手[账帐]|A[345]\s*纸", re.I)
MARK = re.compile(r"绘画|画出|画下|画在|拼贴|书写|手写|写下|写给|写出|留言|拓印|压印|速写|贴纸|线描")
LIMIT = re.compile(r"仅限|不得|请勿|务必|(?:请|须|需|应)自备|(?:须|需)携带|自费|费用|收费|免费|"
                   r"遇雨|雨天|如遇|取消|延期|改期|截止|提前报名|名额|满额|未满|年龄限制")


def is_past(facts, today=None):
    """Only classify a single, explicit calendar day. Do not guess a year or range."""
    if facts.get("mode") != "预告":
        return False
    value = re.sub(r"\s+", "", facts.get("date", ""))
    match = re.fullmatch(
        r"(20\d\d)(?:年|[./-])(\d{1,2})(?:月|[./-])(\d{1,2})(?:日|号)?"
        r"(?:[（(]?周[一二三四五六日天][)）]?)?"
        r"(?:[上中下晚]?[午上]?\d{1,2}[:：]\d\d(?:[至到—–~～-]+\d{1,2}[:：]\d\d)?)?", value)
    if not match:
        return False
    try:
        return date(*map(int, match.groups())) < (today or date.today())
    except ValueError:
        return False


def desk_scene(facts):
    """Use only objects in the material to choose the local illustration and its brief."""
    text = facts["name"] + "\n" + facts.get("detail", "")
    if not PAPER.search(text) or not MARK.search(text):
        return None
    if re.search("叶脉|叶背|树叶|落叶", text) and re.search("拓印|压印|滚墨", text):
        return "print"
    if re.search("传阅|互赠|交换|传递", text):
        return "note"
    return "sketch"


def desk_drawing(facts):
    scene = desk_scene(facts)
    if scene in ("note", "sketch") and re.search(
            "弯路|小路|旅程|远方|成长|旅途", facts["name"] + "\n" + facts.get("detail", "")):
        return "trail"
    return scene


def sentences(text):
    return [p.strip() for p in re.split(r"(?<=[。！？])|[\n；]", text) if p.strip()]


def complete(text):
    return text if text.endswith(("。", "！", "？", "”")) else text + "。"


def short_sentence(text, limit=64):
    """Prefer a complete unit to an arbitrary character cut, even in a long paragraph."""
    for item in sentences(text):
        if len(item) <= limit and not INTERNAL.search(item):
            return complete(item.rstrip("，、："))
        if "，" in item:
            first = item.split("，")[0].strip()
            if 8 <= len(first) < limit and not INTERNAL.search(first):
                return complete(first)
    return ""


def steps(detail):
    rows = []
    for raw in detail.splitlines():
        found = STEP.match(raw)
        if found:
            parts = re.fullmatch(r"([^：:]{1,15})[：:]\s*(.+)", found[1])
            rows.append(parts.groups() if parts else ("", found[1]))
    return rows


def workshop(facts):
    return facts["mode"] == "预告" and len(steps(facts.get("detail", ""))) >= 2


def analyze(detail):
    """Split numbered items by purpose. Keep participation rights outside the selection budget."""
    actions, rights = [], []
    for label, description in steps(detail):
        raw = label + description
        if INTERNAL.search(label):
            continue
        clauses = []
        for clause in re.split("[，。；]", description):
            if (re.search(r"不打分|不外传|可以不分享|不强制|自愿发言|自愿分享|不点名|不轮流|允许旁听", clause)
                    and not INTERNAL.search(clause)):
                clauses.append(re.sub(r"^.*[：:]", "", clause))
        if clauses:
            rights.append("，".join(clauses))
        if INTERNAL.search(raw) or FACILITATOR.search(raw):
            continue
        if re.search("约定|规则|分工|开幕|闭幕|领导致辞|合影|物资|物料|结算|自由离场", label):
            continue
        if re.search("分享", label) and rights and "自愿" in raw:
            continue
        actions.append((label, description))
    supply = re.search(r"(?:[^，。；\s]{0,5}材料由(?:主办方|协会|社团|现场|组织方)(?:统一)?提供|无需自备[^，。；\n]{1,14})", detail)
    return actions, list(dict.fromkeys(rights)), supply[0] if supply else ""


def reader_line(description):
    """Small grammatical changes only. Do not paraphrase logistics or invent a new step."""
    value = re.sub(r"^(?:参与者|参加者|每人|每位同学|大家|同学们)(?:可以|可)?(?=在|把|挑|选|拿|将|用|从|先|画|写|给)", "", description)
    value = value.replace("让自己", "让你")
    value = re.sub("通过组内(匿名留言|留言|评语)获得反馈", r"读读同组同学的\1", value)
    if "作品" in value:
        value = value.replace("每人为他人贴", "在上面贴")
    value = re.sub(r"，(?=每人|每位|在上面|也可以)", "。", value)
    return complete(value)


def hooks(actions, intro):
    # Only use a hypothetical supplied in the plan. Never invent a quote from a participant.
    options = [q for _, text in actions for q in re.findall(r"“([^”\n]{4,25})”", text) if not INTERNAL.search(q)]
    friend = next((q for q in options if re.fullmatch("如果是(?:你|你的)?(?:好)?朋友(?:遇到|碰到)(?:这件事)?", q)), "")
    if friend:
        issue = re.search(r"一件最近([^，。的]{2,10})的事", intro)
        if issue:
            return ["最近有" + issue[1] + "的事吗？",
                    friend.removesuffix("这件事") + "，你会怎么说？"]
        return ["把自己换成朋友，你会对朋友说什么？", "同样的话，能不能也说给自己听？"]
    question = next((q for q in options if q.endswith("？")), "")
    if question:
        return [question]
    lead = next((s for s in sentences(intro) if len(s) <= 55 and not INTERNAL.search(s)
                 and not re.search(r"本活动|具体环节|活动流程|工作人员|主办单位|^(?:此次|本次)", s)), "")
    pair = re.fullmatch(r"(.{5,14})，((?:观察|看看|试着|听听|拿起|找到|再看).{3,10})[。！]?", lead)
    if pair:
        return [complete(pair[1]), complete(pair[2])]
    return [complete(lead)] if lead else []


def information(facts):
    return ["## 活动信息", facts["name"], *[
        "**" + label + "**　" + facts[key]
        for key, label in (("audience", "对象"), ("date", "时间"), ("place", "地点"),
                           ("deadline", "报名截止"), ("signup", "报名"))
        if facts.get(key)
    ]]


def conditions(detail, body):
    """Keep explicit public restrictions even when the corresponding step was not selected."""
    existing = "\n".join(body).replace("**", "")
    result = []
    for line in detail.splitlines():
        match = STEP.match(line)
        text = match[1] if match else line
        if INTERNAL.search(text) or re.search("主持人|工作人员|组长|志愿者", text):
            continue
        for sentence in sentences(text):
            if not LIMIT.search(sentence):
                continue
            _, sep, part = sentence.partition("：")
            if (sentence in existing or sentence in result or
                    (sep and part and part in existing)):
                continue
            result.append(complete(sentence))
    return result


def paragraphs(activities):
    """Keep a step and its explanation together. Never split a mandatory field or a quote."""
    groups = []
    for _, text in activities:
        if len(text) <= 48:
            units = [text]
        else:
            units = sentences(text)
        for unit in units:
            if groups and len(groups[-1]) <= 17 and len(groups[-1]+unit) <= 32:
                groups[-1] += unit
            else:
                groups.append(unit)
    return groups


def compose(facts):
    """Create the unassisted local preview from the participants' portion of a numbered plan."""
    name, detail = facts["name"], facts["detail"]
    actions, rights, supply = analyze(detail)
    intro = detail.split(next(x for x in detail.splitlines() if STEP.match(x)), 1)[0]
    lead = hooks(actions, intro)
    short = name.split("——", 1)[0].strip() or name
    header = "团辅预告" if re.search("团体辅导|团辅", name) else "活动预告"
    title = header + "｜" + short
    body = list(lead)
    paper = desk_scene(facts)
    turns = [(key, s) for key, s in actions if re.search("纸背|纸的背面|纸张背面|翻到背面|翻面", s)]
    has_reverse = bool(paper and turns)
    topic = "一张纸的两面" if has_reverse else ("动手试一试" if paper else "现场会做什么？")
    selected = actions[:4]
    if turns and turns[0] not in selected:
        selected = selected[:3] + [turns[0]]
    if selected:
        body.append("## " + topic)
        activities = []
        for label, task in selected:
            prompts = re.findall(r"“([^”]{3,21})”", task)
            if (has_reverse and (label, task) in turns and len(prompts) == 2 and
                    "重写" in label and "或" in task):
                activities.append((label, "把纸翻到背面。"))
                line = "试着从“" + prompts[0] + "”或“" + prompts[1] + "”的角度重写。"
            else:
                line = reader_line(task)
            activities.append((label,line))
        body.extend(paragraphs(activities))
        closing = re.search(r"最后(由(?:主办方|协会|社团)?(?:邀请的)?(?:[\u4e00-\u9fff]{0,10})(?:老师|导师)(?:点评|讲评|总结)[^。！；\n]{0,14}[。！])", intro)
        if closing and not INTERNAL.search(closing[0]):
            body.append("活动结束前，" + closing[1])
    if rights or supply:
        body.append("## 一定要发言吗？" if any(re.search("发言|分享|不点名", r) for r in rights) else "## 参加前")
        if rights:
            text = "".join(map(complete, rights))
            body.append(re.sub(r"可以不分享|自愿发言|自愿分享|允许旁听", r"**\g<0>**", text, count=1))
        if supply:
            body.append(complete(supply))
    body += information(facts)
    body += conditions(detail, body)
    # The short description draws on source sentences, not the heading or the event details.
    synopsis = next((s for s in sentences(intro) if re.match(r"^(?:参与者|参加者|大家|同学们)(?:把|将|用|在|从|先)", s)
                     and not INTERNAL.search(s)), "")
    if synopsis:
        synopsis = reader_line(re.split(r"，(?:最后由|最后请|活动结束|由主办方)", synopsis)[0])
    summary = short_sentence(synopsis) or short_sentence("".join(lead)) or (
        short_sentence(reader_line(selected[0][1])) if selected else "") or short
    deck = topic if has_reverse else next((label for label, _ in selected if 3 <= len(label) <= 14), short)
    if len(deck) > 14 or deck in (name, short):
        deck = next((line.rstrip("，。") for _, text in selected for line in re.split("[，。]", text)
                     if 5 <= len(line) <= 14 and line not in name), topic)
    options = [lead[0] if lead else topic, deck + "｜" + short]
    return dict(title=title, title_options=options, summary=summary, body="\n\n".join(body),
                poster="\n".join((name, deck, facts["date"], facts["place"], facts["signup"])))
