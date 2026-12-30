"""Local evidence from cover pages and programme tables.

Use a contiguous passage, never the school name or a row in an unrelated
column. The user still confirms facts in the source reader.
"""
import re

from . import plan_sections


SUGGESTION="活动名取自带单位抬头的封面。请对照标题和副标题，主题口号可能与名称不同。"
PASSAGE="已定位原文中的参与内容。请核对具体日期、报名办法和文末的参与条件。"
UNCLEAR="表格里只找到组织分工或不完整的片段，活动内容已留空。请补一件参与者会做的事。"
_UNIT=re.compile(r"(?:[\u4e00-\u9fff·]{2,38}(?:大学|学院|书院|学园|学校|学部|系|协会|联合会|工作室|学生会|委员会|团委|社团|中心|俱乐部|学会))")
_MARKER=re.compile(r"策划[书案]$")
_TITLE_END=re.compile(r"(?:活动|比赛|大赛|挑战赛|报告会|表彰会|讲座|市集|沙龙|晚会|训练营|演出|分享会|工作坊|主题班会|节|竞赛|交流会|展览|展|赛|征集|征稿|招新)$")
_BAD_TITLE=re.compile(r"^[一二三四五六七八九十\d]+[.、]|[：:；;。<>\[\]【】#/@]|"
                      r"\d{6}|内部|保密|联系|手机|筹备|策划[书案]|活动方案|活动计划|申请表|附件|待定|"
                      r"未定|初稿|待审|草[稿案]|修订|主办|承办|负责人|[0-9]{1,2}月[0-9]{1,2}日|^关于")
_LABEL=re.compile(r"^(?:[一二三四五六七八九十\d]+[、.．]\s*)?(?:活动)?名称\s*[：:]?")
_BAD_RE=re.compile(r"[私人内]部|[<>@]|https?://|www\.|联系人|电话|手机|QQ|微信群|微信号|联络|[略隐]去|"
                   r"负责人|预算|物资清单|经费|报销|学号|身份证|[【\[（(].{0,9}(?:略|脱敏|已删|已隐)|(?:\d[\s-]*){7,}",re.I)


def cover(lines):
    """Accept one unambiguous, short title immediately before 策划书."""
    head=[]
    for n,s in enumerate(lines):
        if s.strip():
            head.append((n,s.strip()))
        if len(head)==9:
            break
    units=0
    while units<len(head) and units<3 and _UNIT.fullmatch(re.sub(r"\s+","",head[units][1])):
        units+=1
    if not units or units>=len(head):
        return None
    if any(_LABEL.match(t.strip()) for t in lines):
        return None
    top=head[units][0]
    if top>10:
        return None
    title=""
    for n,s in head[units:units+5]:
        if n-top>7 or len(title+s)>68 or _BAD_RE.search(s):
            return None
        title+=s
        if not _MARKER.search(re.sub(r"\s+","",title)):
            continue
        title=re.sub(r"策\s*划\s*[书案]$","",title).strip().rstrip("—")
        if (not 4<=len(title)<=55 or _BAD_TITLE.search(title)
                or not re.search(r"[\u4e00-\u9fffA-Za-z]",title)
                or _UNIT.fullmatch(title) or title.count("“")!=title.count("”")
                or title.count("《")!=title.count("》") or title.count("“")>1
                or not (re.fullmatch(r"[“《].{3,45}[”》]",title) or _TITLE_END.search(title))
                or re.fullmatch(r"(?:学院|学生|线上|线下|主题|社团|学校|大学生)?(?:主题)?活动",title)):
            return None
        return title,top,n
    return None


_TITLE=r"(?:[一二三四五六七八九十\d]+[、.．]\s*|[（(][一二三四五六七八九十\d]+[）)]\s*)?"
_HEADER=re.compile(r"^"+_TITLE+r"(活动简介|讲座内容|讲座简介|活动概述|活动介绍|游戏规则|比赛内容|活动内容[和及与]要求|"
                   r"活动要求|活动形式|活动参与要求|主要内容|活动环节|活动流程|现场流程)\s*(?:[：:]\s*(.*))?$")
_NEXT=re.compile(r"^(?:[一二三四五六七八九十]+[、.．]|(?:主办|承办|附录|附件|备注|活动单位|活动背景|活动时间|"
                 r"活动地点|活动对象|活动名称|活动目的|报名方式|活动后期|后期工作|注意事项|活动安排|前期准备|联系人|活动结束后)\s*(?:[：:]|$))")
_DO=re.compile(r"领取|观看|放映|解读|参赛|参加|参与|答题|上台|挑战|演奏|试唱|创作|剪纸|剪窗花|猜[数词]|"
               r"讲解|习作|制作|编织|拍摄|编写|投稿|阅读|推荐|借阅|交换|摆摊|摊主|讲授|演示|"
               r"演讲|报名|报名者|实操|设计|创意|作品|选手|征集|志愿服务|志愿者[将需]|手绘|招募|剪辑|献唱|表演|体验")
_ADMIN=re.compile(r"排班|部门成员|组织组|[各有]关部门|各部门|各组任务|办公室|纪检部|工作人员|宣传部|前期准备|"
                  r"设立安全监督小组|提前对活动区域|筹备组|排除安全隐患|召开.{0,6}会议|活动审批|策划书|制作海报|撰写|收集活动信息|总结材料|汇总|搬运|会场布置|清理场地|拍照记录|布置场地|工作安排")
_DANGER=re.compile(r"拟定|暂定|待确认|另行通知|若有变动|改期|已取消")
_LIVE=re.compile(r"^(?:[（(][一二三四五六七八九十\d]+[）)]|[一二三四五六七八九十]+[、.．])?(?:活动流程|现场环节|活动当天|中期活动|现场流程)[：:]?$")
_CELL=re.compile(r"^(?:\d{1,2}[月.．]\d{1,2}[日号]?|时间|具体流程|流程|活动前期|活动后期|[—-])$")


def _clean(t):
    return bool(t and not (_BAD_RE.search(t) or _ADMIN.search(t) or _DANGER.search(t)
                           or plan_sections.PRIVATE.search(t) or plan_sections.CHORES.search(t)))


def _is_staff(text):
    return bool(re.search(r"(?:活动前期|具体流程|部门成员|各部门|各组任务|举办部门会议|组织组|前期安排|"
                          r"提前到达会场|工作总结|活动审批|宣传部|布置场地)",re.sub(r"\s+","",text)))


def _clip(s):
    # A table cell may combine a reader instruction and a staff task.
    # Keep a complete first clause only when the following clause is clearly administrative.
    a=re.match(r"^([^；;]+)[；;](?:部门成员|有关部门|工作人员|宣传部|组织组)",s)
    return a[1] if a else s


def _passages(lines):
    normalized=[re.sub(r"\s+","",t) if _LIVE.fullmatch(re.sub(r"\s+","",t)) else t for t in lines]
    visible={n-1:lines[n-1].strip() for n,_ in plan_sections.visible_rows(normalized)}
    for start,heading in visible.items():
        m=_HEADER.fullmatch(heading)
        live=bool(_LIVE.fullmatch(re.sub(r"\s+","",heading)))
        if not (m or live):
            continue
        # A plain numbered list can comprise one public section. Its source
        # range stops at an unrelated field, a private row or a new section.
        body=[]
        first=start
        end=start
        # Empty paragraphs inserted by Word/PDF conversion are spacing,
        # not additional plan steps. Preserve the real line numbers.
        remaining=22 if live else 12
        for n in range(start,len(lines)):
            if not lines[n].strip():
                continue
            if remaining<=0:
                break
            remaining-=1
            if n not in visible:
                if live and not body:
                    continue
                break
            raw=(m[2] if m else "") if n==start else visible[n]
            row=(raw or "").strip()
            if not row:
                continue
            compact=re.sub(r"\s+","",row)
            if _NEXT.match(row) or _HEADER.fullmatch(row) or compact in ("活动后期","后期总结"):
                break
            if live and _CELL.fullmatch(compact):
                if body:
                    break
                continue
            line=_clip(row) if live else row
            if not _clean(line) or len(line)>750:
                if live and not body:
                    continue
                break
            if live and (not _DO.search(line) or not (re.search(
                    r"同学|参与者|参加者|参赛者|选手|玩家|讲解|摊主|可进行|活动期间|交流环节|讲座|讲授|演讲|代表上台",line)
                    or (body and re.match("^(?:把|请将|然后|再将|最后|接着|随后)",line)))):
                if body:
                    break
                continue
            if not body:
                first=n
            body.append(line)
            end=n
        # An introductory paragraph may contain a marketing slogan or
        # a conflicting venue. Prefer the intact rules below it.
        if len(body)>1 and re.match("^(?:游戏|活动|核心)规则",body[1]) and re.match("^为",body[0]):
            first=next(i for i in range(first+1,end+1) if visible.get(i)==body[1])
            body=body[1:]
        text="\n".join(body)
        if not 9<=len(text)<=1600 or not _DO.search(text):
            continue
        if live and not any(len(t)>=12 and not re.search("活动开始前|集合点到|开始签到",t) for t in body):
            continue
        # Preface-only material is not a public programme description.
        if not live and re.match(r"^为(?:了|丰富|推动|响应|弘扬|深入|提升)",text) and not re.search(
                r"作品要求|玩法|规则|每[人位组]|参与者|选手|同学们|（一）|1[、.．]",text):
            continue
        if not live and len(body)==1 and re.fullmatch(r"(?:[（(]?\d[)）.、]?\s*)?[^。；]{0,10}",text):
            continue
        yield (first,"detail",text,end),live


_FLOW_ITEM=re.compile(r"^"+_TITLE+r"(?:活动|项目)\s*[一二三四五六七八九十\d]{1,3}\s*[：:]",re.M)
_APPLICATION_DATA=re.compile(r"联系方式|联络方式|手机|电话|个人信息|身份证|姓名|学号|群号|私聊|保密|隐私|微信|邮箱|QQ|(?:\d[ \-]*){7,}",re.I)
_VISITOR_RULE=re.compile(r"^(?:游戏|活动|参与)规则\s*[：:]\s*([^。；;！？\n]{10,140}(?:[。！？]|(?=[；;])))")


def passage(lines,details):
    """Use a single explicit public section for sparse forms and flattened tables."""
    if len(details)>1:
        return
    original=details[0][2] if details else ""
    # A single outing may number its steps as 活动一、活动二. A long first
    # step asking for personal data must not become the public description.
    if _APPLICATION_DATA.search(original) and len(_FLOW_ITEM.findall(original)) >= 2:
        first,_,_,last=details[0]
        rules=[]
        for n,raw in plan_sections.visible_rows(lines):
            if first<n<=last+1 and (m:=_VISITOR_RULE.match(raw.strip())):
                rule=m[1].strip()
                if (_clean(rule) and not _APPLICATION_DATA.search(rule) and "报名" not in rule
                        and _DO.search(rule) and re.search(r"同学|参加者|参与者|搭档|选手|玩家|观众",rule)):
                    rules.append((n-1,"detail",rule,n-1))
        return (rules[0],PASSAGE) if len(rules)==1 else (None,UNCLEAR)
    staff=_is_staff(original)
    thin=bool(re.search(r"签到与准备|开场致辞",original))
    if original and not (staff or thin):
        return
    options=list(_passages(lines))
    sections=[row for row,live in options if not live]
    if thin and not staff:
        sections=[row for row in sections if re.search(r"游戏规则|活动规则|参与者.{0,12}(?:轮流|分组|抽取|依次)",row[2])]
    choices=sections or ([row for row,live in options if live] if not original or staff else [])
    if len(choices)==1 and choices[0][2]!=original:
        return choices[0],PASSAGE
    if staff and not choices and not re.search(r"观众|作品要求|参与者|参赛者|选手|同学|参加者|入场须知",original):
        return None,UNCLEAR

# A quoted slogan is not necessarily the event name. A heading or a lead
# written as a complete announcement can be used when it names the activity.
_ISSUE=re.compile(r"往届|上一届|曾经|去年|上次|原定|原计划|另行|取消|延迟|计划|例如|此前|以往|上学年|年度总结|可能|参加过|不再|往年")
_LABEL_TOPIC=re.compile(rf"^{_TITLE}(?:讲座|活动|分享会|报告)主题\s*(?:[:：]\s*(.*))?$")
_HOLD=re.compile(r"(?:将|拟|特|决定)?(?:举办|开展|举行)([^，,。！？；：:\n]{3,62}?)(?:[。！；]|（以下简称)")
_NAME=re.compile(r"(?:活动|训练营|比赛|大赛|分组赛|联赛|报告会|报告|答辩会|讲座|游园会|运动会|徒步|展览|挑战赛|文化节|读书节|招募|工作坊|交流会|体验课|艺术节|见面会|分享会|运动节|越野赛|招新|音乐节|市集|读书会|嘉年华|团体辅导|体验营)(?:之“[^”]+”)?$")
_OFFICIAL=re.compile(r"^(?:#{1,3}\s*)?([^。！？：:【】#]{3,49}?)(?:的)?通知$")
_ORG=r"[\u4e00-\u9fff·]{1,26}(?:大学|社|书院|学院|社团|委员会|协会|团委|图书馆|博物馆|学生会|俱乐部|中心|工作室|辅导站|教研室)"
_SUBJECT=re.compile(rf"(?:^|[，,。；！])(?:由)?({_ORG}(?:(?:联合|与|、|和){_ORG})?)(?:联合|共同)?(?:将|决定|特|拟)?(?:开展|举办|举行)")
_VISITOR=re.compile(r"^(?:活动期间|届时|现场|本期活动|本次活动|本次讲座|参与本次|每名选手|同学们可|来到现场|活动设置|参与者)|"
                    r"活动设置|我们将与|我们将一起|活动分为|手把手|届时邀请|有机会体验|可自选")
_ENDPOINT=re.compile(r"[（(【\[].{0,10}(?:已(?:经)?(?:省略|隐去|移除|删除)|脱敏|信息略|链接略|已隐藏)|"
                     r"[（(【\[](?:链接|人员信息|联络|二维码|联系方式).{0,5}略")


def _eligible(t):
    return (3<=len(t)<=60 and not _ISSUE.search(t) and not _BAD_RE.search(t) and not _DANGER.search(t)
            and not re.search(r"^(?:由|在|于|的|了|为|关于|报名|有关|以下|这[项场次]|[0-9]{1,2}月)|"
                              r"[。\n！：:]|[0-9]{1,2}月[0-9]{1,2}日|^\d+场|拟于|[二两三四五六七八九十]场|等系列|暨其他",t))


def _solo(found):
    return found[0] if len({t[0] for t in found})==1 else None


def notice_candidates(lines):
    """Only source spans. Keep accounts that lack a 主办 label optional."""
    rows=[(n,line) for n,line in plan_sections.visible_rows(lines) if line.strip()]
    named=[]
    hosts=[]
    topics=[]
    onstage=[]
    has_label=any(_LABEL.match(line.strip()) for _,line in rows)
    for i,(n,line) in enumerate(rows):
        s=line.strip()
        if len(s)>640 or _BAD_RE.search(s) or _ISSUE.search(s) or _DANGER.search(s):
            continue
        if not has_label and (m:=_LABEL_TOPIC.fullmatch(s)):
            value=(m[1] or "").strip()
            pos=n
            if not value and i+1<len(rows) and rows[i+1][0]<=n+2:
                pos,value=rows[i+1]
                value=value.strip()
            if (_eligible(value) and not re.search("[（(]?[一二三四五六七八九十][、.)）]|时间|地点|主题|目的|主讲|嘉宾|主办|日期",value)
                    and not _BAD_TITLE.search(value) and not _LABEL.match(value)):
                topics.append((value,pos))
        if i<7:
            if i==0 and (m:=_OFFICIAL.fullmatch(s)):
                v=m[1].strip()
                if _NAME.search(v) and _eligible(v):
                    named.append((v,n))
            if i==0 and re.search(r"[｜|]",s) and _NAME.search(s) and _eligible(s) and len(s)<=40:
                named.append((s,n))
            for m in _HOLD.finditer(s):
                v=m[1]
                if re.search(r"系列活动之",v):
                    v=v.split("系列活动之",1)[1]
                if (_eligible(v) and _NAME.search(v) and not re.search(
                        r"^“[^”]+”$|本次|相关|一[次场些]|将有|等活动|活动通知|一系列|系列活动$|参与|共计|特此|现场|[“”]{2}|^以|为主|^各项|^联谊活动$|聚焦|^校园活动$",v)):
                    named.append((v,n))
            for m in _SUBJECT.finditer(s):
                host=m[1]
                if not re.search(r"为|我[校院社]|邀请|面向|本[校院]|希望|关于|支持|聘请|协助|去年|参与|组织方|代表|各学院",host):
                    hosts.append((host,n))
        if 10<=len(s)<=145 and _VISITOR.search(s) and _DO.search(s) and _clean(s) and not re.search(
                r"负责|拍照留|嘉宾名单|组委会|如有|示例|往期|承办|拟于",s):
            onstage.append((s,n))
    primary=_solo(named) if not has_label else None
    fallback=_solo(topics) if not named and not has_label else None
    return {"name":primary,"candidate":fallback,"account":_solo(hosts),"detail":_solo(onstage)}


def missing_questions(fields,blocked):
    prompts={
        "name":"活动全称用哪一个？",
        "account":"哪家单位主办？请与承办方区分。",
        "date":"哪天、几点对参加者开放？",
        "place":"具体在哪集合，或用哪个线上入口？",
        "detail":"参加者能做什么？请补一个具体环节。",
        "signup":"能直接到场吗？如需报名，请补入口。",
    }
    conflict={"date":"时间有出入，请核对同一场次的起止时间。","place":"地点有出入，请核对同一场次的会场。"}
    order=sorted(prompts,key=lambda k:k not in blocked)
    return [dict(field=k,question=conflict.get(k,prompts[k]) if k in blocked else prompts[k],
                 conflict=k in blocked) for k in order if not fields.get(k)]

# Only detach a role when both an audience section and a separate staffing
# section are present. Volunteer work can itself be the advertised activity.
ROLE_NOTE="原文另列工作人员或志愿者招募。报名和截止栏已留空，请只补面向本稿读者的参与办法。"
_STAFF_ROLE=re.compile(r"(?:另行|另需|同时|计划|拟|进行|并|公开)?(?:招募|招收|招集)(?:活动)?(?:志愿者|工作人员)|"
                       r"(?:工作人员|志愿者)(?:招募|报名|征集)|志愿者咨询群")
_VISITOR_ROLE=re.compile(r"(?:每位|到场|普通)?(?:参与者|参加者|观众|游客|参赛者|参赛选手|选手|参观者)"
                         r"(?!需?招募).{0,24}(?:入场|互动|游园|观赏|领取|活动报名|进行报名|报名参加|无需报名|不用报名|可直接到场|通过|签到|凭票|比赛)")
_PUBLIC_SIGN=re.compile(r"(?:观众|游客|选手|参赛者|参与者|参加者|参观者).{0,36}(?:活动报名|进行报名|报名参加|报名表|入场券|领取门票|购票|预约|无需报名|可直接入场)")


def staff_window(lines):
    rows=[(i,t) for i,t in plan_sections.visible_rows(lines) if t.strip()]
    first=next((i for i,t in rows if _STAFF_ROLE.search(t)),None)
    if first is None or not any(_VISITOR_ROLE.search(t) and not _STAFF_ROLE.search(t) for _,t in rows):
        return
    if not any(i>=first and ("报名" in t or "招募" in t) for i,t in rows):
        return
    # Do not drop all details from a pure volunteer recruitment notice.
    if not any(i<first and _VISITOR_ROLE.search(t) or _PUBLIC_SIGN.search(t) for i,t in rows):
        return
    return first


def separate(lines,rows,table):
    """Quarantine applications for an unrelated role, including its deadline."""
    start=staff_window(lines)
    if start is None:
        return rows
    table.blocked.update(("signup","deadline"))
    table.notes.append(ROLE_NOTE)
    kept=[]
    for n,field,s,end in rows:
        if field!="detail" or end<start-1 or not _STAFF_ROLE.search(s):
            kept.append((n,field,s,end))
            continue
        before=[]
        for line in s.splitlines():
            if _STAFF_ROLE.search(line):
                break
            before.append(line)
        if before and _VISITOR_ROLE.search("\n".join(before)):
            kept.append((n,field,"\n".join(before),start-2))
    return kept


def visitor_signup(lines):
    if not staff_window(lines):
        return None
    offers=[]
    for n,line in plan_sections.visible_rows(lines):
        if _PUBLIC_SIGN.search(line) and not _STAFF_ROLE.search(line) and _clean(line) and len(line)<130:
            value=re.sub("^"+_TITLE,"",line.strip())
            offers.append((value,n))
    return _solo(offers)


# Retain the plan parser's existing entry points. Selection and time-only
# references share the same outline and privacy checks in program_sections.
from .program_sections import assigned_events, event_groups


AREA="地点只写了服务范围，请确认集合点或现场地址。"
ATTACH="材料只写了另见附件或图表，请核对附页后补录相应内容。"
HOSTS="主办栏下方可能还有其他单位，请核对全部名称与署名顺序。"


def staff_range(lines):
    """Same one-based range for the local source viewer and the public rewrite."""
    first=staff_window(lines)
    if first is None:
        return None
    last=next((idx for idx,s in enumerate(lines[first:],first)
               if re.match(r"^(?:[一二三四五六七八九十]+、)?(?:注意事项|参与须知|游客须知|观众须知|入场须知|温馨提示)\s*[：:]?$",s.strip())
               or _PUBLIC_SIGN.search(s) and not _STAFF_ROLE.search(s)),len(lines))
    return dict(line=first,end=last)


def application(lines,span):
    """Only explicit recruitment material. Never inherit the visitor timetable."""
    raw=lines[span["line"]-1:span["end"]]
    if not raw or len(raw)>65 or sum(map(len,raw))>3800:
        return None
    signup=[]
    public=[]
    for n,line in plan_sections.visible_rows(raw):
        s=line.strip()
        if not s:
            continue
        if _BAD_RE.search(s) or _ENDPOINT.search(s) or re.search(
                r"分工|值班表|内部|学生证|联系|拨打|发短信|发邮件至|发送至|申请材料发至|微信号|报名群号|群号|[\w.-]+@|经费|隐私",s):
            return None
        if m:=re.fullmatch(r"(?:[一二三四五六七八九十\d]+[.、．]\s*)?(?:志愿者)?报名(?:方式|入口)\s*[：:]\s*(.{4,146})",s):
            signup.append((m[1],n+span["line"]-1))
        else:
            public.append(s)
    if len(signup)!=1 or len(public)<2 or not any(re.search(
            r"招募|招收|志愿者报名",s) for s in public):
        return None
    return dict(signup=signup[0][0],signupLine=signup[0][1],detail="\n".join(public))
