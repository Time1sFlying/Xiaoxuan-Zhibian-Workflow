"""Recognise explicit headings in line-broken campus notices, without guessing from prose.

The established plan parser still owns ordinary single-line fields. This module
only contributes labelled, contiguous source spans. Never infer a year from
publication, choose one of several sessions, or infer a signup link from a heading.
"""
from dataclasses import dataclass, field
import re


NAMES = {"date":"时间", "place":"地点", "audience":"对象", "deadline":"报名截止",
         "account":"主办单位", "name":"活动名称", "signup":"报名方式", "detail":"活动内容"}
_EVENT=r"(?:活动|晚宴|讲座|课程|沙龙|报告|比赛|演出|展览|放映|上课|见面会|分享会|工作坊|讲堂|培训|领取|观影|招新|排练)?"
_PREFIX=r"(?:[-*#●◆▪•｜|]+\s*)?"
_EN=r"(?:\s*(?:[/／|｜·]\s*)?(?:time|date|when|where|place|location|venue|organizer|audience|registration|register|sign[\s-]?up|eligibility|participants|deadline|join us)(?:\s*(?:and|&|/|\+)\s*(?:date|time|place|venue|location|deadline))?)?"
_KEYS={
    "pair":_EVENT+r"(?:日期|时间)(?:和|及|[&＆/、与+])?地点",
    "date":_EVENT+r"(?:时间|日期)",
    "place":_EVENT+r"(?:地点|场地|地址)",
    "deadline":r"报名截止(?:时间|日期)?",
    "account":r"(?:校内)?主办(?:单位|方)",
    "name":r"活动(?:名称|主题)",
    "audience":r"(?:活动|面向|适用|参加|参与|招募|报名)?对象",
    "signup":_EVENT+r"(?:报名方式|报名入口|参与方式|报名通道)",
}
# Strip horizontal spaces in the heading only. Values are never translated.
_LABELS={k:re.compile(s,re.I) for k,s in _KEYS.items()}
_ENGLISH=re.compile(_EN,re.I)
_DATE=re.compile(r"^(?:自|于|暂定|[（(])?(?:(?:周|星期)[一二三四五六日天]|本周|下周|[今明后]天|本月|"
                 r"(?:20\d{2}\s*(?:[年./-])\s*)?\d{1,2}\s*(?:月|[./-])\s*\d{1,2}|"
                 r"(?:上午|下午|中午|晚上|晚|早)?\s*\d{1,2}\s*[:：点时])")
_MONTH_DAY=re.compile(r"\d{1,2}\s*月\s*\d{1,2}")
_ROOM=re.compile(r"厅|校区|校门|樓|楼|室|院|教室|中心|馆|共享空间|书房|空间|会场|操场|体育场|剧场|广场|球场|"
                 r"站|校舍|大厦|食堂|餐厅|厨房|天幕|咖啡|工作坊|场馆|门口|报告厅|实验台|公园|教堂|车库|长廊|连廊|剧院|"
                 r"礼堂|书屋|书店|书吧|活动区|草地|草坪|湖畔|广场|公寓|操坪|营地|线上|线下|[东南西北]门|会议室|[A-Za-z]-?\d{2,4}")
_PRIVATE=re.compile(r"@|https?://|[<>]|内部|联系|学号|手机|身份证|[群微]信号|QQ群|(?:\d[ \-]*){7,}")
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
            return key,value.strip()
    return None


def _fits(key,text):
    if (not 1<len(text)<=100 or _PRIVATE.search(text) or _DOUBT.search(text)
            or _STOP.search(text) or _STAFF.search(text) or _END.search(text)
            or heading(text) or re.match(r"^(?:备注|要求|温馨提示|工作人员|注意事项|提示|嘉宾|名额|主讲人)",text)):
        return False
    if key in ("date","deadline"):
        return bool(_DATE.match(text) and not re.search(r"报名|签到表|开始报名|复赛|参加者|报名截止|时间待|此前|日[，,].{0,12}(?:主办|协会|大学|学院)",text))
    if key=="place":
        return bool(len(text)<=65 and not _DATE.match(text) and _ROOM.search(text) and not re.search(r"邀请|欢迎|请于|申请|名额|介绍|推荐|主办|报名|活动内容|：",text))
    if key=="name":
        return 3<=len(text)<=60 and not re.search(r"[:：]",text) and not _DATE.match(text)
    if key=="account":
        return bool(len(text)<=60 and re.search(r"(?:大学|学园|学院|协会|社团|俱乐部|学会|书院|团委|社|队|组|中心|学生会)$",text))
    if key=="audience":
        return len(text)<=55 and bool(re.search("学生|同学|教师|校友|教职工|师生|社员|会员|居民|全校|本科生|研究生|新生",text))
    return False


def scan(lines,ordinary):
    """ordinary matches the plan parser's explicit label:value lines."""
    result=Scan()
    rows=[(n,s.strip()) for n,s in enumerate(lines) if s.strip()]
    for j,(n,line) in enumerate(rows):
        if len(line)>230:
            continue
        found=heading(line)
        if not found:
            continue
        key,value=found
        if key=="signup":
            if not value:
                result.skip.add(n)
                result.signup_heading=True
            continue
        base=ordinary.match(lines[n])
        if base and base[2].strip() and value:
            continue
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
        if key in ("date","place","deadline") and _DOUBT.search(v):
            result.blocked.add(key)
            result.notes.append(NAMES[key]+"有待定或调整的说法，请对照原文核对。")
            continue
        if not _fits(key,v):
            continue
        if key in ("date","deadline") and (len(_MONTH_DAY.findall(v))>1 and re.search(r"[、；，]|\s+\d+月",v)
                                            or len(near)>1 and _fits("date",near[1][1])):
            result.hold(key)
            continue
        if key=="place" and len(near)>1:
            tail=near[1][1]
            if _LOCATION_TAIL.fullmatch(tail) and not _PRIVATE.search(tail):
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
            locations.append(dict(field=key,label=label,line=ref["line"],end=end,**mark,
                used=fields.get(key)==value,conflict=key in intake["conflicts"] or key in intake["held"]))
    locations.sort(key=lambda x:(not x["conflict"],x["line"],x["end"]))
    return dict(locations=locations[:24],omitted=max(0,len(locations)-24),pairs=_pairs(intake,locations))


def reminders(intake,fields):
    """Review guidance stays local even if an API extracted other fields."""
    alerts=[]
    if intake["held"]:
        alerts.extend(s for s in intake["warnings"] if s.startswith("有多组") or "有待定或调整" in s)
    if intake["signup_heading"] and not fields.get("signup"):
        alerts.append(BLANK_SIGNUP)
    ambiguous=set(intake["conflicts"]) & set(NAMES)
    if ambiguous:
        alerts.append("、".join(label for key,label in NAMES.items() if key in ambiguous)+"有多种写法，提取时已留空，请核实。")
    if any(r.get("heading") for options in intake["evidence"].values() for refs in options.values() for r in refs):
        if fields.get("date") and not re.search(r"20\d\d",fields["date"]):
            alerts.append("活动时间未标年份，请先核对年份和星期。")
    return alerts
