"""Extract a reader's itinerary from labelled campus plans, without a model or network."""

from datetime import date
import re

from . import plan_sections

EXTRA = {"audience": "对象", "deadline": "报名截止"}
ARCHIVE = "往期活动试稿，请勿据此报名。"
DUAL = "材料同时提到问卷星和素拓网。请核对活动报名与学分认定是否要分别登记，勿承诺学分。"
PAST = "预告中的活动日期已过。仅供试排，请勿作为新活动发布。"
STEP = re.compile(r"^\s*(?:[（(]?\d{1,2}(?:[.．、)）](?!\d))|[①-⑳])\s*(.+)")
INTERNAL = re.compile(
    r"(?:^|[。；\n])\s*(?:请|所有|全体)?(?:工作人员|志愿者|值班同学|场务|干事)(?:凭.{1,8}|按要求|重新|再次)(?:重新|再次)?(?:入场|进场|验票|检票)|"
    r"撤场|清场|场地复原|布置会场|物料清点|布场|流程彩排|人手安排|预算|经费|报销|"
    r"(?:工作人员|志愿者|干事|场务|执行人员)(?:须|应|请|需|将|提前|于|在|到场|[0-9:：\s点分时半前后上午下午晚上]){0,22}(?:布置(?:展台|场地|现场|展位|场馆|桌椅)|搭建展台|报到集合|签到集合|到场准备|现场准备)|"
    r"(?:工作人员|志愿者|干事|值班(?:同学|人员|老师)|执行人员|场务|后勤(?:人员|组)|管理员)"
    r"(?:负责|于结束后|在散场后|需|请|须|应|统一|将|提前|最后|协助|现场|分头|按组|依次){0,4}"
    r"(?:清点|归置|收拾|回收|整理|复位|摆放|归还)(?:现场|所有|场内|备用|借用的|剩下的|剩余|借来的|活动){0,2}"
    r"(?:桌椅|座椅|桌子|椅子|钥匙|物料|物资|物品清单|用具|器材|借用清单|签到用品|胸牌)|"
    r"执行分工|工作人员分工|内部(?:备注|流程|安排)|签[到退]表|学号|身份证|联系方式|负责人|"
    r"联系电话|手机号|(?<!\d)1[3-9]\d{9}(?!\d)|[\w.-]+@[\w.-]+|(?:QQ群?|微信号)[：:]"
)
# These are public instructions to OMIT a value. Never treat the presence
# of the word 联系方式 alone as permission to include a submitted contact.
_OMIT_FIELD=r"(?:个人|本人|自己的|你的|他人的)?(?:联系方式|手机号码?|联系电话|学号|身份证号码?|微信号|电子邮箱|邮箱|姓名)"
_OMIT_AT=r"(?:在(?:纸条|便签|留言条|作品|原稿|表格|报名表|卡片|明信片|纸张|纸|信封|稿件|照片|封面|问卷|文件名|展签|评论区|留言区)(?:上面|上|中|里|内|背面|正面|末尾)?)?"
_OMIT_FIELDS=rf"{_OMIT_FIELD}(?:[、和或]{_OMIT_FIELD}){{0,3}}"
NO_DETAIL=re.compile(
    rf"(?:{_OMIT_FIELDS}(?:一栏)?(?:请|一律|均|都)?(?:留空|不填|无需填写|不必填写|请勿填写|请勿公开|请隐去)"
    rf"|(?:请勿|不要|不得|不用|无需|不必|不需要|请不要){_OMIT_AT}(?:附上|留[下出]?|填写|公开|写[上下]?|标注|公布|提供|提交){_OMIT_FIELDS}"
    rf"|(?:请|记得)(?:擦去|遮住|隐去|删去|去掉|抹去){_OMIT_FIELDS})"
    r"(?=[，。；！？、\s]|$)")
_VALUE=re.compile(r"\d{6,}|[:：]\s*[A-Za-z0-9]{4}|https?://|[\w.-]+@|<|>")


# "清场" describes both a staff duty and a rule for ticket holders. Only
# remove that single word from the private-note check when the immediate
# public instruction and its source are present. Keep inspecting the rest.
REENTRY=re.compile(
    r"(?:(?:中场|场间|两场之间|换场时|转场时|每场结束后|首场结束后|第[一二三1-3]场结束后|散场时|场次之间|场次更换时)"
    r"(?:会|将|须|要|需要|都要|统一|安排|进行|先){0,3}清场"
    r"(?:[，。；]\s*)[^。！？；：:\n]{0,50}(?:重新入场|重新进场|再次入场|二次检票|再次检票|重新验票|重新检票|凭票入场|"
    r"再次进场|不能留场|不得留场|离场后再入场|重新排队))")
ENTRY_RULE=re.compile(r"重新入场|重新进场|重新验票|重新检票|二次检票|再次检票|再次[进入]场|不得留场|不能留场|凭.{0,12}票.{0,8}(?:入场|进场)")


_STAFF=re.compile("工作人员|志愿者|值班|场务|内部|负责人|组务|干事|执行组|后勤|管理员")
def intermission(text,source):
    """After splitting paragraphs, retain only the verified first half of a pair."""
    if not text.endswith(("清场。","清场；","清场")) or len(text)>24 or _STAFF.search(text):
        return False
    for match in REENTRY.finditer(source):
        # A staff instruction on either side of the break is not public.
        if (re.split(r"[。；]",match[0],maxsplit=1)[0]==text.rstrip("。；")
                and not _STAFF.search(match[0]) and not _VALUE.search(match[0])
                and not INTERNAL.search(match[0].replace("清场","",1))):
            return True
    return False


# Only an aggregate is public here. No arbitrary name, column, URL or
# identifier can fit this grammar, even after the counts.
_TALLY=re.compile(r"签到表(?:上|里)?(?:共|共有|记有|有|合计)?\d{1,4}(?:个名字|人|名|位)"
    r"(?:[，,](?:其中|另有|还有)?\d{1,4}(?:名|位|人)(?:为|是)?"
    r"(?:领队|志愿者|指导老师|工作人员|老师|社员|同学|学生|录音指导|教练)(?:[、和及](?:领队|志愿者|指导老师|工作人员|老师|社员|同学|学生|录音指导|教练))*)?"
    r"(?:[，,](?:实际|最终)(?:参加|上场|参赛|参与|完成|出席|到场|到场参加)(?:采集|演出|比赛|活动|体验|录制)?(?:的)?"
    r"(?:同学|学生|选手|人数)?(?:共|为|有)?\d{1,4}(?:名|人|位))?[。！]?")


# “负责人” can also be the reader of a public submission instruction.
# Only admit the generic role followed by a bounded filing action. Never
# waive checks for a named contact, phone number, account or private task.
_ROLE_FORM=re.compile(
    r"^(?:请)?(?:各院系?|各学院|学院|报名|院系|各单位|各代表队|参赛队|参赛单位|队伍|各班级|班级)?负责人"
    r"(?:(?:取得|获得)(?:学院|学校|院系)?管理员授权后[，,]?)?"
    r"(?:应当|需要|请|须|需|应|务必)?(?:于|在)(?:20\d\d年)?\d{1,2}月\d{1,2}[号日]"
    r"(?:上|下|中|晚|午|早|晚间|\d|:|：|点|时|分|\s){0,10}之?前"
    r"(?=[^。！？\n]{1,100}(?:晋级材料|电子版|纸质版|报名表|参赛表|报名材料|作品|名单|参赛人员|参赛信息|参赛队伍))"
    r"(?=[^。！？\n]{0,87}(?:录入|填报|交给|提交|上交|发到|交至|发至|报送|递交|报名))"
    r"(?P<action>[^。！？\n]{3,115})[。！]?$")
# Match complete tokens rather than trying to recognise real names. An
# unfamiliar destination stays in the local source for the editor to check.
_FORM_TOKENS=re.compile(
    r"(?:[北南浙河中川交山复华西东师工科农医海]大|学校|校园|校内)?(?:体艺|体育|竞赛|运动会|活动报名|文体|第二课堂)"
    r"|电子版|纸质版|电子档|电子表格|晋级材料|报名材料|报名表|报名|参赛表|参赛人员|参赛信息|参赛队伍|作品|名单"
    r"|提交|上交|录入|填报|交给|发到|发至|交至|报送|递交|上传|填写|复查|核查|审核|注册|创建|确认|完成|盖章"
    r"|组委会|学生会|团委|主办方?|竞赛组|参赛队|赛事|院系|学校|学院|各院|校方|校|院|邮箱|系统|平台|应用|网站|小程序"
    r"|通过|使用|登录|一致的|队伍|团队|成员|队员|人员|信息|材料|指定|官方|统一|附件|按要求|按时"
    r"|并将|并把|将|把|向|并|和|与|或|及|至|到|的|后|在|[“”‘’「」『』、,，；;（）() \t]")


def public_form(text):
    match=_ROLE_FORM.fullmatch(text.strip())
    return bool(match and not _FORM_TOKENS.sub("",match["action"]))


def private_note(text,source):
    """Exempt only a verified, value-free instruction. Never waive unrelated checks."""
    if plan_sections.PRIVATE.match(text) or plan_sections.CHORES.match(text) or plan_sections.DESK.search(text):
        return True
    if _TALLY.fullmatch(text.strip()) and text.strip() in source:
        return False
    if (public_form(text) and text.strip() in source and text.count("负责人")==1
            and not re.search(r"分工|个人|同学|老师|姓名|联络|电话|短信|[微短]信|联系|邮箱[：:]|[＠@<>]|"
                              r"[\w.-]+\.(?:cn|net|org|com|edu)|\d{5,}|[A-Za-z0-9]{7,}|工号|账号|密钥|密码|"
                              r"发给|交给个人|预算|清点|(?:交至|报送|发至|交给|发到).{1,18}(?:老师|同学)",text)
            and not re.search(r"(?:交至|报送至|发至|交给|发到)(?!(?:校|院|指定|学院|组委会|参赛|团委|电子|校方|活动|赛事|主办|官方|竞赛))",text)
            and not INTERNAL.search(text.replace("负责人","",1))):
        return False
    if intermission(text,source):
        return False
    if not NO_DETAIL.search(text) and not REENTRY.search(text):
        return bool(INTERNAL.search(text))
    if _VALUE.search(re.sub(r"[\s\-—·]+","",text)):
        return True
    masked=NO_DETAIL.sub(lambda m:"" if m[0] in source else m[0],text)
    def public_break(m):
        if m[0] not in source or _STAFF.search(m[0]) or _STAFF.search(masked[:m.start()].rsplit("。",1)[-1]):
            return m[0]
        return m[0].replace("清场","",1)
    masked=REENTRY.sub(public_break,masked)
    return bool(INTERNAL.search(masked))


FACILITATOR = re.compile(r"主持人|组长|负责人|工作人员|老师[做作]总结|中场休息|茶歇|签到|签退|分组|开场|收束|收尾")
PAPER = re.compile(r"纸上|纸张|纸背|纸片|纸卡|卡纸|画纸|便签|明信片|信纸|书签|拼贴|拓印|手[账帐]|A[345]\s*纸", re.I)
MARK = re.compile(r"绘画|画出|画下|画在|拼贴|书写|手写|写下|写给|写出|留言|拓印|压印|速写|贴纸|线描")
LIMIT = re.compile(r"仅限|(?<!舍)不得|请勿|务必|(?:请|须|需|应)自备|(?:须|需)携带|自费|费用|收费|免费|"
                   r"遇雨|雨天|如遇|取消|延期|改期|截止|提前报名|名额|满额|未满|年龄限制")


def is_past(facts, today=None):
    """Only classify explicit calendar days. Both endpoints of a range must be known."""
    if facts.get("mode") != "预告":
        return False
    value = re.sub(r"\s+", "", facts.get("date", ""))
    clock=r"(?:上午|中午|下午|晚上|傍晚|早上|晚|早)?(?:[01]?\d|2[0-3])[:：][0-5]\d"
    window=clock+rf"(?:[至到—–~～-]{{1,2}}{clock})?"
    match = re.fullmatch(
        r"(20\d\d)(?:年|[./-])(\d{1,2})(?:月|[./-])(\d{1,2})(?:日|号)?"
        r"(?:[（(]?(?:周|星期)[一二三四五六日天][)）]?)?"
        rf"(?:[，,]?{window}(?:[，,、/／及和；;]{window})*)?", value)
    if not match:
        # Never use the start alone to classify a series that could still be open.
        day=r"(20\d\d)年(\d{1,2})月(\d{1,2})[日号](?:(?:[01]?\d|2[0-3])[:：][0-5]\d)?"
        span=re.fullmatch(day+r"[至到—–~～-]{1,2}"+day,value)
        if not span:
            return False
        try:
            first=date(*map(int,span.groups()[:3]))
            last=date(*map(int,span.groups()[3:]))
            return first<=last<(today or date.today())
        except ValueError:
            return False
    try:
        return date(*map(int, match.groups())) < (today or date.today())
    except ValueError:
        return False


def filing_note(facts,key):
    """Empty rehearsal-only fields belong in the editor's review, not the story."""
    if facts.get("review_mode")!="draft":
        return False
    mode=facts.get("mode")
    if key=="account":
        return (facts.get("emptyAccount") is True and facts.get(key)=="主办单位待确认"
                and (mode=="回顾" or facts.get("past_event") is True or facts.get("demo") is True))
    if key=="signup":
        return (facts.get("emptySignup") is True and mode=="预告" and facts.get("past_event") is True
                and facts.get(key)=="报名方式待确认")
    if key=="date":
        return (facts.get("emptyDate") is True and facts.get(key)=="时间待确认"
                and (mode=="回顾" or facts.get("past_event") is True))
    if key=="place":
        return (facts.get("emptyPlace") is True and facts.get(key)=="地点待确认"
                and (mode=="回顾" or facts.get("past_event") is True))
    return False


def tidy_rehearsal(facts,body):
    """Keep real instructions verbatim, including uncertainties supplied by the editor."""
    omit={"**"+label+"**　"+facts[key] for key,label in (("signup","报名"),("place","地点"),("date","时间"))
          if filing_note(facts,key)}
    if not omit:
        return body
    return re.sub(r"\n{3,}","\n\n","\n".join(row for row in body.split("\n")
                                      if row.strip() not in omit)).strip()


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
    for raw in plan_sections.visible_lines(detail):
        found = STEP.match(raw)
        if found:
            parts = re.fullmatch(r"([^：:]{1,15})[：:]\s*(.+)", found[1])
            rows.append(parts.groups() if parts else ("", found[1]))
    return rows


def workshop(facts):
    detail=facts.get("detail","")
    return facts["mode"]=="预告" and (len(steps(detail))>=2 or bool(contest_parts(detail)))


def paper_exchange(facts):
    """A shared sheet that comes back for a second pass, not a postcard giveaway."""
    detail = facts.get("detail", "")
    return bool(facts.get("mode") == "预告" and desk_scene(facts) == "note"
                and re.search(r"纸背|纸的背面|纸张背面|翻到背面|翻面|翻过来|重写", detail)
                and re.search(r"回应|留言|回信|批注|寄语", detail)
                and re.search(r"自我|情绪|心理|团辅|团体辅导|成长|烦恼|挫折|心事|回望|换位|反思|换视角", facts["name"] + detail))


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
        # In a perspective-taking exercise, “如果是主持人…” describes the
        # reader's writing prompt. An actual host assignment stays private.
        direction = re.sub(r"(如果|假如|要是)是(?:主持人|组长)(?=或|，|会)", r"\1是另一位同学",
                           description) if re.search(r"纸背面|纸的背面|翻面", description) else description
        if (INTERNAL.search(raw) or plan_sections.CHORES.match(direction)
                or FACILITATOR.search(label + direction) and not plan_sections.public_demo(label,direction)):
            continue
        if re.search("约定|规则|分工|开幕|闭幕|领导致辞|合影|物资|物料|结算|自由离场", label):
            continue
        if re.search("分享", label) and rights and "自愿" in raw:
            continue
        actions.append((label, description))
    visible = "\n".join(plan_sections.visible_lines(detail))
    supply = re.search(r"(?:[^，。；\s]{0,5}材料由(?:主办方|协会|社团|现场|组织方)(?:统一)?提供|无需自备[^，。；\n]{1,14})", visible)
    return actions, list(dict.fromkeys(rights)), supply[0] if supply else ""


def reader_line(description):
    """Small grammatical changes only. Do not paraphrase logistics or invent a new step."""
    # Removing “可以” would turn permission into an instruction. Keep the
    # subject for individual limits and in statements about a specific group.
    value = re.sub(r"^(?:参与者|参加者|大家|同学们)(可以|可)?(?=在|把|挑|选|拿|将|用|从|先|画|写|给)",
                   lambda m: "可以" if m[1] else "", description)
    value = re.sub(r"^(?:参与者|参加者)(可以|可)?自行选择([^，。]{1,8})，将\2(转印|印|贴|放|画|刻|绣)(到|在)",
                   lambda m: ("你可以" if m[1] else "")+"自己选"+m[2]+"，把它"+m[3]+m[4], value)
    value = value.replace("让自己", "让你")
    value = re.sub("通过组内(匿名留言|留言|评语)获得反馈", r"读读同组同学的\1", value)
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
    lead = next((s for s in sentences(intro) if len(s) <= 55 and not private_note(s,intro)
                 and not plan_sections.preamble(s)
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


def closing_notes(detail):
    """Recover only explicitly public clauses from mixed closing/staff rows.

    Anchored matches matter. '拟发放' and '未确定是否发放' must not become
    promises. Never relabel a participant as a photographer or vice versa.
    """
    found = []
    for label, description in steps(detail):
        # A final step often has no label. Only an explicit end marker
        # qualifies it. A staff assignment containing the same words does not.
        if not label:
            end = re.fullmatch(r"(?:活动|课程|分享|交流|展演)?结束(?:后|时)[，、\s]*(.+)",description)
            if not end:
                continue
            description = end[1]
        elif not re.fullmatch(r"收尾(?:与撤场)?|闭幕|合影(?:与离场)?|活动结束|自由离场|结束(?:与撤场)?",label):
            continue
        if re.search(r"拟|若|如果|如有|视情况|待定|待确认|不发放|取消|改为|未定|仅限|需先|工作人员专属|"
                     r"只限|仅对|视乎|前提|有意向|授权|另需|须经|视天气|尚未|或将|可能|暂不|暂定|"
                     r"内部(?:备注|安排)|分工|志愿者专属|以.+为准|仅供|经同意|获准|但是|除非",description):
            continue
        if re.search(r"(?:社员|志愿者|工作人员|老师|嘉宾|校友).{0,6}合影",description):
            continue
        for raw in re.split(r"[，。；]", description):
            phrase = raw.strip()
            if re.fullmatch(r"(?:现场)?发放(?:心理资源卡|活动手册|阅读清单|作品领取单|返程指引)", phrase):
                found.append("结束时会"+phrase+"。")
            elif phrase.removeprefix('集体') in ("合影自愿", "自愿合影", "合影自愿参加", "自愿参加合影", "合影不强制"):
                found.append("合影自愿参加。")
            elif phrase in ("可自行离场", "可提前离场", "可自愿参加交流", "作品可带走"):
                found.append(phrase+"。")
    return list(dict.fromkeys(found))


def conditions(detail, body):
    """Keep explicit public restrictions even when the corresponding step was not selected."""
    existing = "\n".join(body).replace("**", "")
    result = [s for s in closing_notes(detail) if s not in existing]
    for line in plan_sections.visible_lines(detail):
        match = STEP.match(line)
        text = match[1] if match else line
        text = plan_sections.LABEL.sub("",text)
        for sentence in sentences(text):
            if private_note(sentence,detail) or re.search("主持人|工作人员|组长|志愿者",sentence):
                continue
            if not (LIMIT.search(sentence) or plan_sections.REMINDER.search(sentence)
                    or NO_DETAIL.search(sentence) or ENTRY_RULE.search(sentence)
                    or intermission(sentence,detail)):
                continue
            _, sep, part = sentence.partition("：")
            if (sentence in existing or sentence in result or
                    (sep and part and part in existing)):
                continue
            result.append(complete(part if sep and part and (NO_DETAIL.search(part) or ENTRY_RULE.search(part)) else sentence))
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


def action_summary(opening, steps):
    """When the hook just sets a scene, keep the action that answers it in the digest."""
    if (len(opening) >= 26 or not opening.endswith(("。", "？")) or not 1 <= len(steps) <= 3
            or any(not s or s in opening or INTERNAL.search(s) or LIMIT.search(s)
                   or re.search(r"[*#<>]|\n|https?://",s) for s in steps)):
        return opening
    joined = opening + "".join(complete(s) for s in steps)
    return joined if len(joined) <= 64 else opening


_ORDINAL=re.compile(r"^\s*(?:(?:[（(]?\d{1,2}[、）)]|[（(][一二三四五六七八九十]{1,3}[）)]|"
                    r"\d{1,2}[.．](?!\d)|[①-⑳])\s*)?")
_ROUND=re.compile(r"初赛|复赛|预赛|决赛|第[一二三四五六七八九十\d]{1,2}阶段")
_SUBMISSION=re.compile(r"评选要求|评选标准|征集|征稿|作品要求|提交作品|报送作品")
_TOPIC=re.compile(r"^(?:(参赛要求|比赛要求|征稿要求|作品要求|笔记要求|投稿要求|提交要求|评选要求|评选标准|"
                  r"评分标准|奖项设置|奖励设置|证书及奖品设置|比赛安排|比赛时间|赛程安排|参赛须知|"
                  r"第[一二三四五六七八九十\d]{1,2}阶段)\s*(?:[：:]\s*|(?=$)))")
_STAFF_ROW=re.compile(r"主持人|组长|筹备组|评委须|宣传组|开会|现场布置|布置现场|"
                      r"(?:工作人员|干事|志愿者|裁判)(?:需要|须|应|负责|提前|到场|签到|集合|注意|必须|统一|做好|准备)|"
                      r"^(?:工作人员|志愿者|裁判|干事|赛务|领队|分工|后勤)|名单汇总|统分员|"
                      r"退场清理|物料|[［【]联络|群号|https?://|二维码见|待审批|待审核")
_RULES_READER=re.compile(r"提前|参赛|投稿|必须|原创|署名|不得|照片|只能|可带|可多人|组队|携带|"
                         r"提交|上交|补交|签到|检录|现场报到|弃权|限时|材料|自备|最多|最少")


def contest_parts(detail):
    """Keep the order of an explicit contest schedule and its entry rules.

    Ordinal markers before dates are common. A chronological shortlist of
    four workshop actions can drop the actual submission and check-in rules.
    Return only text supported by the public lines. No guessed closing date.
    """
    visible="\n".join(plan_sections.visible_lines(detail))
    if (len(visible)>3500 or len(set(_ROUND.findall(visible)))<2
            or not re.search("参赛|选手|比赛|大赛|作品|征集|征稿",visible)):
        return []
    # A series such as ①甲；②乙 must retain its first ordinal too.
    contents=visible.splitlines()
    if sum(bool(_ORDINAL.match(row).group().strip()) for row in contents)<2:
        return []
    lines=[v.strip() if len(re.findall("[①-⑳]",v))>1 else _ORDINAL.sub("",v,count=1).strip()
           for v in contents]
    if (not _SUBMISSION.search(visible) and not re.search("参赛要求|参赛者|参赛选手|比赛要求",visible)):
        return []
    parts=[]
    group="征集与评选" if _SUBMISSION.search(visible) else "赛程"
    for line in lines:
        if not line:
            continue
        if (m:=_TOPIC.match(line)):
            group=m[1] if not _ROUND.fullmatch(m[1]) else group
            line=line[m.end():].strip()
            if not line:
                continue
        if (plan_sections.SIGNPOST.fullmatch(line) or _STAFF_ROW.search(line) or private_note(line,detail)
                or re.fullmatch(r"比赛共分为.{1,3}个阶段[。]?",line)):
            continue
        if not parts or parts[-1][0]!=group:
            parts.append((group,[]))
        for sentence in re.split(r"(?<=[。！？])",line):
            sentence=sentence.strip().rstrip("；;")
            if sentence and not sentence.endswith(("：",":")):
                parts[-1][1].append(complete(sentence))
    parts=[(name,items) for name,items in parts if items]
    if not any(_RULES_READER.search(item) for _,items in parts for item in items):
        return []
    return parts


# A short caption will also appear on the cover and in alternate titles.
# Unlike body text it has no preceding sentence to qualify who can do what.
_GENERAL_AIM=re.compile(r"积极参与|热烈欢迎|圆满成功|预期效果|激励大家|传递.{0,12}理念|"
                        r"收获.{0,10}(?:快乐|友谊)|提升.{0,8}意识|增进友谊|碰撞灵感|"
                        r"助力.{0,8}发展|营造.{0,8}氛围|开阔视野|丰富.{0,8}生活")
_DEPENDENT_CAPTION=re.compile(
    r"^(?:将|其中|并且|从而|或者|但是|如果|如有|若|并由|以此|为此|随后|然后|也可|其余|由此|使得|提交大会|产生正式)|"
    r"[的把与和及或将]$|[（()）“”【】《》；：:]|表决通过|选举办法|票箱|监票人|候选人")
_EXPLAINED=re.compile(
    r"^(?:由)?(?:老师|会长|主讲人|学长|学姐|导师|嘉宾|社员|同学们?|大家)(?:将|会)?"
    r"(?:分享|讲解|介绍|讨论|演示|示范)((?:如何|怎样)(?:写好|撰写|拍摄|构图|设计|选择|制作|改写|搭建|编排|绘制|剪辑|准备|整理)"
    r"[\u4e00-\u9fff]{1,7}?)(?:和(?:本次|此次)活动的(?:目的与意义|主题|内容))?[。？]?$")
_PAIR_CHOICE=re.compile(
    r"^(?:(?:朗诵|演讲|展示|表演|讲述|演示|比赛|发言)(?:时间为|时长为|限时)\s*\d{1,2}"
    r"(?:\s*[-–—至]\s*\d{1,2})?\s*分钟[，,])?"
    r"(可(?:以)?[\u4e00-\u9fff]{2,4}[，,]?也可(?:以)?[\u4e00-\u9fff]{2,4})[。]?$")


def generic_aim(value):
    """Broad benefits are not a description of the actual activity."""
    return bool(_GENERAL_AIM.search(value))


def weak_caption(value):
    return bool(_DEPENDENT_CAPTION.search(value) or generic_aim(value))


def _caption_pick(selected, name, topic, source=""):
    """Take the whole subject of a talk or a self-contained public action."""
    if re.search(r"如遇|另行|改为|拟定|暂定|延期|取消|未定|不再|原计划|仅限|需先|另有|暂停|原定|以.{1,12}为准",source):
        return topic
    options=[]
    for _,task in selected:
        if INTERNAL.search(task):
            continue
        if m:=_EXPLAINED.fullmatch(task):
            phrase=m[1]
            if not re.search(r"不能|禁止|取消|仅限|不再|待定|或者|[章节或和及与]$",phrase) and phrase not in name:
                return phrase
        for whole in sentences(reader_line(task)):
            if re.search(r"如果|若|仅限|只限|需先|必须|除非|禁止|未经|不得|不再|可[以选]|也可|暂定|原定|计划|取消|为准",whole):
                continue
            # Avoid turning the second half of a conditional, instruction
            # or staff assignment into an open invitation.
            value=whole.rstrip("。")
            if (5<=len(value)<=14 and value not in name and not weak_caption(value)
                    and not re.search(r"[，,]|^组织成员|^(?:老师|工作人员|讲解员|会长|社员|嘉宾|指导教师)",value)):
                options.append(value)
    return next(iter(options),topic)


def _choice_caption(groups):
    """Keep both permitted forms. Do not detach a personal exception or phase."""
    source="\n".join(item for _,items in groups for item in items)
    if re.search(r"仅|只适用|另行|例外|除外|特殊情况|一旦|若|未定|待定|拟于|原定|以往|原计划|另有|限于|只对|暂停|"
                 r"初赛.{0,12}(?:可|允许)|决赛.{0,12}(?:可|允许)|"
                 r"(?:初赛|决赛|复赛|预赛|预选赛|选拔赛)(?:阶段|要求|规则|时|中|期间|[：:])|"
                 r"(?:禁止|不得|不可|不能|必须|只可|不允许|须)(?:带稿|脱稿|携带|使用|组队|独自|单人|照稿)|"
                 r"(?:取消|改为|限于|方可|拟定|暂定|一律|以.+为准)",source):
        return ""
    choices=[m[1] for heading,rows in groups if heading in ("参赛要求","比赛要求","参赛须知")
             for item in rows if (m:=_PAIR_CHOICE.fullmatch(item))]
    if (len(choices)==1 and len(choices[0])<=14 and
            not re.search(r"不可|不能|免费|[不仅限禁须应需免或奖]|上台|获赠",choices[0])):
        return choices[0]
    return ""


def _contest_copy(facts,groups):
    name=facts["name"]
    short=name.rsplit("——",1)[-1].strip()
    if not re.search("赛|征集|征稿",short):
        short=name
    rows=[s for _,items in groups for s in items]
    first=next((s for s in rows if re.search("报名|进行线上征集|征集作品|提交作品|初赛",s)
                 and len(s)<=62),rows[0])
    summary=first if len(first)<=72 else short
    # A heading only appears when it actually has a paragraph.
    body=[line for label,items in groups for line in ["## "+label,*items]]
    body.extend(information(facts))
    # If a permission is ambiguous, a fallback must not pick it up again.
    sub=_choice_caption(groups) or next((item.rstrip("。") for item in rows
              if len(item.rstrip("。"))<=14 and
              re.fullmatch(r"(?:\d{1,2}月)?\d{1,2}[日号](?:初赛|预赛|复赛|决赛)。?",item)),
             groups[0][0])
    return dict(title="活动预告｜"+short,title_options=[short],summary=summary,
                body="\n\n".join(body),poster="\n".join((name,sub,facts["date"],facts["place"],facts["signup"])))


def compose(facts):
    """Create the unassisted local preview from the participants' portion of a numbered plan."""
    name, detail = facts["name"], facts["detail"]
    if groups:=contest_parts(detail):
        return _contest_copy(facts,groups)
    actions, rights, supply = analyze(detail)
    visible = "\n".join(plan_sections.visible_lines(detail))
    intro = visible.split(next(x for x in visible.splitlines() if STEP.match(x)), 1)[0]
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
    # Include the follow-up in a short discussion, with no extra scene.
    if (not paper and 4<len(actions)<=6 and re.search("研讨|交流|座谈|讨论|协商",name)
            and re.search("讨论|提案|交流|调查研究",visible)):
        selected=actions[:]
        topic="一起讨论什么？"
    if turns and turns[0] not in selected:
        selected = selected[:3] + [turns[0]]
    if selected:
        if lead or paper or len(selected)>3:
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
    if not paper and not synopsis and lead and len(actions) == len(selected):
        summary = action_summary(summary, [s for _, s in activities] if selected else [])
    deck = topic if has_reverse else next((label for label, _ in selected if 3 <= len(label) <= 14), short)
    if len(deck) > 14 or deck in (name, short):
        deck = _caption_pick(selected, name, topic, visible)
    if (not lead and not synopsis and not paper and topic=="一起讨论什么？"
            and not re.search("必须|仅限|不得|不再|取消|待定|改为|另行|视情况|如有", visible)):
        invitation=next((s for _,s in selected if 9<=len(s)<=52 and s in body
                         and re.fullmatch(r"邀请(?:现场|在场|到场)?(?:会员|同学|同学们|成员|社员)自愿(?:上台)?"
                                          r"(?:分享|介绍|讨论|讲述|展示)[^，；。！？]{2,34}。",s)), "")
        if invitation:
            summary=invitation
    options = [lead[0] if lead else topic, deck + "｜" + short]
    return dict(title=title, title_options=options, summary=summary, body="\n\n".join(body),
                poster="\n".join((name, deck, facts["date"], facts["place"], facts["signup"])))
