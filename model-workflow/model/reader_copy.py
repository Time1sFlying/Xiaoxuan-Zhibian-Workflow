"""Select a lead, caption and headline from public material, without a writing model.

Keep linked actions and their subjects together. A source sentence may yield
an observed contrast or a shorter direct address. Don't borrow content from
another account, add a result or paraphrase a condition.
"""
import re
from . import editorial, excerpts, participation, plan_sections, reader_caption


# Limit cuts to standalone, formulaic purpose/conclusion sentences. A line
# containing an arrangement, invitation, condition, number or quote stays.
_GENERAL = re.compile(
    r"^(?:为了?|为进一步|本次活动旨在|本活动旨在|活动旨在|本次旨在)"
    r"(?:丰富|提升|促进|推动|培养|提高|增强|增进|营造|进一步|加深|加强|招募).{2,52}"
    r"(?:文化生活|校园生活|良好氛围|(?:特|现)举办(?:本次|此次)活动|圆满(?:结束|落幕|收官)|特开展本次活动)[。！]?$")
_FIXED = re.compile(
    r"[\dA-Za-z“”《》：:（）]|[一二两三四五六七八九十]+[人位次名场组张个]|报名|截止|取消|变更|改为|"
    r"时间|地点|对象|参加|面向|现场|须|仅|请|带|免费|提供|可选|自愿|旁听|不|扫码|凭|登记|材料|集合|"
    r"获奖|收获|入选|若|如遇|雨|延期|先到|门票|开放给|不限|限制|需要|提前|名额|请勿|已满|[年月日时分]起")
_ACTION = re.compile(
    r"听|看|读|画|写|描|录|拿|挑|试|认|用|戴|放|拍|挂|晒|敲|洗|剪|贴|摸|接|走|夹|找|挪|讲|"
    r"传|拼|比较|辨|排|整理|翻译|抄|闻|唱|提问|配音|配乐|配了|采集|录制|回放|观测|演奏|摆|选|换|放大|搭|投影|围|折|装|练|配上|刻|转动|调焦|捕捉")
_FOCUS = re.compile(
    r"并排|对照|对比|比较|不同|一边.{1,16}一边|一张.{1,14}另一张|第一次|"
    r"共用|轮流|互换|剪到|剪成|叠在|自己.{0,5}做|亲手|明暗|深浅")
_CHANGE = re.compile(r"改到|改至|改为|调整为|延期|推迟|取消|暂停|提前到|恢复开放|变更|即日起|临时关闭|迁至|移至")
_LOGISTICS = re.compile(
    r"通知|需带|须带|签到|自备|无需|需要|携带|入场|到场|报名|费用|收好|收拾|清洗|离场|归还|"
    r"安排如下|本次活动|本活动|试排|试稿|虚构|待确认|遇雨|雨天|如遇|名额|截止|仅限|二维码|请勿|"
    r"看台只开放|仅供|只供|暂不招|还给了|拍摄人员|志愿者分工|(^|，)(活动)?最后[，、：:]|活动结束|合影留念|圆满")
_CONTEXT = re.compile(
    r"^(?:之后|随后|然后|接着|等到|当时|结束|最终|再|先|接下来|还|这一|这些|这样|它|他们|这时|"
    r"也|其中|最后|在此基础|但|如|若|而|所以|至于|据此|第二|第三|此外|那时|完成后|之后|大家还|同样|"
    r"讲完|写完|做完|读完|拍完|看完|对比后|回到|重新|散场时|临走前|等到|轮到|收回|交回|还给|待到)")
_BACK = re.compile(
    r"(?:上面|下面|里面|旁边|左边|右边)的(?:这|那|一|另)|(?:把|将|看|听|比较|对照)(?:这|那|两|三|它们)|"
    r"(?:放好|做好|收好|取出|完成|结束|之后|过后|完毕|对照后)(?:后|时|，)|"
    r"(?:两|三)(?:次|者|版|张|遍|幅|首|种)(?:的|都|之间|放在|并排)|同一(?:份|张|组)上|上述|前者|后者")
_ADMIN = re.compile(
    r"(?:本次|本场|此次)?活动(?:主要|将)?(?:共)?(?:分为|包含)(?:以下)?(?:两|二)个环节。")
_SEQUENTIAL = re.compile(r"^(?:第[一二三](?:个)?(?:环节|阶段)|首先|其次|最后|随后)[，、]")
_SCOPE = re.compile(r"(?:不|未|没|须|需|只|仅|限|拟|待定|同意|授权|拒绝|撤回|视情况|暂定|经批准|条件|方可|除非|有权)")

_PLAIN = re.compile(r"[\r\n#*<>\[\]“”《》「」：:；]|https?://")
_ROLE = {
    "通知": "从原安排改到哪里、谁需要再操作。先说变化，保留无需重办的说明。",
    "回顾": "按发生顺序讲，用一处能看出过程的细节做摘要。避免用收拾场地作重点。",
    "招新": "交代新人能尝试的任务，经验、旁听和录取要求按原文说明。",
    "观演": "写清观众能看到什么，区分台上和台下。若有多场，连看、再入场和出票规则要一起核对。",
    "征集": "从要交的作品说起。分开说明投稿、入选和使用许可，逐项依据材料。",
    "到场": "先交代能否参加和出发条件，把同学会做的事写进摘要。",
    "预告": "从现场能看到、听到或亲手做的事切入，先写清谁来做，再给出参与办法。",
}


def role(f, practical=False):
    if f["mode"] != "预告":
        return f["mode"]
    if practical:
        return "到场"
    headline=f["name"]+" "+f["detail"][:36]
    if re.search("观众招募|招募(?:现场)?观众|观演邀请|观演预约|观赛预约|观众报名|观众席预约",headline):
        return "观演"
    if re.search(r"征[稿声]|征集(?:作品|照片|录音|音频|视频|稿件|文章|同学们)|作品征集|投稿征集",headline):
        return "征集"
    if re.search("招新|纳新|招募|迎新",headline):
        return "招新"
    return "预告"


def _administrative(sentence, rest):
    """Remove only a redundant outline with evidence for every named part."""
    if (re.fullmatch(r"(?:本次|本场|此次)?活动(?:将)?(?:以|采用)组队协作的方式开展(?:，鼓励(?:同学们|大家)[^，。]{3,18})?。",sentence)
            and not _FIXED.search(sentence) and re.search(r"每队[^。]{1,12}人",rest)):
        return True
    if _ADMIN.fullmatch(sentence):
        steps = re.findall(r"(?:^|。)(?:第[一二三](?:个)?环节|首先|随后|其次|最后)[，、]",rest)
        return (len(steps)==2 and (steps[0].strip("。，、") in ("第一环节","第一个环节","首先"))
                and steps[1].strip("。，、") in ("第二环节","第二个环节","其次","随后","最后"))
    if re.fullmatch(r"(?:本次|此次|本场)?活动(?:将)?(?:以|采用)分享交流的形式(?:开展|进行)。",sentence):
        return bool(re.search(r"(?:演示|讲解|示范|分享|交流)",rest))
    # A format name adds nothing when each part is spelled out in order.
    form=re.fullmatch(r"(?:本次|此次|本场)?活动(?:将)?采用现场(示范|演示)与(分桌|分组)(?:实践|练习)相结合的方式。",sentence)
    if form:
        return bool(form[1] in rest and ("每"+form[2][-1]) in rest and
                    not re.search("如果|取消|未定|可能|另行|预计|暂不|不再|拟|视情况",rest))
    return bool(re.fullmatch(r"活动(?:将)?(?:以|采用)小组(?:实践|活动)?(?:的)?形式(?:开展|进行)。",sentence)
                and "每组" in rest)


def clean(f, draft, private):
    """Unpack plain source notes only. Do not move/alter authored sections or lists."""
    body, removed = [], 0
    for row in draft["body"].splitlines():
        row = row.strip()
        if not row:
            continue
        if (row not in f["detail"] or row == f["name"] or _PLAIN.search(row) or
                row.startswith(("-", ">", "•")) or editorial.STEP.match(row) or private(row, f["detail"])):
            body.append(row)
            continue
        for s in re.split(r"(?<=[。！？])", row):
            s = s.strip()
            if not s:
                continue
            keep = (s == f["name"] or _FIXED.search(s) or editorial.LIMIT.search(s)
                    or any(word in s for word in f.get("required", [])))
            outline = (f["mode"] == "预告" and not any(x and x in s for x in f.get("required", ()))
                       and _administrative(s, f["detail"].partition(s)[2]))
            formula = bool(f["mode"]=="回顾" and not keep and re.fullmatch(
                r"(?:本次|此次|本场)?活动(?:在(?:(?:同学们|大家|观众)(?:的)?)?(?:热烈的?)?掌声中)?圆满(?:结束|落幕|收官)[。！]?", s)
                and len(editorial.sentences(f["detail"]))>=3)
            # An already completed equipment handback is a staff detail. Never
            # strip a return instruction, participant's work or an outcome.
            returned = (f["mode"]=="回顾" and not keep and len(editorial.sentences(f["detail"]))>=3
                        and re.fullmatch(r"(?:活动|演出|排练|课程)?结束后，?(?:大家|同学们|队员们|社员们)?"
                                         r"把(?:话筒|麦克风|钥匙|音响|投影仪|支架|录音笔|三脚架|器材|工具)"
                                         r"(?:还给了|交还给了)(?:值班同学|值班老师|管理员|工作人员)。",s))
            scene = (f["mode"]=="回顾" and not keep and plan_sections.preamble(s)
                     and re.fullmatch(r"为了?丰富(?:同学们的)?校园(?:文化)?生活，[^，。]{1,12}举办了本次[^，。]{0,8}活动。",s)
                     and len(editorial.sentences(f["detail"]))>=4)
            if outline or formula or returned or scene or (_GENERAL.fullmatch(s) and not keep):
                removed += 1
            else:
                body.append(s)
    # Retain the original when there is no substantive content besides the slogan.
    if removed and not any(x in f["detail"] and x != f["name"] and not private(x, f["detail"])
                           for x in body):
        return draft, 0
    return dict(draft, body="\n\n".join(body)), removed


def score(row, mode):
    """Score standalone source sentences. Never turn a dependent clause into a lead."""
    if (not 7 <= len(row) <= 62 or _PLAIN.search(row) or
            not row.endswith(("。", "！", "？")) or editorial.INTERNAL.search(row)
            or row.startswith(("-", ">")) or _CONTEXT.match(row) or editorial.STEP.match(row)):
        return 0
    if mode == "通知":
        return 8 if _CHANGE.search(row) else 0
    if editorial.generic_aim(row) and re.match(r"^(?:(?:大家|同学们|现场|活动|彼此)(?:还|更)?(?:可|能|将|会)?|共同|本次活动旨在|旨在)(?:传递|结识|增进|收获|营造|提升|开阔|丰富)",row):
        return 0
    task = row.split("，并在活动结束时")[0]
    if _LOGISTICS.search(task) or editorial.LIMIT.search(row) or not _ACTION.search(task):
        return 0
    return (1 + min(3, len(set(_ACTION.findall(row)))) + 4 * bool(_FOCUS.search(row))
            + int(14 <= len(row) <= 40))


def emphasis(rows, mode):
    # On a tie prefer the earlier observation. A housekeeping note wins no tie.
    return max((r for r in rows if score(r, mode)), key=lambda r: score(r, mode), default="")


def headline(row):
    """Return a standalone clause for a headline choice. Preserve quantities and objects."""
    candidates = []
    for clause in re.split("[，。！？]", row):
        if (not 7 <= len(clause) <= 18 or _CONTEXT.match(clause) or _LOGISTICS.search(clause)
                or _FIXED.search(re.sub(r"\d+", "", clause))
                or not _ACTION.search(clause) or re.search(r"^(在|把它|用它|试着|可|给它)|[的把在将和及或]$", clause)):
            continue
        candidates.append(clause)
    return max(candidates, key=lambda s: (int(not s.startswith(("大家", "同学们", "社员们"))),
                                          int(bool(_FOCUS.search(s))), int(s.startswith("把"))), default="")


def _scope_pair(row,nxt):
    """A public choice followed by a narrower eligibility rule is one statement."""
    return (re.search(r"(?:可以|可|都能).{0,16}(?:选|挑|参加|到场|报名|体验|走|练习)",row)
            and re.search(r"^(?:初次|首次|第一次|未满|未取得|未参加|初学|新手|新[生人]|新社员|非会员|没[有带])"
                          r"[^。！？]{0,24}(?:只能|只可|只走|只限|只许|需先|须先|暂不|不得|不能|请先|必须)",nxt))


def contrast(first,second):
    """Read two neighbouring source sentences as one contrast, without inferring a result."""
    if (len(first)+len(second)>60 or _PLAIN.search(first+second) or not first.endswith("。")
            or not second.endswith("。") or _LOGISTICS.search(first+second)
            or any(editorial.STEP.match(x) or editorial.INTERNAL.search(x) for x in [first,second])):
        return ""
    if (re.search("两[个只张款首种本段遍幅组次版条件]",first)
            and re.match(r"(?:第)?一[个只张款首种本段遍幅组次版条件].{1,28}(?:另|第?二)",second)):
        return first+second
    return ""


def pick(f, blocks, layout, removed):
    public = [(k, s) for k, rows in blocks.items() if k.startswith("正文") for s in rows]
    line = emphasis([s for _, s in public if s in f["detail"]], f["mode"])
    practical = layout == "guide" or "到场" in blocks or "天气" in blocks
    kind = role(f, practical)
    rows = [s for _,s in public if s in f["detail"]]
    # Do not park "turn the upper one" above the description of either
    # object. A performer or a rule later in a paragraph may govern it all.
    watch = f["mode"]=="预告" and participation.alone(f["detail"])
    conditional=bool(f["mode"]=="预告" and any(_scope_pair(s,nxt) for s,nxt in zip(rows,rows[1:])))
    linked = bool(line and line in rows[1:] and _BACK.search(line))
    if watch:
        pair=contrast(*rows[:2]) if len(rows)>=2 else ""
        line = pair or next((s for s in rows if 8 <= len(s) <= 62 and not _PLAIN.search(s)
                     and not s.startswith(("活动内容包括","活动内容有","主要内容"))
                     and re.search(r"示范|演示|负责|旁听|坐在|观看|观摩",s)), "")
        for idx,source in enumerate(rows[:-1]):
            neighbor=rows[idx+1]
            if (line==source and source+neighbor in f["detail"] and len(source+neighbor)<=55
                    and re.search(r"演示|示范|负责",source) and
                    re.match(r"^(?:同学们|观众|参加者|参与者|大家)(?:可以|可|能)",neighbor)
                    and participation.alone(neighbor)):
                line=source+neighbor
                break
    elif linked:
        line = next((s for s in rows if score(s,f["mode"]) and not _BACK.search(s)), "")
    if not line and rows and f["mode"]=="预告" and not f.get("past_event"):
        first=rows[0]
        if (8<=len(first)<=48 and first.endswith("。") and not _PLAIN.search(first)
                and not _LOGISTICS.search(first) and not editorial.INTERNAL.search(first)
                and re.match("^(?:整理|演奏|听听|抄写|讲讲|看看|找找|观察|每位|从|准备|收集|体验)",first)):
            line=first
    if f["mode"]=="预告" and rows and (not line or linked) and len(rows)>=2:
        pair = contrast(rows[0],rows[1])
        if pair and not watch:
            line = pair
    # Only a self-contained scene may precede logistics. Protect the sequence
    # in recaps, weather decisions, numbered instructions and linked paragraphs.
    promote = bool(line and not watch and not conditional and not linked and not _BACK.search(line)
                   and not _SEQUENTIAL.match(line) and not re.search("撤回|是否.{0,8}决定|只在组内|未经同意|禁止|只有.{1,12}能", f["detail"])
                   and kind in ("预告", "招新", "观演") and len(public) > 1
                   and layout in ("letter", "feature") and not f.get("past_event")
                   and not f.get("deadline") and not f.get("required")
                   and len(blocks.get("正文1", [])) > 1 and line in blocks["正文1"]
                   and not re.search(r"^## |^[（(]?\d+[.、)）]|[“”「」]|^\s*[-•>]", f["detail"], re.M)
                   and not any(_CONTEXT.match(r) or editorial.LIMIT.search(r) or
                               (_FIXED.search(r) and "也可以现场" not in r)
                               for r in blocks["正文1"][:blocks["正文1"].index(line)]))
    label = headline(line) if line and not watch and not conditional and not linked and kind not in ("通知", "到场") else ""
    advice = "先交代谁操作，再邀请同学观察。不要把观看演示写成动手体验。" if watch else _ROLE[kind]
    return dict(role=kind, advice=advice, line=line, headline=label,
                promote=promote, removed=removed, watch=watch)


def overview(f,rows,decision):
    """Select a whole compact answer. Read a setup/result pair together."""
    detail=f["detail"]
    sentences=[s for s in editorial.sentences("\n".join(rows))
               if s in detail and not editorial.STEP.match(s) and not editorial.private_note(s,detail)
               and s.endswith("。") and not s.startswith((">","#","*"))]
    if f["mode"]=="回顾":
        pair=reader_caption.observed_pair(sentences,detail)
        if pair:
            return "".join(pair)
        for a,b in zip(sentences,sentences[1:]):
            if (len(a+b)<=58 and a+b in detail and b.startswith("最后一") and excerpts.recorded_detail(f,b)
                    and re.search(r"(?:前面|前|最初的?)[一二三四五六七八九十百两\d]{1,5}"+b[3],a)
                    and not editorial.INTERNAL.search(a)):
                return a+b
            if (len(a+b)<=54 and a+b in detail and re.search(r"[一二三四两五六七八九十\d]+[封幅株件张段枚本组]",a)
                    and re.search(r"其中.{1,18}(?:相同|同一|认出|不同|记着|留下|只有|只剩)",b)):
                return a+b
        return ""
    if f["mode"]!="预告":
        return ""
    for s in sentences:
        if (10<=len(s)<=46 and not _PLAIN.search(s) and editorial.NO_DETAIL.search(s)
                and not editorial.INTERNAL.search(editorial.NO_DETAIL.sub("",s))
                and not _CONTEXT.match(s)):
            return s
        if (len(s)<=44 and re.search(r"(?:出发|前一晚|活动前).{0,20}(?:是否|根据天气|视天气)",s)
                and re.search(r"以.+(?:通知|公告|消息)为准",s)):
            return s
    for s,nxt in zip(sentences,sentences[1:]):
        if _scope_pair(s,nxt):
            return s+nxt if len(s+nxt)<=60 and s+nxt in detail else nxt
        if s+nxt in detail and reader_caption.setting(s) and tied_to_next(s,[s,nxt]) and len(s+nxt)<=50:
            return decision.get("shown",s)+nxt if s==decision["line"] else s+nxt
    return ""


def package(result, f, decision, has_lead, *, rows=(), fixed=False):
    """Use the material once in the article. Show any alternate headline as an option."""
    if decision["line"] and not has_lead:
        result["summary"] = decision.get("shown",decision["line"])
    mode = f["mode"]
    name = f["name"]
    if name.endswith(mode) and result["title"] == mode+"｜"+name:
        result["title"] = name
    phrase = decision["headline"]
    subject,agenda=reader_caption.briefing(f,rows) if not fixed else ("","")
    if (subject and not has_lead and not decision["line"] and agenda[:-1] in result["body"]
            and (result.get("summary") in (f["name"],rows[0]) or editorial.generic_aim(result.get("summary","")))):
        result["summary"]=agenda
    clue,why = (reader_caption.verbatim(f,rows) if fixed else
                reader_caption.source(f,rows,decision["line"],decision["watch"]) if rows else ("",""))
    pair = reader_caption.twin_groups(f,rows) if rows and not fixed else None
    alternate,explain=reader_caption.suggested(f,rows,fixed=fixed)
    measured=phrase and re.search(r"\d+\s*(?:秒|分|米|字|页|张|幅|行|段|个|支)",phrase)
    if alternate and ((not clue and not measured) or re.search("进行|自行|参与者|参加者|本次活动",clue)):
        clue,why=alternate,explain
    if subject and (not clue or editorial.generic_aim(clue)) and subject in result["body"]:
        clue,why=subject,"保留材料里讲解的具体内容"
    if not has_lead and not f.get("past_event"):
        if not fixed:
            # The shortened lead must be in this particular assembled body.
            # A style request for formal or verbatim prose can disable the edit.
            for join in (linked_steps,shared_work):
                edited,changed=join(f,rows)
                if changed and len(edited[0])<=56 and edited[0] in result["body"]:
                    result["summary"]=edited[0]
                    if join==linked_steps:
                        first=edited[0][1:].split("，再")[0]
                        if first in f["detail"] and excerpts.independent(first,f):
                            clue,why=first,"先交代第一件能直接做的事"
                    break
        spotlight=overview(f,rows,decision)
        if spotlight:
            result["summary"]=spotlight
    if pair and not has_lead and not f.get("past_event") and len(pair[1])<=60:
        result["summary"] = pair[1]
    if fixed:
        phrase=""
        if not has_lead and not f.get("past_event") and clue:
            match=next((s for s in editorial.sentences("\n".join(rows))
                        if s.startswith(clue) and s in f["detail"] and len(s)<=50),None)
            if match:
                result["summary"]=match
    teams=bool(clue and decision["role"]=="招新" and "组和" in clue)
    if teams:
        phrase=clue
    if phrase and re.search("参与者|参加者|环节|本次活动|自行|进行|负责|只在组内|不对外|由本人|已确定|只供|仅供|仅限|备选|表格|值班|暂不|封存|收回|归还",phrase):
        phrase=""
    if phrase and (phrase in name or len(name + phrase) > 40):
        phrase = ""
    # Do not put the same complete sentence on three surfaces.
    # Preserve a factual caption even if it is unsuitable as an extra heading.
    if not clue and 5<=len(phrase)<=14:
        clue,why=phrase,"把一个完整动作保留在海报上"
    if phrase and not measured and (phrase==clue or phrase+"。"==result.get("summary") or
                                   "岗位" in clue or len(phrase)>15):
        phrase=""
    if phrase and not result.get("title_options"):
        result["title_options"] = [phrase+"｜"+name]
    if mode=="通知" and not fixed and result["title"]==mode+"｜"+name:
        dated=reader_caption.dated_notice(f,rows)
        if dated and dated==clue and not result.get("title_options"):
            result["title_options"]=[mode+"｜"+dated]
    lines = result["poster"].splitlines()
    caption = decision.get("poster_line") or clue or phrase
    if not caption or len(lines)!=5 or len(caption)>16:
        return ""
    current=lines[1].strip("。！？ ")
    repeated=current in name or current==result["title"].strip("！。？ ")
    if current=="校园"+mode or repeated or (teams and "组和" not in current):
        if caption not in name and caption!=result["title"].strip("！。？"):
            lines[1] = caption
            result["poster"] = "\n".join(lines)
            return why if caption==clue else "保留材料中的操作人或具体动作"
    return ""


def in_person(f, row):
    """Only change the grammatical subject of a simple public preview.

    Keep exact times, quantities, quotations, requirements and specialised
    groups. Never change the permission, recipient, actor or action verb.
    """
    if (f["mode"] != "预告" or row not in f["detail"] or _PLAIN.search(row)
            or editorial.INTERNAL.search(row) or editorial.LIMIT.search(row)
            or editorial.STEP.match(row) or _CONTEXT.match(row)
            or re.search(r"[\d《“：（\n]|务必|需|才|只|须|不|每[人位组]|限|统一|各自|禁止|报名|可(?:以)?在.{1,10}(?:前|内|后)|周[一二三四五六日天]|开场|当天",row)
            or any(q and q in row for q in f.get("required",()))):
        return row
    subject = re.fullmatch(
        r"(?:参与者|参加者|参与活动的同学|来参加的同学)(?:可以|可)(?P<task>(?:自行|自由|自己)?"
        r"(?:选择|挑|选|拿|用|跟|画|写|从|给|与|和|到|把|在|试|听|读|看|带|拍|录|将|决定|去).{2,50}。)",row)
    if not subject or re.search(r"而|但|除|则|其他|其余|另[有需]|社员|指导老师|工作人员|主办方",row):
        return row
    task = re.sub(r"^自行","自己",subject["task"])
    task = re.sub(r"^自己挑选(?=一[句幅张段枚首朵篇个件本支片])","自己挑",task)
    return "你可以"+task


def tied_to_next(line,group):
    """Don't put time and venue between an action and its immediate limit."""
    i=group.index(line)+1
    return i<len(group) and bool(_scope_pair(line,group[i]) or re.match(
        r"^(?:每(?:位同学|[人组桌队])(?:有|限|可|须|只能|至多|最多|至少)|"
        r"第[二三四五六七八九十2-9](?:站|步|段|处|项|次|个地点|个环节|组|遍)|下一站|然后|接着|"
        r"只有|其中|这(?:次|一|些|两)|(?:录音|作品|照片|拍摄|交稿|发言|合影|投稿|分享|展示)(?:只|需|须|前|后)|"
        r"想(?:唱|试|读|录|参加)的|(?:写|读|录|唱|画|做|看|选|交|听)(?:好|完)(?:以后|后|，))",group[i]))


def compact_scene(f, choice, blocks, rule, layout):
    """Allow a *whole*, short scene above logistics, not a detached closing action."""
    rows = blocks.get("正文1", [])
    if (layout not in ("feature","letter") or choice["role"]!="预告" or not rows
            or f.get("past_event") or f.get("deadline") or f.get("credit_check")
            or any(x and x!=f.get("audience") for x in f.get("required",()))
            or rule["sequence"] != ["时地","正文1","报名"]
            or rule["early"].get("时地",1)<2 or ("时地","正文1") in rule["before"]
            or any(s not in f["detail"] or editorial.STEP.match(s) or _PLAIN.search(s)
                   or s.startswith(("-","•")) for s in rows)
            or sum(map(len,rows))>150 or len(rows)>7
            or re.search("待确认|待定|另行|时间变动|改到|变更", str(blocks["时地"])+f["detail"])
            or any(editorial.LIMIT.search(s) for s in rows)):
        return False
    return bool(choice["line"] or any(_ACTION.search(s) for s in rows))


def retrospect(f,row):
    """Undo one completed nominalisation without changing the actor or extent."""
    if (f["mode"]!="回顾" or row not in f["detail"] or editorial.INTERNAL.search(row)
            or editorial.LIMIT.search(row) or participation.protected(row)
            or any(q and q in row for q in f.get("required",()))):
        return row
    intro=re.match(r"^(?:排练|预演|演出|回放|训练|活动|整理|练习|讨论|核对|复盘)(?:时|中|结束后|开始前)，",row)
    prefix=intro[0] if intro else ""
    m=re.fullmatch(r"((?:[\u4e00-\u9fff]{1,5}组的)?(?:同学们|队员们|大家|社员们|成员们|学员们|同学|队员|社员|老师|学员|参与者|参加者))"
                   r"(?:对|针对)([\u4e00-\u9fff]{2,22})进行了"
                   r"(测量|比较|讨论|复盘|标记|回放|检查|调整|测试|记录|介绍|朗读|翻译|回听|试听|回看|采访|拍摄|核对|试读|整理)。",row[len(prefix):])
    if not m or re.search("仅|只|不|未|另|其他|每|除了|让|由|请|随后|第一|第二",m[1]) or re.search("只|拟|如果|尚|是否|未|不|进行|之后|之前|时又|随即|怎么|能否|以及|的情况|的过程|负责|先后",m[2]):
        return row
    return prefix+m[1]+m[3]+"了"+m[2]+"。"


def familiar(f, row):
    """Turn short, labelled planning clauses into reader copy without adding a step."""
    if f["mode"]=="回顾":
        return retrospect(f,row)
    # Retain a provisional location as provisional. This is not a
    # confirmation, and an official or verbatim draft never calls familiar.
    tentative=re.fullmatch(r"本次活动拟在([\u4e00-\u9fff]{2,14})集合(后(?:分[一二两三四五六七八九十]队)?出发)?。",row)
    if (tentative and f["mode"]=="预告" and row in f["detail"] and
            not any(q and q in row for q in f.get("required",())) and
            not re.search("不|若|如|视|待|另|或|确认|具体|以|提前|须|需",tentative[1])):
        return "暂定在"+tentative[1]+"集合"+("，再"+tentative[2][1:] if tentative[2] else "")+"。"
    if (row not in f["detail"] or f["mode"]!="预告" or not row.endswith("。")
            or _PLAIN.search(row) or editorial.STEP.match(row) or len(row)>65
            or any(x and x in row for x in f.get("required",()))
            or editorial.INTERNAL.search(row) or editorial.LIMIT.search(row)
            or _SCOPE.search(row) or participation.protected(row)):
        return row
    if any(_scope_pair(row,s) for s in editorial.sentences(f["detail"].partition(row)[2])[:1]):
        return row
    # Keep the acting group, action and live setting together.
    show=re.fullmatch(r"((?:[\u4e00-\u9fff]{1,5}组的)?(?:老师|师傅|讲解员|教练|社员|助教|队员|指导员))将进行"
                      r"((?:固定|揭取|拆解|调试|安装|修补|清洁|打磨|使用|更换|编织|装订|制作|修复|操作|调整|装填|裁切)"
                      r"[\u4e00-\u9fff]{2,8})的现场(演示|示范)。",row)
    if show and not re.search(r"如果|假如|若|视情况|让|由|请|随后|可能|计划|曾|原定|是否|禁止|留意|之后|以前|之前|环节|练习|步骤|课程|方法",row):
        return show[1]+"将现场"+show[3]+show[2]+"。"
    # Only use these connectors when the material names both consecutive steps.
    line = row
    if _SEQUENTIAL.match(row):
        pairs=re.findall(r"((?:第一个?环节，)[^。]+。)(第二个?环节，[^。]+。)|"
                         r"(首先，[^。]+。)((?:其次|随后)，[^。]+。)",f["detail"])
        steps=[s for pair in pairs for s in pair if s]
        if (row in steps and len(steps)==2
                and len(re.findall(r"(?:^|。|\n)(?:第[一二三四五]个?环节|首先|其次|随后)，",f["detail"]))==2
                and not re.search("随机|任选|二选一|顺序不限|同时|分会场|平行|可跳过",f["detail"])
                and not any(_SCOPE.search(s) or participation.protected(s) or editorial.LIMIT.search(s)
                            or editorial.INTERNAL.search(s) or _PLAIN.search(s) or len(s)>65
                            or any(q and q in s for q in f.get("required",())) for s in steps)):
            line = _SEQUENTIAL.sub("",row)
    line = re.sub(r"^本次活动将邀请(?=[^。，]{1,15}(?:示范|演示|介绍|分享|讲解))","我们将邀请",line)
    line = re.sub(r"^由([^。，]{1,10})(?:将|把)([^，。]{1,12})(装入|放入|寄给|交给|封入|贴到|印在)",
                  r"\1会把\2\3",line)
    line = re.sub(r"^为丰富(?:同学们的)?校园(?:文化)?生活，现面向","面向",line)
    intro = ""
    if line.startswith("活动开始后，"):
        intro, line = "开场后，", line[len("活动开始后，"):]
    # A stated setting and one task. No person, deadline or permission
    # may disappear when replacing the formal "将在…内进行…".
    action = reader_caption.setting(line)
    if action:
        return intro+"你会在"+action[1]+("里" if action[2] else "")+action[3]+"。"
    task = reader_caption.chosen_task(line)
    if task:
        action = task[3]
        end = "，给它"+action if action in ("配音","配乐","填色") else "来"+action
        if action=="写生":
            return intro+"写生时，你可以"+("自己" if task[1] else "")+"挑"+task[2]+"。"
        return intro+"你可以"+("自己" if task[1] else "")+"挑"+task[2]+end+"。"
    # Reorder a closed set of nominal phrases. Avoid a general inversion
    # (e.g. 参与者信息采集 is neither a task nor the participant's own choice).
    shared = re.fullmatch(r"(同学们|大家|参与者|参加者)将分组进行(声音|照片|图像|树叶|标本|素材)采集，"
                          r"并在活动结束时进行(交流分享|交流|展示|讨论)。",line)
    if shared:
        end="交流" if shared[3]=="交流分享" else shared[3]
        # A separate choice of whether to share must never become mandatory.
        if shared[3]=="交流分享" and not re.search("是否分享|自愿分享|可以不分享",f["detail"]):
            end=shared[3]
        return intro+"大家会分组采集"+shared[2]+"，活动结束时再"+end+"。"
    if line.startswith(("参与者根据","参加者根据")):
        line = line[3:]
        # Only an actual letter or postcard can be read before writing back.
        line = re.sub(r"^根据([^，。]{1,10}(?:来信|明信片))写(?=一)",r"读读\1，写",line)
    if line.startswith(("参与者可","参加者可")) and line not in f["detail"]:
        return row
    return intro + in_person(f,line)


def observing(row, role):
    """Resolve an implicit actor only when the next sentence names the
    person, repeats the same verb and explicitly prohibits audience use.
    Keep the original restriction intact. Never infer a result.
    """
    task = re.fullmatch(r"(转动|调节|移动|推动|拉动|打开|关上|切换|旋转|按下|拨动|拆开)([^，。！？；：]{2,15})，((?:比较|对比|观察|留意|看一看|看看|听听)[^，。！？；：]{2,22}。)", row)
    if not task or re.search(r"不要|如[果何]|若|不得|只有|才能|禁止|先|再|[“”「」]",row):
        return row
    actor = re.fullmatch(r"(讲解员|指导老师|老师|技术员|演示员|带队老师|场务|社员)负责"
                         +task[1]+r"[^，。！？；：]{1,14}，(?:观众|参加者|参与者)(?:不能|不得|不可)(?:操作|上手|动手)。",role)
    return actor[1]+task[1]+task[2]+"时，"+task[3] if actor else row


def joined_lesson(f,group):
    """Let an item being shared describe the lesson, preserving the full division of labour."""
    if (len(group)<2 or group[0]+group[1] not in f["detail"] or
            any(s and s in group[0]+group[1] for s in f.get("required",()))):
        return group,False
    what=re.fullmatch(r"(?:本次|本场|这次)(?:体验课|公开课|课程|练习)的内容为"
                      r"([\u4e00-\u9fff]{2,4}和[\u4e00-\u9fff]{2,4})。",group[0])
    how=re.fullmatch(r"((?:两位同学|两人|每两人|二人)共用一[\u4e00-\u9fff]{2,6})，"
                     r"((?:一个人|一人|一位同学)[^。]{2,16}，(?:另一个人|另一人|另一位同学)[^。]{2,35}。)",group[1])
    if (not what or not how or _SCOPE.search((group[0]+group[1]).replace("一只","")) or
            re.search("另[有需]|可|原定|或者|自愿|抽取|两选一|选择|禁止|登记|涉及|安全|授权",what[1]+how[1])):
        return group,False
    return [what[1]+"，"+how[1]+"。",how[2],*group[2:]],True


def linked_steps(f,group):
    """Compress only adjacent, explicitly numbered steps of the same task.

    Accept verb-initial clauses only. Two job titles or two alternatives
    do not imply an itinerary.
    """
    if f["mode"]!="预告" or len(group)<2:
        return group,False
    count=3 if re.fullmatch(r"(?:本次|本场|此次)?(?:体验)?活动(?:主要|将)?(?:共)?分为(?:以下)?两[个]?环节。",group[0]) else 2
    segment="".join(group[:count])
    if (len(group)<count or segment not in f["detail"] or _PLAIN.search(segment)
            or _SCOPE.search(segment) or editorial.INTERNAL.search(segment) or editorial.LIMIT.search(segment)
            or participation.protected(segment) or any(x and x in segment for x in f.get("required",()))
            or len(re.findall("第[一二三四五六七八九十]+个?环节",f["detail"]))!=2
            or re.search("顺序不限|不分先后|不分顺序|两条路线|可选|自选|任选|任意|二选|选一|随机|任一|平行|同时|分会场|选择其中|可跳过|可交换|取消|暂停|原定|改为|暂缓|延期|调整顺序",f["detail"])):
        return group,False
    parts=[]
    for no,row in zip("一二",group[count-2:count]):
        m=re.fullmatch("第"+no+r"个?环节是((?:把|将|在|从|沿着|用|给|往|为|到|画|找|读|写|挑|试|围绕)[\u4e00-\u9fff]{4,21})。",row)
        if (not m or re.search("是否|如何|怎么|由|自行决定|须|可|老师|社员|嘉宾|负责|而是|或者|需要|获得|演示|示范|讲解|志愿者|队员|招募|领取|交回|上交|^将[由会]|^为了|再去|首先|最后|先后|假如|若|如果|各自|分开|临时|暂停|取消|暂时|需先|由谁|别人来|作为示范",m[1])):
            return group,False
        parts.append(m[1])
    return ["先"+parts[0]+"，再"+parts[1]+"。",*group[count:]],True


def shared_work(f,group):
    """Remove a redundant announcement around an explicit two-person division."""
    if len(group)<2 or f["mode"]!="预告":
        return group,False
    span=group[0]+group[1]
    first=re.fullmatch(r"(?:本次|本场|此次)?活动(?:将)?采用两人合作的方式。",group[0])
    tasks=re.fullmatch(r"(?:两人中的)?一人([\u4e00-\u9fff]{3,20})，另一人([\u4e00-\u9fff]{3,20})。",group[1])
    if (not first or not tasks or span not in f["detail"] or editorial.INTERNAL.search(span)
            or _SCOPE.search(span) or participation.protected(span) or editorial.LIMIT.search(span)
            or re.search("任选|职务|备选|组队方式|原定|改为|原则上|如果|视情况|也可以|三人|单人完成|或者|自由选择",f["detail"])
            or any(x and x in span for x in f.get("required",()))):
        return group,False
    return ["两人一组。一人"+tasks[1]+"，另一人"+tasks[2]+"。",*group[2:]],True


def spoken_paragraphs(f, group, *, short=False):
    """Join a short second qualification to the statement it explains.

    Only join a pair from the same input paragraph. Authored sections, list
    items, fact rows, quotes and the first line of a promoted block stay put.
    """
    lines, changes = [], 0
    for transform in (joined_lesson,linked_steps,shared_work):
        group,pair=transform(f,group)
        if pair:
            changes+=1
            break
    previous = ""
    for i,raw in enumerate(group):
        edited=familiar(f,raw)
        if (i+1<len(group) and edited==raw and raw+group[i+1] in f["detail"]
                and not any(x and x in raw for x in f.get("required",()))):
            edited=observing(raw,group[i+1])
        if edited!=raw:
            changes+=1
        if previous and previous+raw in f["detail"] and contrast(previous,raw):
            lines[-1]+=edited
            changes+=1
            previous=""
        elif (not short and previous and lines and previous+raw in f["detail"] and len(previous+raw)<=42
                and previous.endswith("。") and raw.endswith("。")
                and not _PLAIN.search(previous+raw)
                and not editorial.STEP.match(previous) and not previous.startswith(("-", ">", "•"))
                and re.fullmatch(r"(?:也可以|也能|还可以|可只|可以只|不要求|不需要|没有.{0,6}也能|零基础也可|寄出前|提交前).{1,22}。",raw)
                and not re.search(r"名额|截止|报名|延期|费用|替补|取消|材料|资格|请带|自备|时间|地点|遇雨",previous+raw)):
            lines[-1]+=edited
            changes+=1
            previous=""
        else:
            lines.append(edited)
            previous=raw
    return lines, changes
