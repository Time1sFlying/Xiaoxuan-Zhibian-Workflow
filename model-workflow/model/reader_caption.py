"""Short public captions. Keep the object with its action, or the observation with its actor.

Work from complete, public sentences only. A location, date, eligibility
rule or a second half of an instruction is not a free-standing invitation.
"""
import re

from . import change_notice, editorial, participation, reader_turn

_RISK=re.compile(
    r"若|如遇|假如|如果|万一|只要|一旦|取消|可能|视情况|待定|择期|计划|暂定|视天气|请勿|"
    r"仅限|当地|凭|截止|须|需|限于|费用|名额|据说|拟|预计|待确认|[“”「」#*<>｜]|https?://")
_ACTION=re.compile(r"^(?:一起|大家|每[人组]|各自|你可以|请)?"
                   r"(?:把|对照|沿途|观察|比较|看|记录|写|画|拍下|找到|找找|听|用|对比|读|挑|试读|折|收集|分组|排练|剪|从|印|跟着|辨认|在[^，。]{1,7}(?:上|面|里|中)(?:写|画|读|看|听|记))")
_DEICTIC=re.compile(r"^(?:回到|最后|再|接着|读完|等到|之后|还|也|第二|收回|活动|项目|本次|[就此把]?[这那个它]|先|随后)|"
                    r"上面|另一|接下来|前者|后者|完成后|各自的|他[的们]|其余|上一步|同一张图|报名|讲完|回到|撤回|拍完|请假")
_TEAM=re.compile(r"([\u4e00-\u9fff]{1,5}组)负责[^，。]+，([\u4e00-\u9fff]{1,5}组)负责[^，。]+。")
_CHANGE=re.compile(r"([\u4e00-\u9fff]{1,9}(?:地点|教室|场地|集合点|时间))从[^，。]+(?:改为|调整为|更改为|移至)([^，。]+)。")


_BRIEFING = re.compile(
    r"^((?:本次)?(?:活动|讲座|课程)(?:将|会)?(?:首先|先)?(?:详细|重点)?"
    r"(讲解[\u4e00-\u9fff]{1,7}(?:规则玩法|基本规则|规则|技巧|方法|流程|要点))"
    r"(?:、[\u4e00-\u9fff]{2,15}){0,3})(?:[，。；]|$)")


def briefing(f, rows):
    """Recover an actual subject from the start of a long syllabus sentence.

    The headline keeps the teaching verb and the subject together. A shared
    summary retains the full, uninterrupted list. Only use an explicit lesson,
    never a conditional or a promise that readers get to try it themselves.
    """
    if (f["mode"]!="预告" or re.search(
            r"取消|可能|原计划|原定|待定|不再|终止|暂定|视情况|改为|待确认|仅限|只限|如果|另行|拟定|仅对|除外|除非|方可|才会|如遇",f["detail"])):
        return "", ""
    items=[]
    for row in rows:
        if (row in f["detail"] and not editorial.private_note(row,f["detail"])
                and (match:=_BRIEFING.match(row)) and not re.search(
                    r"[不未须仅限需或]|比如|例如|只对|只向|条件|另外|若|为准|调整|除外|示例|口号|备选|上届",row)):
            items.append((match[2],match[1]+"。"))
    return items[0] if len(items)==1 else ("","")


def _short(phrase,f):
    return 5<=len(phrase)<=14 and phrase not in f["name"] and not re.search(r"[的把在将和及或]$|[！？。；：:]",phrase)


def _selected(phrase, f):
    return bool(_short(phrase, f) and not _DEICTIC.search(phrase) and not _RISK.search(phrase)
                and not editorial.INTERNAL.search(phrase))


_GROUP_ROW=re.compile(r"([\u4e00-\u9fff]{1,5}组)负责[^。！？]+。")
_GROUP_NAME_RISK=re.compile(r"第|单|仅|一|两|每|各|同|全|这|那|本|有|原|由|只|不|临时|临近")
_START=re.compile(r"^(?:首先|第一(?:个)?环节|开场后|活动开始后)[，、]")
_CAP_QUALIFIER=re.compile(r"如果|如遇|待定|暂时|计划|预计|延期|更换|仅限|不再|视情况|取决于|另行|尚未")


def twin_groups(f,rows):
    """Pair roles over a sentence boundary without choosing a favourite."""
    if f["mode"]!="预告" or not re.search(r"招新|招募|纳新",f["name"]):
        return None
    public=[s for s in rows if s in f["detail"]]
    if (f["detail"].count("组负责")!=2 or
            re.search(r"第三组|三组|还有.{1,6}组|另设|另有|停招|暂停|暂不|已满|不再|取消|名额已|不招|仅招|只招|暂缓|不开放|延后|暂未|条件成熟|试运行|待定",f["detail"])):
        return None
    for a,b in zip(public,public[1:]):
        x,y=_GROUP_ROW.fullmatch(a),_GROUP_ROW.fullmatch(b)
        if (x and y and x[1]!=y[1] and a+b in f["detail"] and
                not _GROUP_NAME_RISK.search(x[1]+y[1]) and not _CAP_QUALIFIER.search(a+b) and
                not re.search(r"不|备选|调剂|取消|满员|拟|或|暂|仅|还未|也许|待|若|第三|特殊情况|除了",a+b)
                and not editorial.INTERNAL.search(a+b)):
            return x[1]+"和"+y[1], a+b
    return None


def chosen_task(row):
    """One bounded choice, without other actors or conditions."""
    task = re.fullmatch(r"(?:参与者|参加者|来参加的同学)(?:可|可以)(自行|自由|自己)?"
                        r"(?:选择|挑选)(一[部段幅张本首篇条件支枚朵棵株只片页盏封][\u4e00-\u9fff]{1,10})进行"
                        r"(配音|配乐|改编|手绘|剪辑|朗读|试读|试穿|临摹|翻拍|翻译|创作|拍摄|填色|描摹|写生)。",row)
    if task and not re.search("另|或|并|但|只有|须|需要|之后|之前|自行决定|同意|原定|若|不用|不能|不可|取消|暂|视情况|经由|以便|才",task[2]):
        return task
    return None


def scene(f,rows):
    """One concrete object, action or observation. Use only complete source clauses."""
    if f.get("past_event") or re.search(r"取消|暂不|暂缓|暂停|另行通知",f["detail"]):
        return "",""
    if f["mode"]=="回顾":
        # The observation and its extent travel together. Preserve “几片” or
        # “半个”, even when a later clause mentions a different sheet.
        for row in rows:
            if _CAP_QUALIFIER.search(row):
                continue
            m=re.fullmatch(
                r"(?:[^，。]{1,18}，)?(?:大家|同学们|队员们|社员们)(?:在[^，。]{1,9}上)?"
                r"((?:找到了|看到了|辨认出|听到了|发现了|看见了)"
                r"(?:半[个枚张段句页行]|几[处条张块朵句个枚片]|一[段处枚行条页])[^，。]{1,7})"
                r"(?:，另一[^，。]{2,17})?。",row)
            if (m and _selected(m[1],f) and not re.search("不|未能|没|以为|似乎|仅有|只有|说|如果|以便|将|会|或|但|却|结果|原来",row.split("另一")[0])):
                return m[1],"保留实际看到的范围与数量"
        return "",""
    if f["mode"]!="预告":
        return "",""
    for row in rows:
        s=_START.sub("",row)
        if _CAP_QUALIFIER.search(s) or re.search(r"不|只|未|禁止|才能|可能|限|前提|由.+决定",s) or participation.protected(s):
            continue
        # Retain the actor, especially when the reader is entitled to observe only.
        m=re.fullmatch(r"([^，。]{1,7}(?:社员|成员|助教|导师|老师|队员|教练|师傅|同学)|社员|助教|导师|老师|队员|教练|师傅)"
                       r"(?:将|会|先|现场){0,2}(演示|示范)(?:怎样|如何|怎么)([^，。]{2,14})。",s)
        if m:
            actor,what=m[1],m[3]
            if not re.search(r"邀请|向|请|将|由|拟|需|希望|为|跟|活动|和|原定|等",actor):
                phrase=actor+m[2]+what
                if _selected(phrase,f):
                    return phrase,"保留演示者和具体动作"
                phrase=actor+"现场"+m[2]
                if "现场" in s and _selected(phrase,f):
                    return phrase,"操作留给原来的演示者"
        if not participation.alone(f["detail"]):
            task=chosen_task(s)
            if task and task[3] in ("配音","配乐","填色","剪辑","临摹","翻拍","朗读","试读","翻译","改编","描摹","写生"):
                # Don't infer a free choice of any subject from a fixed brief.
                phrase=("可自选" if task[1] else "可选")+task[2]+task[3]
                if _selected(phrase,f):
                    return phrase,"保留能挑选的对象和具体做法"
            m=re.fullmatch(r"(?:参加者|参与者|同学们|你)(?:可以|可)([^，。]{4,14})。",s)
            if not m or re.search(r"自己的|后|之前|先|再|之后|完成|许可|另|或者|若|通过|同意",m[1]):
                continue
            task=m[1].replace("自行","自己",1) if m[1].startswith("自行") else m[1]
            if _ACTION.match(re.sub(r"^自己","",task)) and len(task)<=13:
                phrase=("可以" if len(task)<=12 else "可")+task
                if _selected(phrase,f):
                    return phrase,"保留可以单独理解的参与动作"
    return "",""


def verbatim(f,rows):
    """An unchanged fragment for keep-verbatim drafts. Do not invent a subject."""
    if f.get("past_event") or f["mode"]!="预告":
        return "",""
    for s in editorial.sentences("\n".join(rows)):
        if (s not in f["detail"] or editorial.STEP.match(s) or editorial.INTERNAL.search(s)
                or re.search(r"不|只|须|需|或|若|再|才能|仅|经同意|可不|示范|演示|限定|试点|未|待定",s)
                or _RISK.search(s) or participation.protected(s)):
            continue
        hit=re.fullmatch(r"(每人(?:挑|选|抽)一[首本幅张片只枚件朵段支把条部][^，。]{1,6})(?:，请[^，。]+)?。",s)
        if hit and _selected(hit[1],f):
            return hit[1],"只选用原文中独立完整的动作"
        if s.endswith("。") and _selected(s[:-1],f) and _ACTION.match(s):
            return s[:-1],"保留材料原话"
    return "",""


def verified_shift(s,stamp):
    """A time change needs a matching day and start time in the fact sheet."""
    match=re.fullmatch(r"(周[一二三四五六日天])[\u4e00-\u9fff]{1,6}(?:推迟|改|提前|调整)(?:至|到|为)"
                       r"(早上|上午|下午|晚上)([一二两三四五六七八九十]|\d{1,2})点(半)?(?:开始|集合)?。",s)
    if (not match or re.search("不|再|暂|又|原|传|或|可能|待|拟|若|如|未|尚|否|并非",s)
            or match[1] not in stamp):
        return False
    actual=re.search(r"(?<!\d)([01]?\d|2[0-3])[:：]([0-5][0-9])(?!\d)",stamp)
    if not actual:
        return False
    h=int(match[3]) if match[3].isdigit() else "零一二三四五六七八九十".find(match[3].replace("两","二"))
    if not 1<=h<=11:
        return False
    if match[2] in ("下午","晚上"):
        h+=12
    return (int(actual[1]),int(actual[2]))==(h,30 if match[4] else 0)


def dated_notice(f,rows):
    """Choose one public day-specific instruction without losing its date.

    For relocation, both the new location and day must match the supplied facts.
    Keep the old address and all other operations in the body.
    """
    if f["mode"]!="通知" or f.get("past_event"):
        return ""
    detail=f["detail"]
    move,issue=change_notice.relocation(f,rows)
    if issue or move:
        return move.caption if move and move.day and _short(move.caption,f) else ""
    date=f.get("date","")
    choices=[]
    for s in editorial.sentences("\n".join(rows)):
        if not (s.endswith("。") and s in detail and not editorial.private_note(s,detail)):
            continue
        clause=s.split("，")[-1] if re.fullmatch(r"因[^，]{2,18}，[^，]+。",s) else s
        closed=re.fullmatch(r"((?:本|这|下)?周[一二三四五六日天])暂停(接收|接待|借出|办理|开放|受理|发放|归还|登记|借用)([\u4e00-\u9fff]{1,7})。",clause)
        if not closed:
            continue
        when=closed[1]
        days=set(re.findall(r"(?:周|星期)([一二三四五六日天])",date))
        if (days!={when[-1]} or re.search(r"若|如遇|假如|待确认|计划|暂定|可能|另有|原计划|原定|原通知|拟|更正|更改为|仍在|前提|取消调整|曾经|原本|以往|仅限|仅对|[“”]|不再暂停",detail)):
            continue
        choices.append(clause[:-1])
    return choices[0] if len(choices)==1 and _short(choices[0],f) else ""


def notice_requirement(f,rows):
    """Copy a complete handover instruction only when it applies without exceptions."""
    if f["mode"]!="通知" or f.get("past_event"):
        return ""
    detail=f["detail"]
    if re.search(r"若|如遇|如有|如果|无需|不必|不用|丢失|遗失|也可|或|另行|例外|取消|暂缓|待定|"
                 r"代领|代取|补办|未带|未携带|仅限|只限|不再|原先|更正|尚未|除外|群内|证件号|第一批|第二批|"
                 r"仅需|仅对|有的|部分|只对|只需|忘带|特殊|只有|可免|免[检带]|另有|视情况|但|改为出示|如未|原要求|例[如子]|[：:]",detail):
        return ""
    options=[]
    for s in editorial.sentences("\n".join(rows)):
        m=re.fullmatch(r"((?:领回|领取|取回|借用|归还|交还|报到|入场|签到|入馆|进场)"
                       r"[\u4e00-\u9fff]{0,5}时(?:请|需|须)(?:出示|带上|携带)"
                       r"(?:原)?(?:收据|领取单|借用单|借条|凭条|取件码|入场券|预约码|电子票|报名回执|确认邮件|校园卡|学生证))。",s)
        if (m and s in detail and _short(m[1],f)
                and not re.search("的|不|与|和|后|以前|先|仅|暂|再|原定",m[1])
                and not editorial.private_note(s,detail)):
            options.append(m[1])
    return options[0] if len(options)==1 else ""


def source(f,rows,focus,watch):
    """Return a grounded second line plus the editorial reason, or no suggestion."""
    if f.get("past_event"):
        return "", ""
    plain=[s for s in rows if s in f["detail"] and s.endswith("。")
           and not editorial.INTERNAL.search(s) and not editorial.STEP.match(s)
           and not _RISK.search(s) and not s.startswith(("#","*","-","•"))]
    if f["mode"]=="通知":
        move,issue=change_notice.relocation(f,rows)
        if issue or move:
            if move and _short(move.caption,f):
                return move.caption,"核对变更适用的星期、办理事项和新地点"
            return "",""
        dated=dated_notice(f,rows)
        if dated:
            return dated,"保留变更适用的星期和具体事项"
        for s in plain:
            if verified_shift(s,f.get("date","")) and _short(s[:-1],f):
                return s[:-1],"核对新时刻后保留变更主语"
            direct=re.fullmatch(r"(?:因[^，。]{2,25}，)?([^，。]{0,8}(?:地点|场地|会场|集合点|教室))(?:移至|改到|改至|改为|调整为)([^，。]{2,16})。",s)
            if _CAP_QUALIFIER.search(s) or re.search("不[会能可再]|尚未|未[曾能]|取消|并非|原计划|(?:本来|曾经|原先)|或许|暂不",s):
                continue
            if direct:
                actual=f.get("place") or ""
                phrase=direct[1]+"改为"+actual
                # A short place name can be completed only from the checked
                # venue, never guessed from the old address or a time field.
                if ((actual==direct[2] or (len(direct[2])>=3 and actual.startswith(direct[2])
                        and not re.match(r"[0-9A-Za-z]",actual[len(direct[2]):]) and
                        not re.search(r"[0-9A-Za-z楼栋室号]$",direct[2]))) and _short(phrase,f)
                        and not _RISK.search(actual) and not re.search("或|及|、|另|不|临时|待|未|原定|暂|[，。]",actual)):
                    return phrase,"保留变更对象和已核实的新地点"
            m=_CHANGE.fullmatch(s)
            if m and m[2] in (f.get("place"),f.get("date")):
                label=m[1]+"改为"+m[2]
                if len(label)>14:
                    for part in ("借用地点","归还地点","集合地点","报到地点","登记地点","集合时间","出发时间","报名时间","开放时间"):
                        if m[1].endswith(part) and part in f["name"]:
                            label=part+"改为"+m[2]
                            break
                if _short(label,f):
                    return label,"保留变更对象和新安排"
        reminder=notice_requirement(f,rows)
        if reminder:
            return reminder,"完整保留交接时应出示的凭证"
        return "", ""
    groups=twin_groups(f,rows)
    if groups and _selected(groups[0],f):
        return groups[0],"把不同段落的两组并列"
    if f["mode"]=="预告" and re.search(r"招新|招募|纳新",f["name"]):
        for s in plain:
            m=_TEAM.fullmatch(s)
            if m and not re.search("不|另|其它|其他|暂|先|再|各|两|每|第",s):
                names=m[1]+"和"+m[2]
                if _selected(names,f):
                    return names,"把两组并列，不单推其中一组"
    if watch:
        # Prefer the listener's own viewpoint. Pulling an instruction out
        # of context can silently give the reader the demonstrator's job.
        for s in plain:
            m=re.fullmatch(r"(?:大家|观众|同学们)(?:可以|可|能)?(?:坐)?(在台下(?:看|听|观摩)[^，。]{2,14})，"
                           r"(?:不能|不得|不可|禁止)上手[^，。]*。",s)
            if m and _selected(m[1],f):
                return m[1],"写清读者在台下看或听"
        for s in plain:
            if re.fullmatch(r"(?:只|仅)(?:开放|可|允许)(?:旁听|观看|观摩)，不(?:接受|开放)[^，。]+。",s) and _short(s[:-1],f):
                return s[:-1],"把旁听限制写在一起"
            who=reader_turn.demonstration(s)
            if who and _selected(who[1][:-1],f):
                return who[1][:-1],"写明由谁演示"
        for s in plain:
            m=re.fullmatch(r"([^，。]{1,8}负责(?:转动|操作|调节|演示|控制|演奏)[^，。]{2,7})，观众(?:不|仅).+。",s)
            if m and _selected(m[1],f):
                return m[1],"保留原来的操作人"
            if re.fullmatch(r"同一[^，。]{1,7}(?:做成|制成|洗出|印出|拍出|剪出)两[^，。]{2,7}。",s) and _selected(s[:-1],f):
                return s[:-1],"用同一份材料做出的两件东西"
        return scene(f,plain)
    # Short, original visual or audio observation. Preserve both terms
    # of a comparison and avoid promising a reaction.
    if f["mode"]=="回顾":
        for s in plain:
            if (re.fullmatch(r"第一[遍次版轮段场组][^，。]{1,6}，第二[遍次版轮段场组][^，。]{1,6}。",s)
                    and _short(s[:-1],f)):
                return s[:-1],"并列材料里记下的两次变化"
    for s in plain:
        if re.search(r"未|无法|禁止|不能|不许|不可|不建议|只允许|授权|是否|保密|自愿|不得|不要|仅供|只在|晚于|之前|最后",s):
            continue
        # In an ordered exercise the object (e.g. a letter on the table)
        # and the action can be read without the step number.
        m=re.fullmatch(r"(?:第一(?:个)?环节，)?(?:参与者|参加者)(?:根据)([^，。]{1,10}(?:来信|明信片))写(一[封张][^，。]{1,6})。",s)
        if m:
            phrase="读"+m[1]+"，写"+m[2]
            if _selected(phrase,f):
                return phrase,"把读和写连在一起"
        m=re.fullmatch(r"(?:参与者|参加者|你)(?:可以|可)(?:自己|自行)(?:选择|选|挑)([^，。]{2,7})。",s)
        if m:
            phrase="可以自己选"+m[1]
            if _selected(phrase,f):
                return phrase,"只说能自己选择的部分"
        m=re.fullmatch(r"(?:大家|同学们|你)(?:在|沿着)[^，。]{1,12}(?:寻找|找|走|看)[^，。]{2,9}，((?:画下|拍下|拍一张|记录|抄下|读出|写下)[^，。]{3,12})。",s)
        if m and _selected(m[1],f) and not re.search("它|那里|照片中|其中|上面",m[1]):
            return m[1],"用完整的记录动作"
        m=re.fullmatch(r"([^，。]{1,6}(?:先示范|先演示)[^，。]{1,6}，再(?:分组|一起)(?:练习|尝试|练一遍|练习一次))。",s)
        if m and _selected(m[1],f):
            return m[1],"把示范人和练习顺序写在一起"
        if "分组进行" in s:
            m=re.match(r"(?:同学们|大家|参与者|参加者)将分组进行(声音|照片|图像|树叶|标本|素材)采集[，。]",s)
            if m:
                return "分组采集"+m[1],"保留分组和实际采集对象"
        m=re.match(r"(?:参与者|参加者|你)(?:可|可以)(?:自己|自行)?(从[^，。]{2,8}[里中](?:挑|选)一[^，。]{2,6})[，。]",s)
        if m and _selected(m[1],f):
            return m[1],"交代可以从哪里挑什么"
        m=re.fullmatch(r"每[人组]从[^，。]+[选挑]一[张条枚件本支]，((?:沿途记录|对照|按)[^，。]{4,14})。",s)
        if m and _selected(m[1],f):
            return m[1],"保留选择之后的具体动作"
    suggestion=scene(f,plain)
    if suggestion[0]:
        return suggestion
    for s in ([focus] if focus in plain else [])+plain:
        if (not _selected(s[:-1],f) or not _ACTION.match(s) or participation.protected(s)
                or re.search(r"禁|不|无[法权须需]|仅|条件|完成后|几乎|才|撤回|集合|人员|设备|离场|通知",s)):
            continue
        return s[:-1],"选用材料里的完整短句"
    return "", ""
# A secondary caption can come from one self-contained clause. Unlike
# headline(), this fallback must also work when the source requests verbatim
# wording. Preserve a quantity, a choice, or both halves of a contrast.
_UNSAFE_FRAGMENT=re.compile(r"不|若|照原|如若|否则|仍需|仅|只|按要求|经过|决定|视[天情]|除非|"
                            r"不能|未|并非|另行|自备|同意|资格|授权|中止|暂停|随机|先到|已经|预定|"
                            r"领取|领走|借走|自行操作|专人|满额|抽取|自愿|截止|暂|前提|选中|审批|需要")
_HEAD_ACTION=re.compile(r"^(?:每[人桌组]|你可[以]?|可以|请|大家|一起|各自)?(?:带[一上来]|"
                        r"整理|清点|收集|按[尺颜年]|比较|听[一听]|闻[一闻]|读[一读]|看[一看]|找找|沿着|"
                        r"观察|辨认|抄写|跟着|画出|记录|拍下|描下|做[一张]|挑一|试读|折一|选一|拿一|把[^，]+[写画放摆印贴摊挂])")
_MULTI=re.compile(r"第一([遍场版次轮段回组页])，([^，。]{4,26})。")


def observed_pair(rows,detail):
    for a,b in zip(rows,rows[1:]):
        m=_MULTI.fullmatch(a)
        if (m and a+b in detail and b.startswith("第二"+m[1]+"，") and b.endswith("。")
                and len(a+b)<=56 and not _RISK.search(a+b) and not editorial.INTERNAL.search(a+b)
                and not re.search(r"未定|不确定|似乎|可能|推测",a+b)):
            return a,b
    return None


def setting(row):
    """Return a single well-scoped place and task, or nothing."""
    m=re.fullmatch(r"(?:参与者|参加者|参与活动的同学)将在([\u4e00-\u9fff]{1,10}(?:间|房|室|厅|场馆|工坊))(内|里)?进行"
                   r"(试读|试讲|速写|写生|临摹|朗读|练习|排练|录音|剪辑|拍摄|试音|试唱|创作|讨论|交流|练笔|配音|合唱|彩排)。",row)
    if m and not re.search(r"开场|开始|结束|仅|后|前|每|各|由|先|再|另|与|和|期间|时间|自行|指定|获准|名单|内的|空闲|能否|视|拟|需|须|若|限|暂|待|不|未|只",m[1]):
        return m
    return None


_PLAN_B = re.compile(
    r"(?:如果|要是|如遇|遇上|碰上|若)(?:下雨|降雨|大雨|大风|雨太大|风太大|雨天|雷雨|天气不好|天气有变|场地关闭)，"
    r"(?:就|则|改|就改|转)?在[\u4e00-\u9fff]{2,6}(?:读|看|听|写|画|练|做|排练|练习|看一看|围读)[\u4e00-\u9fff]{1,6}。")


def public_action(f,rows,*,fixed=False):
    """Choose a complete act over a reminder. Preserve the condition or consent."""
    if f["mode"]!="预告" or f.get("past_event"):
        return "",""
    for s in editorial.sentences("\n".join(rows)):
        if (s not in f["detail"] or not s.endswith("。") or editorial.private_note(s,f["detail"])
                or editorial.INTERNAL.search(editorial.NO_DETAIL.sub("",s))):
            continue
        # A backup activity needs the entire condition and a definite action.
        if (_PLAN_B.fullmatch(s) and _short(s[:-1],f)
                and not re.search(r"不|禁止|取消|无法|可能|拟|另作安排|尚未|待|视情况|才|仅|只|暂|考虑",s)):
            return s[:-1],"备用活动与天气条件一起保留"
        if fixed:
            continue
        # Do not remove the author's consent when moving the verb up front.
        m=re.fullmatch(r"把你(愿意公开|愿意分享)的(一[段则篇张封首件])([\u4e00-\u9fff]{2,6})"
                       r"(抄|写|画)在(?:纸上|信纸上|稿纸上)，(.+)。",s)
        if (m and editorial.NO_DETAIL.fullmatch(m[5]) and not re.search("不|未|仅|如果|自己|别人|他人|姓名|联系|电话",m[3])):
            act=m[4]+m[2]+"你"+m[1]+"的"+m[3]
            if _selected(act,f):
                return act,"保留自己决定公开什么，留空的项目在摘要和正文交代"
    return "",""


def suggested(f,rows,*,fixed=False):
    """Look for a sharper caption when the leading topic is too broad.

    Only work with complete statements that survived conversion to the
    public article. No generic deletion of the left side of a comma.
    """
    if f.get("past_event") or f["mode"]=="通知":
        return "",""
    detail=f["detail"]
    act=public_action(f,rows,fixed=fixed)
    if act[0]:
        return act
    if f["mode"]=="预告":
        for s in editorial.sentences("\n".join(rows)):
            # The privacy instruction itself is public. Do not expose a
            # contact, even when a private value follows the instruction.
            omit=editorial.NO_DETAIL.search(s)
            if (omit and s in detail and _short(omit[0],f)
                    and not editorial.private_note(s,detail)
                    and (not omit.start() or s[omit.start()-1] in "，。；")):
                return omit[0],"直接提醒读者应留空的项目"
    public=[s for s in editorial.sentences("\n".join(rows))
            if s in detail and s.endswith("。") and not editorial.STEP.match(s)
            and not editorial.INTERNAL.search(s) and not s.startswith(("*","#","-","•"))]
    if f["mode"]=="回顾":
        pair=observed_pair(public,detail)
        if pair:
            first=pair[0][:-1]
            if _short(first,f):
                return first,"先呈现第一次观察，正文再对照第二次"
            action=first.partition("，")[2]
            if _selected(action,f) and not re.search("又|还|未|不|只有|已经|忽然|终于|才|其|曾|似乎",action):
                return action,"先呈现第一次观察，正文再对照第二次"
        for s in public:
            if (_selected(s[:-1],f) and not re.search(r"获奖|计划|似乎|猜|可能|据|误以为|归还|交给|用于|供|禁止|未经|合影|撤场|离场|收好|只剩",s)
                    and re.search(r"贴着|挂着|躺着|摆着|写着|留着|空着|躲在|撞在|刻着|落在|印着|排在|画着|没擦掉",s)):
                return s[:-1],"选一处现场还能看见的细节"
        return "",""
    if re.search("招新|招募|纳新",f["name"]):
        for s in public:
            if (re.fullmatch(r"(?:两|三|四|各)(?:种|个|类)?(?:岗位|小组|组|职位|方向|角色|部门)(?:均|都)?(?:可以|可|允许)(?:同时|一起|兼|一并)报名。",s)
                    and not re.search(r"仅能|只选|限选|不可兼|不得兼|不支持|择一|暂不接受兼",detail)
                    and _short(s[:-1],f)):
                return s[:-1],"两个岗位都要看得见，点明能否兼报"
    for s in public:
        if not fixed and not _RISK.search(s) and not _UNSAFE_FRAGMENT.search(s):
            # Keep the person at the board, including an obligatory or
            # optional modal. Never transfer that person's task to readers.
            m=re.fullmatch(r"(助教|教练|讲解员|老师|队员|社员|师傅)(会|将)在([^，。]{2,6}上)(画出|写下|标出|描出|展示|演示)([^，。]{2,9})。",s)
            if m:
                short=m[1]+"在"+m[3]+m[4]+m[5]
                if _selected(short,f):
                    return short,"交代谁在何处展示什么"
        if (not _RISK.search(s) and not re.search("不[是按]|变动|才可|前提|暂定|原定|取消后",s)
                and re.fullmatch(r"[^。]+[，。]以[^。，]{2,10}(?:通知|公告|消息|回执|邮件)为准。",s)):
            actual=s.split("，")[-1][:-1]
            if _short(actual,f) and re.search("根据|是否|待定|另行通知",s):
                return actual,"先告诉读者应以谁的消息为准"
    if not fixed:
        for a,b in zip(public,public[1:]):
            solo=setting(a)
            count=re.fullmatch(r"(每人有[一二两三四五六七八九十0-9]{1,2}次机会)(?:，[^。]{2,32})?。",b)
            if (solo and count and a+b in detail and not _RISK.search(b)
                    and not _UNSAFE_FRAGMENT.search(b) and not re.search("如果|视情况|只有|除非",detail[:detail.index(a)])):
                text=solo[3]+"，"+count[1]
                if _short(text,f):
                    return text,"把这项动作和每人有几次机会放在一起"
        for s in public:
            if _RISK.search(s) or _UNSAFE_FRAGMENT.search(s):
                continue
            task=chosen_task(s)
            if task and task[3]=="写生":
                phrase="挑"+task[2]+"来写生"
                if _selected(phrase,f):
                    return phrase,"从可挑选的写生对象切入"
            # Retain who performs both actions and whether a reader is a listener.
            m=re.fullmatch(r"(?:[^，。]{1,5}场)?先(听|看)(?:老师|社员|队员|同学|同学们|演奏者)?([^，。]{2,5})，再\1([^，。]{2,7})(?:的版本|版)。",s)
            if m and not re.search("可选|部分|片段|录像|回放|录音",s):
                phrase="先"+m[1]+m[2]+"，再"+m[1]+m[3]
                if _short(phrase,f):
                    return phrase,"并列先后听到或看到的两个版本"
    for s in public:
        if (_RISK.search(s) or _UNSAFE_FRAGMENT.search(s) or participation.alone(s)
                or re.search("安排|示范|演示|工作人员|组长|志愿者|分工|负责|提醒|轮流|另选|经由|发给|要求",s)):
            continue
        # Keep the explicit reader permission, and only remove a redundant
        # pronoun. Never change a named person's role or group allocation.
        head=s[:-1].partition("，")[0]
        candidates=[head]
        if re.match("^(?:参与者|参加者|同学们|你)可以",head):
            candidates.append(re.sub(r"^(?:参与者|参加者|同学们|你)","",head))
        if re.match(r"^先[^，。]{3,20}，再把",s):
            candidates.append(s.split("，再",1)[1][:-1])
        for clause in candidates:
            if (_HEAD_ACTION.match(clause) and _selected(clause,f)
                    and not re.search("其中|里面|它们|这个|那件|上面|这张|手上|它的|交给|自己决定|对方|用完|写完|安全|废弃|清点|每个|自带",clause)
                    and not re.search(r"(?:以后|前|后|时|为了|让|如果|越|越好|之一|前来|的同学|同学们|兴趣|之后|以上|以下)$",clause)):
                return clause,"取材料里的完整动作，不补写结果"
    return "",""
