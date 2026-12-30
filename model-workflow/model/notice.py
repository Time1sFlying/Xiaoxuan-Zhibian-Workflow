"""Recognise explicit headings in line-broken campus notices, without guessing from prose.

The established plan parser still owns ordinary single-line fields. This module
only contributes labelled, contiguous source spans. Never infer a year from
publication, choose one of several sessions, or infer a signup link from a heading.
"""
from dataclasses import dataclass, field
import re

from . import plan_review, plan_pages


NAMES = {"date":"时间", "place":"地点", "audience":"对象", "deadline":"报名截止",
         "account":"主办单位", "name":"活动名称", "signup":"报名方式", "detail":"活动内容"}
_EVENT=r"(?:活动|晚宴|讲座|课程|沙龙|报告|比赛|考试|演出|展览|放映|上课|见面会|分享会|工作坊|讲堂|培训|领取|观影|招新|排练)?"
_PREFIX=r"(?:[-*#●◆▪•｜|]+\s*)?"
_EN=r"(?:\s*(?:[/／|｜·]\s*)?(?:time|date|when|where|place|location|venue|organizer|audience|registration|register|sign[\s-]?up|eligibility|participants|deadline|join us)(?:\s*(?:and|&|/|\+)\s*(?:date|time|place|venue|location|deadline))?)?"
_KEYS={
    "pair":_EVENT+r"(?:日期|时间)(?:和|及|[&＆/、与+])?地点",
    "date":_EVENT+r"(?:时间|日期)",
    "place":_EVENT+r"(?:地点|场地|地址)",
    "deadline":r"报名截止(?:时间|日期)?",
    "account":r"(?:校内)?主办(?:单位|方)?",
    "name":r"活动(?:名称|主题)",
    "audience":r"(?:活动|面向|适用|参加|参与|招募|报名)?对象",
    "signup":_EVENT+r"(?:报名方式|报名入口|参与方式|报名通道)",
}
# Numbering in copied plans belongs to the label, never to the value.
_NUMBER=re.compile(r"^(?:[一二三四五六七八九十]{1,3}[、.．]|[（(](?:\d{1,2}|[一二三四五六七八九十]{1,3})[）)]|\d{1,2}[、.．）)]|[①-⑳])\s*")
_BOX=re.compile(r"^(?:【([^】]{1,30})】|\[([^\]]{1,30})\])\s*[：:]?\s*(.*)$")
_COLUMN=re.compile(r"^(?:序号|场次|日期|活动形式|主要内容|共读图书|书目|阅读材料|分享嘉宾|负责人|备注|参加人员|主持人|主讲人|活动内容|活动安排|参加对象|活动要求|具体安排|地点|时间|人数|报名时间|分工|姓名|数量|费用|活动项目|流程|活动流程|预算|经费|联系方式|项目名称|课程内容|注意事项|附[表录件]\d*)[：:]?$")
# Strip horizontal spaces in the heading only. Values are never translated.
_LABELS={k:re.compile(s,re.I) for k,s in _KEYS.items()}
_ENGLISH=re.compile(_EN,re.I)
_DATE=re.compile(r"^(?:自|于|暂定|[（(])?(?:(?:周|星期)[一二三四五六日天]|本周|下周|[今明后]天|本月|"
                 r"(?:20\d{2}\s*(?:[年./-])\s*)?\d{1,2}\s*(?:月|[./-])\s*\d{1,2}|"
                 r"(?:上午|下午|中午|晚上|晚|早)?\s*\d{1,2}\s*[:：点时])")
_MONTH_DAY=re.compile(r"\d{1,2}\s*月\s*\d{1,2}")
_ROOM=re.compile(r"厅|校区|校门|樓|楼|室|院|教室|中心|馆|共享空间|书房|空间|会场|操场|体育场|剧场|广场|球场|"
                 r"站|校舍|大厦|食堂|餐厅|厨房|天幕|咖啡|工作坊|场馆|门口|报告厅|实验台|公园|教堂|车库|长廊|连廊|剧院|"
                 r"法庭|社区|街道|路口|系办|教[一二三四五六七八九十]\s*\d{2,4}|礼堂|书屋|书店|书吧|活动区|草地|草坪|湖畔|广场|公寓|操坪|营地|线上|线下|[东南西北]门|会议室|[A-Za-z]-?\d{2,4}")
_PRIVATE=re.compile(r"@|https?://|[<>]|联络信息略|联系与人员安排略|内部|联系|学号|手机|身份证|[群微]信号|QQ群|(?:\d[ \-]*){7,}")
_DOUBT=re.compile(r"待定|另行|拟定|待通知|待确认|暂定|可能调整|备选|原定|调整为|原计划|待核|视天气|待公布|如有变动")
_STOP=re.compile(r"(?:如下|包括|为|详见|下方|附后)[。！]?$|^[。！：:，；]|[。！？]$")
_LOCATION_TAIL=re.compile(r"^[（(].{1,42}(?:集合|入口|集散|门口|签到|楼|室|校区|地铁|报到|出发).{0,16}[）)]$")
_STAFF=re.compile("工作人员|职员|内部|场务|负责人|志愿者集合|布置场地|化妆|排练安排|筹备|彩排|后勤")
_END=re.compile(r"^[一二三四五六七八九十]+、|^第[一二三四五六七八九十\d]+(?:场|站|阶段|期|轮|组|讲)")
_PAIR_HINT="有多组时间、地点或分场安排。请对照同一场次核对，避免把几场拼在一起。"
BLANK_SIGNUP="材料写了报名方式，但没读到明确入口。请核对二维码或补充文字。"


@dataclass
class Scan:
    fields:list=field(default_factory=list)
    skip:set=field(default_factory=set)
    blocked:set=field(default_factory=set)
    notes:list=field(default_factory=list)
    signup_heading:bool=False

    def add(self,key,value,start,end):
        self.fields.append((key,value,start,end))

    def hold(self,*keys):
        self.blocked.update(keys)
        if _PAIR_HINT not in self.notes:
            self.notes.append(_PAIR_HINT)


def heading(text):
    """Return (meaning, inline value) for a whole heading, including bilingual labels."""
    text=re.sub("^"+_PREFIX,"",text.strip(),count=1).strip()
    marker=_NUMBER.match(text) or re.match(r"^0[1-9](?=(?:活动|报名|参加|参与|主办)(?:时间|日期|地点|对象|地址|单位|方式|截止))",text)
    if marker:
        text=text[marker.end():]
    bracket=_BOX.fullmatch(text)
    if bracket:
        text=(bracket[1] or bracket[2])+"："+bracket[3]
    section=bool(marker or bracket)
    # Preserve punctuation in the value, e.g. a time with two colons.
    part,_,value=re.split(r"([：:])",text,maxsplit=1) if re.search(r"[：:]",text) else (text,"","")
    if len(part)>65:
        return None
    part=part.strip(" #*|｜")
    # "时间：Time" is a bilingual label, never an actual start time.
    if value.strip() and _ENGLISH.fullmatch(value.strip()):
        value=""
    # A slash can be inside the Chinese heading or before the English label.
    marker=re.search(r"[a-zA-Z]",part)
    if marker:
        if not _ENGLISH.fullmatch(part[marker.start():]):
            return None
        part=part[:marker.start()].rstrip(" /／|｜·")
    compact=re.sub(r"\s+","",part)
    for key,rx in _LABELS.items():
        if rx.fullmatch(compact):
            # A section called 活动主题 can be an advertising slogan alongside
            # an independent 活动名称. It must not overwrite the actual title.
            if section and compact=="活动主题":
                return "topic",value.strip()
            return key,value.strip()
    return None


def is_column(text):
    return bool(_COLUMN.fullmatch(text))


_INDIRECT=re.compile(
    r"^[^，。；\n]{0,36}(?:通知|公告|海报|另告|告知|公布|发布|安排|消息)(?:为准|为主|确定|决定)?[！!。，；]*$")


def indirect(value):
    """An instruction to watch for a message is neither a date nor a venue."""
    text=re.sub(r"\s+","",value)
    return bool(_INDIRECT.fullmatch(text) and not re.search(
        r"\d{1,2}月|\d日|[0-9][：:]|[一二三四五六日天]晚|(?:周|星期)[一二三四五六日天]|"
        r"[上下]午|[一二三四五六七八九十\d]点|[校学]区|校门|教室|体育馆|活动室|广场",text))


def _fits(key,text):
    if (not 1<len(text)<=100 or _PRIVATE.search(text) or _DOUBT.search(text)
            or _STOP.search(text) or _STAFF.search(text) or _END.search(text)
            or heading(text) or re.match(r"^(?:备注|要求|温馨提示|工作人员|注意事项|提示|嘉宾|名额|主讲人)",text)):
        return False
    if key=="date" and re.fullmatch(r"20\d\d年\d{1,2}月至\d{1,2}月每周[一二三四五六日天](?:、周?[一二三四五六日天])+\d{1,2}[:：]\d{2}",text):
        return True
    if key in ("date","deadline"):
        if key=="date" and re.fullmatch(r"即日起(?:至|到)(?:20\d\d年)?\d{1,2}月\d{1,2}[日号](?:\s*\d{1,2}[:：]\d\d)?",text):
            return True
        return bool(_DATE.match(text) and not re.search(r"报名|签到表|开始报名|复赛|参加者|报名截止|时间待|此前|日[，,].{0,12}(?:主办|协会|大学|学院)",text))
    if key=="place":
        return bool(len(text)<=65 and not _DATE.match(text) and _ROOM.search(text) and not re.search(r"邀请|欢迎|请于|申请|名额|介绍|推荐|主办|报名|活动内容|：",text))
    if key=="name":
        return (3<=len(text)<=60 and not is_column(text)
                and not re.search(r"[:：]|^第[一二三四五六七八九十\d]+[章场期]|^[（(]?[一二三四五六七八九十\d]+[、.．)）]",text)
                and not _DATE.match(text))
    if key=="account":
        return bool(len(text)<=60 and re.search(r"(?:大学|学园|学院|协会|社团|俱乐部|学会|书院|团委|团总支|委员会|社|队|组|中心|学生会|咖啡吧|图书馆)$",text))
    if key=="audience":
        if plan_review.DEPARTMENTS.fullmatch(text):
            return True
        return len(text)<=55 and bool(re.search("学生|同学|教师|校友|教职工|师生|社员|会员|居民|全校|本科生|研究生|新生|全体成员|团员",text))
    return False


# Word tables and copied web pages sometimes collapse two headings into
# one physical line. Never include the second field in the date.
_INLINE=re.compile(r"(.{2,80}?)\s*[；;，,]?\s*(?:活动|讲座|比赛|课程|演出)?(?:地点|场地|地址)\s*[:：]\s*(.{0,80})$")
_SIGN_ACTION=re.compile(r"问卷|填(?:写(?:表格|表单|附件|报名|申请)|表)|扫(?:描|码)|报名系统|报名表|登记|预约|无需报名|直接(?:参加|到场)|加入活动群|接龙")


_SCAN_TASK=re.compile(
    r"(?:扫码|扫描|二维码).{0,18}(?:可听|收听|听取|播放|留言|试听|投票|参观|参阅|欣赏|领券|换购|查成绩|查看|下载|支付|缴费|签到|签退|盖章|领取|兑奖)|"
    r"提前生成.{0,24}二维码|放置.{0,12}留言板")
_REGISTER=re.compile(r"登记|填写.{0,12}(?:问卷|表格|表单)|报名|预约|预订|申请参加|提交申请|接龙")


def _other_scan(value):
    return bool(_SCAN_TASK.search(value) and not _REGISTER.search(value))


def scan(lines,ordinary):
    """ordinary matches the plan parser's explicit label:value lines."""
    result=Scan()
    rows=[(n,s.strip()) for n,s in enumerate(lines) if s.strip()]
    if plan_review.parts(lines):
        result.blocked.update(NAMES)
        result.notes.append(plan_review.MULTI)
    else:
        plan_review.registration(rows,result)
    # A flattened schedule can be followed by a detailed description of
    # just one session. Don't silently adopt that session for the whole event.
    for j,(_,cell) in enumerate(rows):
        if cell not in ("场次","期次"):
            continue
        following=[s for _,s in rows[j+1:j+65]]
        if (any(heading(s)==("date","") for s in following[:4])
                and len({s for s in following if re.fullmatch(r"第[一二三四五六七八九十\d]+[场期]",s)})>=2):
            result.hold("date","place")
            break
    for j,(n,line) in enumerate(rows):
        if len(line)>230:
            continue
        found=heading(line)
        if not found:
            continue
        key,value=found
        if key=="account" and value and j+1<len(rows) and rows[j+1][0]<=n+2:
            another=rows[j+1][1]
            if (re.fullmatch(r"[\u4e00-\u9fff]{3,36}(?:学院|委员会|教务处|工作部|协会|研究院|学生会|团委|宣传部|中心|处)",another)
                    and not re.match(r"承办|协办|主办|指导|工作安排|负责|活动|面向|由|联系",another)):
                result.blocked.add("account")
                result.notes.append(plan_pages.HOSTS)
        if key=="topic":
            continue
        if key=="date" and value and (pair:=_INLINE.fullmatch(value)):
            result.skip.add(n)
            time,venue=pair.groups()
            if (_fits("date",time) and _fits("place",venue) and not _INLINE.fullmatch(venue)
                    and not re.search(r"(?:报名|时间|对象|单位|截止|活动内容)[:：]",venue)
                    and not re.search("报名|截止",time)):
                result.add("date",time,n,n)
                result.add("place",venue,n,n)
            else:
                result.hold("date","place")
            continue
        if key=="signup":
            # An activity QR can open the work itself. Never make it a
            # registration link just because a heading says 参与方式.
            if _other_scan(value):
                result.skip.add(n)
                continue
            if (re.search("联络信息略|联系与人员安排略|联系方式已隐去",value)
                    or plan_pages._ENDPOINT.search(value)):
                result.skip.add(n)
                result.blocked.add("signup")
                result.notes.append(plan_review.REMOVED)
                continue
            if not value:
                result.skip.add(n)
                result.signup_heading=True
                if j+1<len(rows) and rows[j+1][0]<=n+2:
                    pos,v=rows[j+1]
                    if (5<=len(v)<=88 and not heading(v) and _SIGN_ACTION.search(v)
                            and not _other_scan(v) and (pos==n+1 or _REGISTER.search(v))
                            and not (_PRIVATE.search(v) or _STAFF.search(v) or _DOUBT.search(v)
                                     or plan_pages._ENDPOINT.search(v))
                            and not re.search(r"[:：，,、；;]$|(?:方法|方式)[一二]|【|[0-9]、|截止|待补|届时|多种|任选|以下",v)):
                        result.add(key,v,n,pos)
            elif not ordinary.match(lines[n]):
                result.signup_heading=True
                if (len(value)<=100 and not _PRIVATE.search(value) and not _STAFF.search(value)
                        and not _DOUBT.search(value) and re.search("申请|报名|填写|提交|扫码|预约|登记",value)):
                    result.add(key,value,n,n)
            continue
        base=ordinary.match(lines[n])
        if base and not value:
            result.skip.add(n)
        # Contiguous source lines only, allowing a single blank line between blocks.
        near=[]
        for idx,s in rows[j+1:j+5]:
            if idx-(near[-1][0] if near else n)>2:
                break
            near.append((idx,s))
        if value:
            near.insert(0,(n,value))
        if not near:
            continue
        m,v=near[0]
        # A line immediately qualifying a date is part of its status, even
        # when the ordinary parser would take the complete first line.
        qualifier=near[1][1] if len(near)>1 and re.match(r"^[（(注※*]",near[1][1]) else ""
        if not value and heading(v):
            # Do not associate a blank field with a neighbouring label.
            continue
        if key in ("date","place","deadline","pair") and (_DOUBT.search(v) or _DOUBT.search(qualifier) or indirect(v)):
            for field_name in (("date","place") if key=="pair" else (key,)):
                result.blocked.add(field_name)
                result.notes.append(NAMES[field_name]+"有待定或调整的说法，请对照原文核对。")
            continue
        if base and base[2].strip() and value:
            continue
        if key=="pair":
            if heading(v):
                continue
            if len(near)>=2 and _fits("date",v) and _fits("place",near[1][1]):
                result.add("date",v,n,m)
                result.add("place",near[1][1],n,near[1][0])
                if len(near)>2 and (_fits("date",near[2][1]) or _fits("place",near[2][1])):
                    result.hold("date","place")
            else:
                if len(near)>=2 and _fits("date",near[1][1]):
                    result.hold("date","place")
            continue
        if not _fits(key,v):
            continue
        if key=="date" and re.search(r"[:：]\d{2}\s*[—\-至~～]$",v):
            result.hold(key)
            continue
        if key in ("date","deadline") and (len(_MONTH_DAY.findall(v))>1 and re.search(r"[、；，]|\s+\d+月",v)
                                            or len(near)>1 and _fits("date",near[1][1])):
            result.hold(key)
            continue
        if key=="place" and len(near)>1:
            tail=near[1][1]
            if (_LOCATION_TAIL.fullmatch(tail) or (
                    re.search(r"(?:图书馆|基础馆|教学楼|活动中心|学院大楼)$",v)
                    and re.fullmatch(r"[\u4e00-\u9fffA-Za-z]{2,15}(?:厅|报告厅|会议室)",tail)
                    and not re.search(r"校区|教学楼|中心|另|分会场|馆|备选",tail)
                    and not _DOUBT.search(tail))) and not _PRIVATE.search(tail):
                v+=tail
                m=near[1][0]
            elif _fits("place",tail):
                result.hold("place")
                continue
        result.add(key,v,n,m)
    return result


def _pairs(intake,locations):
    """Offer adjacent labels together, never zip two columns or bridge intervening text."""
    if (len(intake["sources"])!=1 or not {"date","place"}<=set(intake["conflicts"])
            or set(intake["held"]) & {"date","place"} or len(locations)>24):
        return []
    if any(len(refs)!=1 for key in ("date","place") for refs in intake["evidence"][key].values()):
        return []
    times=[r for r in locations if r["field"]=="date"]
    rooms=[r for r in locations if r["field"]=="place"]
    if not 2<=len(times)==len(rooms)<=8:
        return []
    pairs=[]
    for a,b in zip(times,rooms):
        if (b["line"]!=a["end"]+1 or a.get("left") is None or b.get("left") is None
                or pairs and a["line"]<=pairs[-1]["place"]["end"]):
            return []
        pairs.append(dict(date=a,place=b))
    return pairs


def proof(intake,fields):
    """Line locations for the intake form only. Do not attach the uploaded document."""
    locations=[]
    sources={s["source"]:s["text"].splitlines() for s in intake["sources"]}
    for key,label in NAMES.items():
        for value,refs in intake["evidence"].get(key,{}).items():
            if not refs:
                continue
            ref=refs[0]
            end=ref.get("end_line",ref["line"])
            original="\n".join(sources[ref["source"]][ref["line"]-1:end])
            # JS counts UTF-16 code units. Store only offsets, never extra copies of the source.
            start=original.rfind(value)
            stop=start+len(value)
            if start<0 and ref.get("heading"):
                reduced=original.partition("\n")[2]
                if value=="".join(x.strip() for x in reduced.splitlines()):
                    start=len(original)-len(reduced)
                    stop=len(original)
            mark={}
            if start>=0:
                mark=dict(left=len(original[:start].encode("utf-16-le"))//2,
                          right=len(original[:stop].encode("utf-16-le"))//2)
            if ref.get("partial"):
                mark["partial"]=True
            locations.append(dict(field=key,label=label,line=ref["line"],end=end,**mark,
                used=fields.get(key)==value,conflict=key in intake["conflicts"] or key in intake["held"]))
    locations.sort(key=lambda x:(not x["conflict"],x["line"],x["end"]))
    return dict(locations=locations[:24],omitted=max(0,len(locations)-24),pairs=_pairs(intake,locations))


def reminders(intake,fields):
    """Review guidance stays local even if an API extracted other fields."""
    alerts=[s for s in intake["warnings"] if s in plan_review.REVIEW]
    if plan_review.MULTI in alerts:
        return alerts
    if intake["held"]:
        alerts.extend(s for s in intake["warnings"] if s.startswith("有多组") or "有待定或调整" in s)
    if intake["signup_heading"] and not fields.get("signup"):
        alerts.append(BLANK_SIGNUP)
    ambiguous=set(intake["conflicts"]) & set(NAMES)
    if plan_review.END_MISMATCH in alerts:
        ambiguous.discard("date")
    if ambiguous:
        alerts.append("、".join(label for key,label in NAMES.items() if key in ambiguous)+"有多种写法，提取时已留空，请核实。")
    if any(r.get("heading") for options in intake["evidence"].values() for refs in options.values() for r in refs):
        if fields.get("date") and not re.search(r"20\d\d",fields["date"]):
            alerts.append("活动时间未标年份，请先核对年份和星期。")
    return alerts
