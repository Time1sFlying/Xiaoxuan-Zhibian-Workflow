"""Only use explicit spans from a campus plan. Never blend sibling events."""
from datetime import datetime
import re

from . import plan_sections, plan_pages, program_sections

_NUM=r"(?:[一二三四五六七八九十]{1,3}|\d{1,2})"
_PREFIX=rf"(?:{_NUM}[、.．）)]\s*|[（(]{_NUM}[）)]\s*)?"
_PART=re.compile(rf"^{_PREFIX}(?:活动主题方案|主题活动|分活动|子活动|活动项目|活动方案|活动|分会场|项目)\s*({_NUM})\s*[：:]\s*(.{{2,70}})$")
_ID=re.compile(r"@|https?://|[<>]|手机号|联系人|内部|联络信息略|联系与人员安排略|(?:\d[ \-]*){7,}")
_LIST=re.compile(r"[.．…·]{2,}\s*\d+$")
_MONTH_DAY=r"(?:20\d{2}\s*年\s*)?\d{1,2}\s*月\s*\d{1,2}\s*[日号](?:\s*\d{1,2}[:：]\d{2})?"
_WINDOW=re.compile(rf"^{_PREFIX}报名时间\s*[：:]\s*(?P<start>{_MONTH_DAY})\s*(?:[-~～至到]|[—–]{{1,2}})\s*"
                   rf"(?P<end>{_MONTH_DAY})(?:\s*[，,；;]\s*报名方式\s*[：:]\s*(?P<method>.{{2,85}}?))?[。]?$")
_SIGN_START=re.compile(rf"^{_PREFIX}(?:\S{{0,7}})?报名时间\s*[：:]")
_INTRO=re.compile(rf"^{_PREFIX}(活动简介|课程简介|讲座简介|考试内容)\s*(?:[：:]\s*(.*))?$")
_ARRANGE=re.compile(r"工作人员(?:提前|维持|集合|负责)|主持人介绍|设备调试|观影环境|考生交卷|监考人员|收回试卷|布置会场|清理场地|维护好现场秩序")
_WATCH=re.compile(r"影片|放映|观影|电影")
_LEARN=re.compile(r"授课|讲座|摄影课|课堂|课程|培训|讲解")
MULTI="材料包含多个独立活动，请先选其中一项。共用的主办方或报名条件请另行核对。"
MIXED="活动简介和流程有出入，流程中还出现观影或放映。暂按简介提取，请核对是否误用了旧稿及有无遗漏的参与须知。"
STAFF="流程里有筹备安排或报名步骤，暂取原文的公开内容。请另核对流程、参与须知和时间。"
ELIGIBLE="原流程含前期准备，暂取参赛要求。请对照比赛纪律核对签到、赛制与报名限制。"
REMOVED="报名原文包含已隐去的联络信息，报名栏已留空，请向组织方核实入口。"
SCREEN="影片名称或片单请对照节目单。简介里的举例不代表确定放映。"
SHORT="活动流程过简，已引用原文中的活动简介。请核对片名和现场环节。"
ENTRY="报名方式提到加群，未核实群入口。请补充有效入口，不要自行编写号码。"
PERIOD="报名截止取自报名时间区间的终点，请核实是否还有分场次或具体时刻。"
GAME="原流程以签到或组织分工为主，已取活动简介。请核对玩法、注意事项和最终游戏清单。"
INVALID_PERIOD="报名区间的日期、时刻或先后顺序不明确，已留空，请核对原文。"
END_MISMATCH="时间栏与流程中写的活动结束时刻不同，已留空。请核对完整起止时间，再同步修改活动内容。"
CROSS_DATE="中英文材料写的活动时间不一致。请对照原文核实日期和时刻，未确认前留空。"
REVIEW=(CROSS_DATE,MULTI,MIXED,plan_pages.AREA,plan_pages.ATTACH,plan_pages.HOSTS,STAFF,ENTRY,PERIOD,ELIGIBLE,REMOVED,SCREEN,SHORT,GAME,INVALID_PERIOD,END_MISMATCH,plan_pages.PASSAGE,plan_pages.UNCLEAR,plan_pages.ROLE_NOTE)
_STAMP=re.compile(r"(?:(20\d{2})\s*年\s*)?(\d{1,2})\s*月\s*(\d{1,2})\s*[日号](?:\s*(\d{1,2})[:：](\d{2}))?")
_DEADLINE=re.compile(rf"^{_PREFIX}报名方式\s*[：:]\s*(?:截至|截止)(?:到|至)?\s*({_MONTH_DAY})(?=\s*(?:短信报名|在|通过|网上报名|线上报名|[，,。；;]))")
_DEPT=r"[\u4e00-\u9fff·]{1,20}(?:学院|学部|书院)"
DEPARTMENTS=re.compile(rf"{_DEPT}(?:、{_DEPT}){{2,15}}的?(?:全体)?(?:师生|学生|同学|本科生|研究生)")



# A translated agenda can contradict its own invitation. Only compare
# explicit *event* stamps, not staff shifts, submission dates or sessions.
_TRANSLATED=re.compile(r"^(?:event\s+)?(?:date\s*(?:&|and|/)\s*time|date|event\s+time)\b\s*[:：]?\s*",re.I)
_CN_EVENT=re.compile(r"^(?:(?:活动|举办|举行|比赛|演出|讲座|沙龙)(?:日期|时间)|时间|日期)(?:为|定于|是|[：:])?\s*")
_DAY_CLOCK=re.compile(r"(?:(?:20\d\d)\s*(?:年|[-./])\s*)?(0?[1-9]|1[0-2])\s*(?:月|[./-])\s*"
                     r"(0?[1-9]|[12]\d|3[01])(?!\d)\s*[号日]?\s*(?:[（(][^（）()]{1,10}[)）])?[、,，\s]*"
                     r"(上午|中午|下午|晚上|早上|晚间|晚)?\s*([01]?\d|2[0-3])[:：]([0-5]\d)\s*([ap]\.?m\.?)?",re.I)


def translated_conflict(lines):
    """Return line numbers, never a repaired or guessed date."""
    pending=None
    stamps={}
    for n,s in plan_sections.visible_rows(lines):
        s=s.strip().lstrip("#>*-+ ").replace("**","").strip()
        if not s:
            continue
        label, pending=pending,None
        if heading:=_TRANSLATED.match(s):
            label="en"
            s=s[heading.end():].strip()
        elif heading:=_CN_EVENT.match(s):
            label="cn"
            s=s[heading.end():].strip()
        if not s:
            pending=label
            continue
        if not label and re.search(r"月|[日号]|上午|下午|中午|晚上",s) and re.search(
                r"在|于|举行|举办|欢迎|现场|见面|相约|参与|邀请|到场|讲座|沙龙",s):
            label="cn"
        if not label or re.search(r"截止|报名|提交|培训|签到|出发|集合|原定|延期|改为|暂定|候场|进场|彩排|场次|轮次|deadline|registration",s,re.I):
            continue
        if not (m:=_DAY_CLOCK.match(s)) or _DAY_CLOCK.search(s,m.end()):
            continue
        month,day,period,hour,minute,ampm=m.groups()
        h=int(hour)
        if period in ("下午","晚上","晚间","晚") or (ampm or "").lower().startswith("p"):
            h=h%12+12
        elif (ampm or "").lower().startswith("a"):
            h=h%12
        try:
            signature=datetime(2000,int(month),int(day),h,int(minute))
        except ValueError:
            continue
        stamps.setdefault(label,[]).append((signature,n))
    # Multi-session tables are handled by the programme selector instead.
    if not all(len(stamps.get(k,[]))==1 for k in ("en","cn")):
        return []
    en,cn=stamps["en"][0],stamps["cn"][0]
    return sorted((en[1],cn[1])) if en[0]!=cn[0] else []


def _stamp(text, year=None):
    match=_STAMP.fullmatch(text)
    if not match:
        return None
    try:
        # 2000 only checks the calendar for a yearless range. Never export it.
        return datetime(int(match[1] or year or 2000),int(match[2]),int(match[3]),
                        int(match[4] or 0),int(match[5] or 0))
    except ValueError:
        return None


def _in_order(start,end):
    first=_stamp(start)
    if first is None:
        return False
    last=_stamp(end,first.year)
    if last is None or ("年" not in start and "年" in end):
        return False
    if first.date()==last.date() and not all(re.search(r"[:：]",v) for v in (start,end)):
        return True
    return last>=first


_CLOCK=r"(?:[01]?\d|2[0-3])[:：][0-5]\d"
_END_ROW=re.compile(rf"^\s*{_PREFIX}({_CLOCK})\s*(?:本次|本场)?活动(?:正式)?结束(?:[。，,！；;\s]|$)")
_DATE_END=re.compile(rf"({_CLOCK})[-—–~～至到]{{1,2}}(?:20\d{{2}}年\d{{1,2}}月\d{{1,2}}日)?({_CLOCK})$")


def closing_conflict(lines,value):
    """A public end clock can contradict a one-day window, never replace it."""
    date=re.sub(r"\s+","",value)
    matches=re.findall(r"20\d{2}年\d{1,2}月\d{1,2}日",date)
    m=_DATE_END.search(date)
    if (not m or len(set(matches))>1 or re.search(r"下午|晚上|中午|凌晨|次日|每周|每天|场次|分场|暂定|另行",date)):
        return
    def clock(s):
        return tuple(map(int,re.split("[:：]",s)))
    if clock(m[1])>=clock(m[2]):
        return
    for n,line in plan_sections.visible_rows(lines):
        final=_END_ROW.match(line)
        if (final and clock(final[1])!=clock(m[2]) and not _ID.search(line)
                and not re.search("工作人员|待定|拟定|如有|预计|可能|另行|若|临时|改期",line)):
            return n,final[1]


def parts(lines):
    """One-based inclusive boundaries for one document, without duplicating its content."""
    found=[]
    for i,line in enumerate(lines,1):
        m=_PART.fullmatch(line.strip())
        if m and not _LIST.search(line.strip()):
            found.append((i,m[1],m[2].strip()))
    if len(found)<2 or len({k for _,k,_ in found})<2:
        return (program_sections.numbered_series(lines) or plan_pages.event_groups(lines)
                or program_sections.independent_briefs(lines))
    if program_sections.single_session(lines,found):
        return []
    return [dict(title=title if not _ID.search(title) else f"活动 {k}",
                 line=i,end=found[n+1][0]-1 if n+1<len(found) else len(lines))
            for n,(i,k,title) in enumerate(found)]


def selected_intro(lines,item,*,with_line=False):
    """Use the first nonblank line within the selected span, never the next activity."""
    i=item["line"]
    stop=min(item["end"],len(lines))
    while i<stop and not lines[i].strip():
        i+=1
    if i>=stop:
        return
    value=lines[i].strip()
    if (12<=len(value)<=260 and not _ID.search(value) and not _ARRANGE.search(value)
            and not (_WEATHER.search(value) or _ARRIVAL.search(value) or _ACCESS.search(value) or _HIDDEN.search(value))
            and not re.search(r"^[(（0-9一二三四五六七八九十]|[：:]|备注|待定|负责人|报名时间|工作组|人员分工",value)
            and re.search(r"[。！？]$",value)):
        return (value,i+1) if with_line else value


def registration(rows,scan):
    """Recognise a single labelled interval. No inferred months or contact numbers."""
    windows=[(n,text) for n,text in rows if _SIGN_START.match(text)]
    # A redacted SMS address cannot act as a signup link. Its explicitly
    # labelled deadline is still useful and has an independent source span.
    direct=[(n,m[1]) for n,s in rows if len(s)<175 and (m:=_DEADLINE.match(s))]
    if not windows and len(direct)==1 and sum("报名方式" in s for _,s in rows)==1:
        n,date=direct[0]
        if (_stamp(date) is not None and not any(re.search("另行|待定|暂定|调整|延长|延期|补报|候补|截止.{1,15}截止",s)
                                                   for i,s in rows if n<=i<=n+1)):
            scan.add("deadline",date,n,n)
    if len(windows)!=1:
        return
    n,text=windows[0]
    m=_WINDOW.fullmatch(text) if len(text)<175 else None
    if not m or any(re.match(r"^[（(注※*]",s) and re.search("另行|待定|暂定|调整|延长",s)
                    for i,s in rows if n<i<=n+2):
        return
    if not _in_order(m["start"],m["end"]):
        scan.notes.append(INVALID_PERIOD)
        scan.blocked.add("deadline")
        return
    scan.add("deadline",m["end"],n,n)
    scan.notes.append(PERIOD)
    method=m["method"]
    if method:
        scan.signup_heading=True
        if (_ID.search(method) or re.search(r"\d|微[信型]|联系|暂定|待定|另行|调整|工作人员|负责人|群号|二维码见",method)
                or not re.search(r"填写|提交|登记|预约|申请|报名",method)):
            return
        if re.search(r"群",method):
            if not re.fullmatch(r"(?:请)?(?:加|加入)(?:QQ|活动|报名|班级)?群(?:并|后)?(?:填写|提交)(?:报名|信息|登记)表",method):
                return
            scan.notes.append(ENTRY)
        scan.add("signup",method,n,n)


def public_intro(lines,details):
    """Replace a staff run sheet only when a clearly labelled public paragraph exists."""
    if len(details)>1:
        return
    content=details[0][2] if details else ""
    if re.match(r"^(?:前期准备|活动准备|前期宣传)[：:]",content):
        eligible=[(i,m[1].strip()) for i,line in enumerate(lines)
                  if (m:=re.fullmatch(r"参赛要求\s*[：:]\s*(.{6,270})",line.strip()))
                  and not _ID.search(m[1])]
        if len(eligible)==1:
            i,value=eligible[0]
            return ((i,"detail",value,i),ELIGIBLE)
    short=bool(len(content)<45 and re.search(r"观看影片|集体观影|观影交流|影片观看",content))
    exam_flow=bool(details) and all(_SIGN_START.match(row[2]) for row in details) and any(
        re.match(rf"^{_PREFIX}考试时间\s*[：:]",line.strip()) for line in lines)
    thin_game=(len(content)<=50 and re.search("签到|游戏规则讲解|休闲桌游|互动交流",content)
               and not re.search("须|自备|不得|禁止|限[时额]|分钟|提前|迟到|签到时间",content))
    if content and not (exam_flow or short or thin_game or _ARRANGE.search(content)):
        return
    candidates=[]
    for n,line in enumerate(lines):
        m=_INTRO.fullmatch(line.strip())
        if not m:
            continue
        end=n
        value=(m[2] or '').strip()
        if not value:
            end=next((i for i in (n+1,n+2) if i<len(lines) and lines[i].strip()),n)
            if end==n:
                continue
            value=lines[end].strip()
        if not (6<=len(value)<=600) or _ID.search(value) or _ARRANGE.search(value) or _LIST.search(value):
            continue
        exam=m[1]=="考试内容"
        if exam and not exam_flow and not any("监考" in row[2] or "交卷" in row[2] for row in details):
            continue
        if (not exam and not exam_flow and not short and (thin_game or "桌游" in content)
                and re.search("桌游|多人互动.{0,5}游戏",value)
                and re.search("规则|玩法|分组|策略|角色|竞技|核心",value)):
            candidates.append(((n,"detail",value,end),GAME))
            continue
        film=not exam and _WATCH.search(value)
        quiz=not exam and re.search("答题|题型|试题",value) and "答题" in content
        if not exam and (exam_flow or not (_LEARN.search(value) or film or quiz) or not re.search(r"[，。]",value)):
            continue
        if short and not film:
            continue
        if not content and not (film and re.search("观看|放映",value)):
            continue
        warning=MIXED if not exam and not film and _WATCH.search(content) else STAFF
        if film:
            warning=SHORT if short else SCREEN
        candidates.append(((n,"detail",value,end),warning))
    if len(candidates)==1:
        return candidates[0]


# These are review candidates. Only offsets leave the source reader and the
# user chooses which sentences actually become part of a public draft.
_QUOTED=re.compile(r"(?:我们|本[校院社馆会]|协会|学生会)(?:将|特|拟|决定)?(?:举办|开展|组织)[“「]([^“”「」。！？\n]{4,44})[”」]")
_CONTEST=re.compile(r"定于在?(?:20\d{2}年)?\d{1,2}月份?(?:\d{1,2}日)?(?:举办|开展)([^，,。；;！？\n]{3,29}(?:联赛|比赛|大赛|球赛))(?=[，,。；;！])")
_UNIT=re.compile(rf"^{_PREFIX}组织单位\s*[：:]\s*(.{{2,48}}(?:社|协会|团委|学会|学院|书院|俱乐部|学生会|中心))$")
_HIDDEN=re.compile(r"手机号码|联系|电话|微信|学号|学院\+|私聊|身份证|QQ|群号|负责人|工作人员|"
                   r"主席团|志愿者|裁判|监考|内部|彩排|预算|经费|报销|值班|理事会|工作组|保密|"
                   r"请假|联络|转账|(?:https?://|www\.)|(?:\d\D{0,2}){8,}",re.I)
_ACCESS=re.compile(r"(?:未(?:能|成功)?(?:抢到|报上|报名|预约|中签|入选)|没(?:有)?(?:抢到|报上|报名|约到|预约|中签)|"
                   r"即使不(?:报名|预约))[^。！？；]{0,25}(?:仍|可|也|欢迎|允许|不得|禁止|无法|不能|只限|不开放)")
_ARRIVAL=re.compile(r"^(?:各队(?:队长)?|参赛(?:运动员|同学|人员|队员|者|选手|队伍)|运动员|参加者|选手|队员|观众|参与者)"
                    r".{0,32}(?:签到|检录|报到|入场|弃权|取消资格)")
_WEATHER=re.compile(r"^(?:若|如|遇|因).{0,22}(?:天气|雨天|下雨|降雨|台风|暴雨|大雨|雷雨|雨雪).{0,44}(?:取消|另行通知|改期|更改|延迟|延期|调整)")
_CANDIDATE=re.compile(r"^\s*"+_PREFIX)
_NOTES=re.compile(r"^(?:活动内容|内容|活动流程|报名方式|报名|活动对象|参与对象|重要提醒|提示|温馨提示|特别说明|注|注意|参与须知|参赛须知|备注|说明|须知)\s*[：:]\s*")
_BAD_TAIL=re.compile(r"如有|可能|另行|暂定|待确认|候补|除外|延期|已取消|更正|待定")


def supplements(lines,fields,blocked):
    """Offer whole, unambiguous reader conditions outside the extracted body.

    A time change is a condition, never a new schedule. A signing-in player
    is a different role from a referee. A quoted activity name is a suggestion.
    """
    results=[]
    if {"detail","name","date","place"} & blocked:
        return results
    seen=set()
    existing=re.sub(r"\s+","","\n".join(fields.get(k,"") for k in ("signup","detail","audience")))
    def offer(kind,key,n,line,start,stop):
        phrase=line[start:stop]
        plain=re.sub(r"\s+","",phrase).strip("；;。")
        if (not plain or plain in seen or key in blocked or _ID.search(phrase)
                or (key=="detail" and plain in existing) or (key!="detail" and fields.get(key))):
            return
        seen.add(plain)
        results.append(dict(field=key,label=kind,line=n,end=n,
                            left=len(line[:start].encode("utf-16-le"))//2,
                            right=len(line[:stop].encode("utf-16-le"))//2))
    for n,line in plan_sections.visible_rows(lines):
        if not line.strip() or len(line)>640 or _HIDDEN.search(line) or _ID.search(line):
            continue
        if not fields.get("name") and not _BAD_TAIL.search(line) and not re.search("取消|曾经|去年|往届|上次|原定|不再|计划|此前|拟举办",line):
            for pattern in (_QUOTED,_CONTEST):
                for m in pattern.finditer(line):
                    offer("文中活动名","name",n,line,*m.span(1))
        if not fields.get("account") and (m:=_UNIT.fullmatch(line.strip())):
            start=line.index(m[1])
            offer("组织单位，请核对主办身份","account",n,line,start,start+len(m[1]))
        start=(_NOTES.match(line) or _CANDIDATE.match(line)).end()
        body=line[start:].rstrip()
        if len(body)>145 or not body or re.search("【示例】|上届|范例|以下为例|往年|去年|过往|原定|待核|测试|假设|曾经",body):
            continue
        label=None
        if _ACCESS.search(body):
            # Keep surrounding restrictions. Omit only a standalone nudge
            # to register, never eligibility or an actual numerical limit.
            if (nudge:=re.match(r"名额有限[，,]请尽早报名[^。；]{0,10}。(?=未|没)",body)):
                start+=nudge.end()
                body=body[nudge.end():]
            label="未报名或未入选时"
        elif _ARRIVAL.search(body):
            label="队长抽签" if "队长" in body and "抽签" in body else "签到与入场"
        elif _WEATHER.search(body):
            label="天气变动"
        if label:
            offer(label,"detail",n,line,start,start+len(body))
        if len(results)>=14:
            break
    ambiguous={k for k in ("name","account") if sum(r["field"]==k for r in results)>1}
    return [r for r in results if r["field"] not in ambiguous][:8]


# Dates in event names can be the name of a series. These hints never edit a
# date, rename a series, or choose one of two possible subjects for the author.
_SOLAR=re.compile(r"立春|雨水|惊蛰|春分|清明|谷雨|立夏|小满|芒种|夏至|小暑|大暑|立秋|处暑|白露|秋分|寒露|霜降|立冬|小雪|大雪|冬至|小寒|大寒")
_MONTH_NAME=re.compile(r"(?<![一二三四五六七八九十0-9])([一二三四五六七八九]|十[一二]?|1[0-2]|0?[1-9])月")
_MONTHS=("一","二","三","四","五","六","七","八","九","十","十一","十二")


def alternate_terms(fields):
    """Require one term in the event name and specific context in the brief."""
    named=set(_SOLAR.findall(fields.get("name","")))
    text=fields.get("detail","")
    if len(named)!=1 or "节气" not in text or not named.intersection(_SOLAR.findall(text)):
        return ()
    return tuple(dict.fromkeys(m[0] for m in _SOLAR.finditer(text)
                              if m[0] not in named and re.match(
                                  r"[”」】]?(?:时节|节气|的节气|主题|蕴含|感悟|的智慧)",text[m.end():])))


def topic_checks(fields):
    result=[]
    others=alternate_terms(fields)
    if others:
        primary=_SOLAR.search(fields["name"])[0]
        result.append(f"标题写到{primary}，活动内容还出现{'、'.join(others)}。请核实节气主题及是否混入旧稿。")
    months=set(int(m) if m.isdigit() else _MONTHS.index(m)+1
               for m in _MONTH_NAME.findall(fields.get('name','')))
    actual={int(m) for m in re.findall(r"(?<!\d)(1[0-2]|0?[1-9])\s*月\s*\d{1,2}\s*[日号]",fields.get("date",""))}
    if len(months)==len(actual)==1 and months!=actual:
        result.append(f"活动名含{next(iter(months))}月，活动时间写的是{next(iter(actual))}月。可能是系列名，请核对日期。")
    return result
