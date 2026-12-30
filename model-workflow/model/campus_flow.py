"""Make the last pass as the reader of a club post, locally.

Only move complete, confirmed statements. Make no semantic substitution for
a deadline, address or outcome. A protected paragraph always takes priority
over the apparent neatness of an information box.
"""
import re

from . import copy_cards, guided_draft


_SIGN = re.compile(r"^## (?:如何参加|原报名说明|报名方式|参与方式|参加办法)$")
_ON_SITE = re.compile(r"(?:凭.{1,12}(?:领|取|换)[号票]|[现当]场.{0,10}(?:登记|排队|领号|取号)|"
                      r"发完.{0,8}为止|发号|先到先得|直接到场|现场办理|不用提前填)")
_ONLINE = re.compile(r"https?://|扫码|二维码|提前报名|预先报名|在线填写|网[页上]|线上报名|提前预约|公众号|接龙")
_LAST_ENTRY = re.compile(r"停止(?:接收|入场|检票|排队|领号|发票|取号|受理|登记)|最晚.{0,8}(?:检票|入场|签到|领取)|"
                         r"提前.{0,10}(?:停止|截止)|逾时|过时|停收|最后(?:一次)?(?:检票|入场|领号)")
_QUALIFIED = re.compile(r"^(?:通过(?:审核|初选)|入选|录取|报名成功|中签|通过筛选)(?:后|者|的同学)|"
                         r"^(?:仅|只)(?:限)?(?:入选|录取|报名成功|中签)")
_DIRECT = re.compile(r"^## (?:.*?[与和、])?(?:时间|日期|地点|时间和地点|时间地点|时段|时间与地点|入场|活动安排)$")
_ORG = re.compile(r"(?:大学|社|队|团|协会|工作室|研究会|学生会|团委|学院|院系|书院|工会|委员会|联合会|中心|图书馆|博物馆|学会|艺术团|学生组织)$")


def role_instructions(f):
    """Choose one point of view, then handle any necessary handover explicitly."""
    name,text=f["name"],f["detail"]
    if f["mode"]=="预告":
        if re.search("摊主|设摊|摆摊|出摊|竞标|推报",text) and re.search("逛|观众|来宾|游客|游园|领券",text):
            return ("先分清来逛的同学和申报摊位的组织。题目与开头给同一种人看，先写完他们最关心的玩法和条件。"
                    "若还有组织申报条款，单独用一个点明对象的节题收在后面。学院交表时间不能写成逛摊截止。")
        if re.search(r"领队|队长|各院|代表队|组队",text):
            return ("选手先看参赛资格和组队条件，队长再看报送与赛程。把旁听单列。题目如说赛制或辩题，开头接着说它。"
                    "每轮条件只属于本轮，不能把分项写成所有项目都适用。")
        if re.search(r"展览|成果展|影展|广播|书展|书画|演出|音乐会",name):
            return ("选一件展品、一本书或一段节目，说出其中一个细节和它为何在这里。"
                    "题目里的看点在开头兑现。少用指挥读者去看、去听、去想的句式。资料只够介绍一件东西就短写。")
        return ("先用活动本身的一个细节回答标题，再交代第一次来的人怎样参加。"
                "先说怎么拿到资格，接着说到场顺序，再说错过、带走和补领。不要二次转述固定段。")
    if f["mode"]=="回顾":
        if re.search("决赛|夺冠|冠军|晋级|夺得|获奖|名次|季军|胜出",text):
            return ("开篇先写决定赛果的一幕或有依据的比赛结果，紧跟事实段。"
                    "区分初赛、复赛和最终名次，再交代赛制与统计。缺少名单就停在已经确认的结果。")
        if re.search("捐款|善款|义卖|筹款|结余|公益金|试售|试用|投票",text):
            return ("先把读者带到具体摊位、物件或一次投票旁。开头的事情接着讲到结果，再写去向和限制。"
                    "不要把试做和入选、募集和转交、限期发放和长期可得混为一谈。")
        return ("围绕一件有记录的小事写清经过和落点。先把动作和回应讲完，再说人数、后续和活动背景。"
                "从最后一幕写起就不要突然倒回筹备工作。图中只有旧资料时交代它的来源。")
    return "先写给受变动影响的人，交代变化、有效时间与下一步。"


def content_brief(f):
    """Offer a small number of concrete choices before drafting.

    No sample event or old copy is supplied. Each choice describes a
    relationship the writer can resolve in the current public evidence.
    """
    title,text=f["name"],f["detail"]
    choices=[]
    if f["mode"]=="预告":
        if re.search(r"体验|动手|手作|工作坊|工坊|改造",title+text) and re.search(
                r"制作|作品|工艺|材料|自备|刻|拼|成品|带走|图案",text):
            choices.append("把读者带到动手的那一步。首句点出材料和做成的东西，避免用指代不明的词开场。"
                           "写清具体手法和成品怎样处理，再写录取、考勤。自带和现场可借要一起讲。")
            if re.search(r"备好|提前|将会|准备好",text):
                choices.append("注意准备工作的时态。材料说将准备的物品不能写成已做好或已发放。")
        if re.search("招募|志愿者",title) and re.search(r"班次|时段|岗位|登记|值班|录取|服务时间",text):
            choices.append("先回答谁在哪一班能来。报名、上岗和其他日程分别标明。工作内容若在固定段，开头不再列一次。"
                           "题目里的角色要明确，避免只说‘看一看时间’。")
        if re.search(r"团队|集体|个人赛|个人计时|接力",text) and re.search(r"比赛|竞赛|赛制|赛程|计时|淘汰",text):
            choices.append("个人项目和团体项目要分开，分别说限制和计时办法。不能把可参加写成必须参加。"
                           "标题若点了两个项目，正文给两个对应的段落，打卡和计分规则只写一遍。")
        if re.search(r"征集|征稿|投稿",title+text) and re.search(r"格式|分辨率|字数",text):
            choices.append("先告诉读者创作什么，再按媒介或类别分节，让每个人只看对应规格就能准备作品。不要合用模糊的节题。")
        if re.search("摊主|设摊|摆摊|出摊",text):
            choices.append("把准备摊位与普通入场分清。题目说清谁先做什么。不能把摊主报到时间当成对公众开放。")
        if re.search(r"演讲|分享|发言|互动",text) and re.search(r"建议|点评|评价|反馈|交流",text):
            choices.append("按交流实际顺序交代谁先讲，到同学发言时能讲什么，最后谁来回应。让读者知道坐在台下要不要准备。")
    if f["mode"]=="回顾":
        if re.search(r"转播|直播|遥控|录制的视频|远程连线",text):
            choices.append("第一次提到动作就说清谁实际在场，谁在远程操作或看直播，再写转折。避免把远程参赛写成选手到场。")
        if re.search(r"市集|展览|游园|嘉年华|展会|文化节|读书日",title+text):
            choices.append("一个展位挑一个具体动作，不能把同一场活动里的两件事写成一件作品，先后出现也不等于因果。"
                           "写系列回顾要点到最先开幕的活动与后来的变化，保留相关场地和联合举办方。")
        if re.search(r"小组|组队|分桌|分组",text) and re.search(r"一桌|另一组|一组|第一组|第一桌",text):
            choices.append("不要把分组写成一个人连续做完。不同小组采用了不同办法时，把各自的动作写全，再写放在一起的效果。")
        if re.search(r"带回|带走|保留|最终只|后来|收到|亮起",text):
            choices.append("从一件东西的变化讲到它最终的去处，结果只写实际出现的。主语不变时连着写动作，别每行都重写同一个身份。")
    if f["mode"]=="预告" and re.search(r"招新|纳新",title) and re.search(r"注册|审批|会费",text):
        choices.append("把对社团的规定和对新生的提醒分开说明。读者在哪儿能查证或反映问题也很重要。")
    if f["mode"]=="预告" and re.search(r"线上|电话|预约|预订|领票",text) and re.search(r"现场|当场|自由",text):
        choices.append("不同项目的参加方法可能不同。标题照顾到主要项目，正文按项目分开回答，别把预约和直接到场混为一谈。")
    return choices[:2]


def unverified_completion(value,source):
    """Future provision of a finished object does not prove readiness now."""
    if value in source:
        return False
    action=r"(?:准备好|备好|刻好|制作好|做好|布置好|发放完|印好|切好|裁好|分装好|印制完成|准备完毕)"
    for verb in re.findall(r"(?:已经|现已|早已|已|都已|早就)(?:全部|都|事先|提前)?("+action+r")",value):
        if not re.search(r"(?:已(?:经)?|早就)(?:全部|都|事先|提前)?"+verb,source):
            return True
    return False


def club_label(value):
    """A named student group, never a person's signature or a legal role."""
    return (isinstance(value,str) and 3<=len(value)<=54
            and not re.search(r"主办|承办|协办|赞助|支持|出品|投稿|来源|联系|署名|待确认|社长|负责人|指导|老师|同学|官方|[0-9]{5}",value)
            and bool(re.fullmatch(r"[一-鿿A-Za-z0-9·（）、和及与暨]{1,46}(?:社|协会|社团|俱乐部|兴趣小组|电台|学生会|团队|剧团|合唱团|乐团|工作室|书友会|读书会|校队)",value))
            and guided_draft.public_lines(value)==value)


def _host(f,rows):
    """Use the confirmed host field, never the publishing channel or a byline."""
    org=f.get("account","").strip()
    if (not 2<=len(org)<=80 or not _ORG.search(org)
            or re.search(r"未定|待确认|待核实|不详|本校|我校|拟定|主办|承办|协办|赞助|[<>@*#：:\n]|\d{6}",org)
            or not re.fullmatch(r"[一-鿿A-Za-z0-9（）()·、和及与暨 /-]+",org)
            or guided_draft.public_lines(org)!=org):
        return ""
    for line in rows:
        if org not in line:
            continue
        if re.search(r"主办|承办|协办|举办|发起|组织开展|共同筹办",line):
            return ""
    return "**主办**　"+org


def _plain(line):
    return line.removeprefix("> ").replace("**","").strip()


def _locate(rows,field,value):
    return next((n for n,s in enumerate(rows) if s=="**"+field+"**　"+value),None)


def _evidence(rows,text):
    """Require a whole public sentence, not just a keyword overlap."""
    # A substring can drop “仅限入选者” or “不” from a condition.
    # Match the whole claim so a shortened sentence cannot replace a field.
    claims={s.strip().rstrip("。") for s in re.split(r"(?<=[。！？])|\n",text)}
    return {n:_plain(row) for n,row in enumerate(rows)
            if not row.startswith(("#","**")) and _plain(row).rstrip("。") in claims and len(_plain(row))>4}


def _trim_sign(rows,start):
    if start and _SIGN.fullmatch(rows[start-1]):
        rows[start-1]=""


def _roster_echo(s,cards):
    """Only remove a purely enumerative preface. Each duty must occur
    verbatim in a longer protected roster that remains in the result."""
    match=re.fullmatch(r"(?:志愿者的?|志愿服务|本次服务|服务|岗位)(?:主要)?(?:工作|内容|任务)?包括(.{10,88})。?",s)
    if not match or re.search(r"数字|\d|[需须要仅限否不]|可能|任选|或者|可选|提前|再|然后|除外|其中",s):
        return False
    duties=[v.strip() for v in re.split(r"[、，,]",match[1].rstrip("。"))]
    return len(duties)>=2 and all(len(v)>=4 for v in duties) and any(
        len(text)>len(s) and all(v in text for v in duties) for c in cards for text in c.lines)


def refine(f,body,cards):
    """Polish a generated draft. Never change an editor's own revisions."""
    if f["mode"] not in ("预告","回顾"):
        return body,[]
    rows=[s for s in body.splitlines() if s.strip()]
    if not rows:
        return body,[]
    evidence=_evidence(rows,guided_draft.public_lines(f["detail"]))
    changes=[]
    if f["mode"]=="预告":
        if "志愿" in f.get("name",""):
            for i,row in enumerate(rows):
                if (_roster_echo(row,cards) and (not i or not rows[i-1].startswith("## "))
                        and (not i or not rows[i-1].endswith(("？","?")))):
                    rows[i]=""
                    changes.append("保留完整岗位表，略去重复列举")
        when=_locate(rows,"时间",f.get("date",""))
        # Put the last admission time next to the closing time. A condition
        # such as “only if selected” must remain attached to its appointment.
        if when is not None and len(f["date"])>=5:
            ties=[(i,s) for i,s in evidence.items() if f["date"] in s and len(s)<106
                  and (_LAST_ENTRY.search(s) or _QUALIFIED.search(s))]
            if len(ties)==1:
                i,s=ties[0]
                # Do not separate a qualifying answer from the question.
                if (not i or not rows[i-1].endswith(("？","?"))) and not (
                        i and rows[i-1].startswith("## ") and i+1<len(rows)
                        and rows[i+1].startswith(("## ","**")) and not _DIRECT.fullmatch(rows[i-1])):
                    rows[when]="**时间**　"+s
                    rows[i]=""
                    if (i and _DIRECT.fullmatch(rows[i-1]) and
                            (i+1==len(rows) or rows[i+1].startswith(("## ","**")))):
                        rows[i-1]=""
                    changes.append("时间与限制同行")
        person=f.get("audience","")
        who=_locate(rows,"对象",person)
        if (who is not None and len(person)>3 and any(person in s and
                re.search(r"对象|面向|只限|仅限|需是|须是|要是|参赛范围|不得|限制|可报名",s)
                for i,s in evidence.items() if rows[i])):
            rows[who]=""
            changes.append("对象随条件保留")
        signup=f.get("signup","")
        k=_locate(rows,"报名",signup)
        if k is not None and _ON_SITE.search(signup) and not _ONLINE.search(signup):
            if any(signup in v for i,v in evidence.items() if rows[i]):
                _trim_sign(rows,k)
                rows[k]=""
                changes.append("合并重复的现场登记")
            else:
                end=next((j for j in range(len(rows)-1,-1,-1)
                          if rows[j].startswith(("**地点**　","**对象**　","**报名截止**　"))),None)
                if end is not None and end<k and not any(
                        rows[x].endswith(("？","?")) for x in (k-1,) if x>=0):
                    _trim_sign(rows,k)
                    rows[k]=""
                    rows.insert(end+1,"**参与**　"+signup)
                    changes.append("领号或登记放在到场说明里")
    host=_host(f,rows)
    group=f.get("relatedClub","")
    credit=("**活动社团**　"+group if club_label(group) and group!=f.get("account") and
            not any(group in s for s in rows) else "")
    if host or credit:
        where=next((n for n in range(len(rows)-1,-1,-1)
                    if rows[n].startswith(("**时间**　","**地点**　","**对象**　","**报名截止**　","**参与**　"))),None)
        if where is not None:
            if credit:
                rows.insert(where+1,credit)
                changes.append("保留活动社团")
            if host:
                rows.insert(where+1,host)
                changes.append("列明主办单位")
    if not changes:
        return body,[]
    result="\n\n".join(x for x in rows if x)
    values=[f[k] for k in ("name","date","place","audience","signup","deadline") if f.get(k) and f[k] in body]
    if (not all(v in result for v in values) or not copy_cards.intact(result,cards)
            or re.search(r"^## [^\n]+\n+(?:## |\Z)",result,re.M)):
        return body,[]
    return result,changes
