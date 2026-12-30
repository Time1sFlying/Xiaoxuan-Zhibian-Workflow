"""New prose around verified facts with at most one selective repair request."""
import json
import re

from . import (campus_flow, claim_check, copy_cards, editorial, elaboration, guidance, guided_draft,
               participation, reader_line, section_copy, plan_pages)

VERSION="sqtp.club.v1"
REVISION="局部返修"
_TOKEN=re.compile(r"@[1-9]\d{0,2}")
_ACTION=re.compile(r"授课|演示|示范|演讲|朗诵|合唱|讨论|试[吃做用]|实操|讲座|抽签|颁奖|分享会|路演|展览|签到|打卡|拍照|合影|伴奏|上台|答辩|彩排")
_RIGHT=re.compile(
    r"可自[备带]|自愿|不必|必须|务必|自[备带]|仅限|凭[票证]|不允许|不能[带进]|一律|有资格|全校|无需报名|不(?:用|必)报名|报名即可|"
    r"记得[带交]|人手|送出|赠[品送]|补贴|免费|免票|抽奖|奖品|证书|礼品|奖励|加分|扣分|名额|学分|允许|自行[报带]|"
    r"只[能可]|(?<!舍)不得|不许|取消资格|弃权|报名截止|提前入场|对外公开|公开发表|公开发布|上交|录播|直播|不得外传|手把手")
_COUNT=re.compile(r"\d+(?:[.：:]\d+)?|[两二三四五六七八九十百千]+(?:门|位|人|场|小时|分钟|名|张|组|课|日|号|天|次|件|份|本|队|篇|轮|元|分)")
_HYPE=re.compile(r"火热来袭|燃爆|热血沸腾|不见不散|等你来|期待你的到来|重磅|干货满满|点燃.{0,8}激情|"
                 r"赋能|不容错过|圆满落幕|精彩绝伦|华丽绽放|一场.{0,14}盛宴|心动不如行动|还在等什么|"
                 r"收获满满|解锁.{0,12}(?:新|无限)|快来报名|快来参加|心灵的洗礼|青春的华章")
_MEMO=re.compile(r"^(?:为(?:了|进一步|丰富|激发|促进|增强|提升|提高|营造|引导|贯彻)|"
                 r"本次活动(?:旨在|意在|围绕|以.{0,10}为主题|共分)|活动目的|按照.{2,15}(?:要求|部署)|值此)")
_RECORD=re.compile(r"掌声|欢呼|笑声|哄堂大笑|泪水|激动|感慨|一致好评|反响热烈|纷纷表示|大家都|全场|"
                   r"座无虚席|夺冠|冠军|获胜|打破纪录|比分|逆转|齐声|首次|第一次|曾经|去年|上一届|上一次")
_NOQ=re.compile(r"陈述句|无问号|[不无别勿禁].{0,5}问|不[要用].{0,6}疑问")
_RESULTS=re.compile(r"比分|获胜|夺冠|冠军|决赛|战报|胜出|领先|追平|反超|获奖|晋级")
_TIPS={
    "征集":"从题目能用哪种媒介来表现切入，给读者一个创作思路。除非材料明确，不暗示旧作或已发表的作品能直接参赛。交稿、评选、结果分开，若有署名和文件名两项都保留。",
    "比赛":"开头挑一个会影响参赛决定的疑虑，下一段给有出处的答案。赛程、选手要求和签到分清，不把选手、观众和裁判混在一起。",
    "体验":"从同学真正能观察或接触的一件东西切入，动作之后说看见什么。避免替读者诊断、教育、许诺放松或疗效。不能从活动菜单推断全部必做或随意挑选。",
    "讨论":"从身边一个可讨论的问题写起，交代意见怎样被收集、怎样走到下一步。区分自愿发言和全员要求，不能预告提案已被采用。",
    "志愿招募":"题目必须让人一眼看出是志愿者招募，别写成招运动员、招观众或征集作品。先让读者判断能否排出时间，"
               "紧跟岗位做什么，再放培训、资格和录取。排班和报名是两套时间。标题若问工作内容，开头先回答任务。",
    "招新":"从新人真正会做的一件事写起，再说明岗位差别。把是否限专业、需要什么经验、可否兼报分别讲清，缺资料就留给主办方核实。",
    "游园与市集":"按第一次来的同学会怎样逛来写，从一个可以交换的物件或摊位开头。摊主进场和观众开场、集章和领奖的条件要分清。不要把招募和游玩写在一起。",
    "手作":"从材料哪里要改、哪里舍不得动写起，下一段挑一处手上的动作。不要凭活动名增添工具或技法。原料来源、可否替代、成品能否带走只用已核实说明。",
    "战报":"先把可核对的赛果讲清。选一个有记录的转折，按记录还原顺序。比分、轮次、球员与队伍不能互换。结果未知就不下结论。",
    "回顾":"从有记录的现场动作起笔。写清发生了什么变化或留下了什么，不从策划推断到场人数、反应或成果，不用报名结尾。",
    "日常":"从本期一个物件、问题或作品说起，展开一个值得停留的细节。栏目名称、期号和下期安排须有依据，不套用活动招募。",
    "通知":"开头先交代受影响的读者与具体变动，紧跟仍有效的内容和下一步。不可把原安排与新安排对调。"
}


def genre(f):
    topic=f["name"]+"\n"+f["detail"]
    if f["mode"]=="回顾":
        return "战报" if _RESULTS.search(topic) or copy_cards.SCORE.search(topic) else "回顾"
    if f["mode"]=="通知":
        return "通知"
    if copy_cards._STAFF.search(f["name"]):
        return "志愿招募"
    if re.search(r"招新|纳新|招募新|新社员|招收会员|加入我们|社团面试|招募.{1,8}(?:成员|志愿者)",topic):
        return "招新"
    if re.search("征稿|征集作品|作品征集|投稿|交稿|作品要求|上交",topic):
        return "征集"
    if re.search(r"游园会|嘉年华|摊主|摆摊|地摊经济|旧物交换|跳蚤市场",topic) or "市集" in f["name"]:
        return "游园与市集"
    if re.search(r"工作坊|手作|剪纸|绘制|编织|拼贴|拓印|装帧|旧衣改造",topic):
        return "手作"
    if re.search(r"训练营|身心素质训练|正念|心理促进|减压|生物反馈|团体辅导",f["name"]):
        return "体验"
    if re.search("协商|提案|讨论会|议事会",topic):
        return "讨论"
    if re.search("赛程|比赛|竞赛|初赛|决赛|晋级|组队|选手|评分",topic):
        return "比赛"
    if re.search(r"栏目|每周|每月|第.{1,4}期|日常|书单|一周一|推介|荐书|每日",f['name']) and not re.search("报名|现场|入场|工作坊|招募",topic):
        return "日常"
    return "预告"


_PLAN=re.compile(r"策划[书案]|预计|拟(?:于|在|定|邀|安排|举办)|届时|敬请|诚邀|欢迎.{0,7}(?:参加|到场|报名)|"
                 r"将(?:由|于|在|会|进行|举办|分为|举行|组织|安排|邀请|设置|带来|提供|展出|发放|颁发)|活动目的")
_ACTUAL=re.compile(r"已(?:经|于|完成|结束|举行|举办|收集|征集|入选|录制)|举办了|进行了|分享了|做了|进行了|"
                   r"了[，。]|现场记录|实到|到场人数|顺利(?:结束|举办)|落下帷幕|圆满(?:结束|举行)|告一段落|"
                   r"完赛|赛后|当晚|获胜|战胜|夺冠|最终|收到了|留下了|回放|回忆|赛果|复盘|"
                   r"(?:共计?|已|实际|累计)(?:筹得|募得|筹集到|售出|发放了?|签署了).{1,24}(?:元|份|件|册|本|协议|备忘录)")


def needs_record(f):
    """A plan alone is insufficient to report what happened."""
    if f["mode"]!="回顾":
        return False
    material=guided_draft.public_lines(f["detail"])
    sentences=[c for line in editorial.sentences(material) for c in re.split(r"[，,；;]",line)]
    return bool(_PLAN.search(material)) and not any(
        not _PLAN.search(s) and (_ACTUAL.search(s) or copy_cards.SCORE.search(s)) for s in sentences)


def public_scope(f):
    """Reject a mixed application form. Separate a crew timetable from the invitation."""
    if f["mode"]!="预告" or re.search(r"志愿者招募|招募志愿者|工作人员招募|招募工作人员",f["name"]):
        return f,False
    lines=f["detail"].splitlines()
    span=plan_pages.staff_range(lines)
    if not span:
        return f,False
    n,end=span["line"],span["end"]
    crew="\n".join(lines[n-1:end])
    if plan_pages._STAFF_ROLE.search(f.get("signup","")) or (
            f.get("deadline") and f["deadline"] in crew and f["deadline"] not in "\n".join(lines[:n-1])):
        raise ValueError("普通参与与志愿者招募的报名信息混在一起。请先核对本稿面向的对象、入口和截止时间。")
    remain=lines[:n-1]+lines[end:]
    if not any(t.strip() for t in remain):
        raise ValueError("招募资料中没有独立的参加说明，请先区分来宾与志愿者。")
    return dict(f,detail="\n".join(remain)),True


def public(f):
    """Exclude event IDs, profiles and private material, including on revision."""
    f,_=public_scope(f)
    subset={k:v for k in ("mode","name","account","audience")
            if (v:=f.get(k)) and guided_draft.public_lines(v)==v and not copy_cards._EMBARGO.search(v)}
    lines=guided_draft.public_lines(f["detail"])
    def normalized(line):
        line=re.sub(r"^(?:报名方式|报名入口|报名时间|报名截止|截止时间|参与方式|参与对象|活动对象)[：:]","",copy_cards._clean_start(line))
        return re.sub(r"[\s。；]+$","",line)
    fixed={normalized(f[k]) for k in ("signup","deadline","audience") if f.get(k)}
    subset["detail"]="\n".join(line for line in lines.splitlines() if (
        not copy_cards._EMBARGO.search(line) and normalized(line) not in fixed
        and not (f.get("deadline") and f["deadline"] in line and
                 re.fullmatch(r"(?:(?:报名时间|报名截止)[：:](?:即日起至|截至)?|报名(?:请|须|需)?(?:在|于)?)"+re.escape(f["deadline"])+r"[。；]?",copy_cards._clean_start(line)))))
    if f.get("past_event"):
        subset["past_event"]=True
    if not subset["detail"] or not subset.get("name"):
        raise ValueError("可公开的名称或内容不足，请先核实。")
    return subset


def _json(value):
    return json.dumps(value,ensure_ascii=False,separators=(",",":"))


def guide(f,cards,style="",reference=None):
    role=genre(f)
    directions=[_TIPS[role]] if role in _TIPS else section_copy.instruct(f["detail"])[:2]
    if role=="战报" and re.search("评分|评审|评委|评选|论文|答辩|展示|计分",f["detail"]):
        directions=["把现场过程和评奖分开。按发生顺序写作品、表演或比赛的变化，再写实际评选依据，最后交代结果。"
                    "不要把一个环节领先的队当成总冠军。多项活动用一处小标题转场。"]
    directions.extend(campus_flow.content_brief(f))
    if f["mode"]=="回顾" and len(set(re.findall(r"高中生|中学生|大学生|本科生|研究生|小学生|小朋友|支教队员|家长",f["detail"])))>=2:
        directions.append("几组人一起活动时，先点明谁设计或教，谁动手。上一段换了主语，下一段请重新写明行动的人，别让‘他们’指错。")
    if f["mode"]=="回顾" and re.search("剧场|演出|演唱会|舞台",f["name"]+f["detail"]) and re.search("效果|布景|配饰|服装|道具|字幕|改编|歌词|译词",f["detail"]):
        directions.append("把作品本身与制作过程分开。可从一种舞台效果怎样实现写起。没有说是谁做的，用物件作主语。"
                          "只把有明确分工的部分归给相应的人。首场演出的范围和限定照原文，不推断选曲、选剧或改编的时间。")
    if role=="回顾" and re.search("展位|展区|站点|闯关|关卡|工作坊|嘉年华|游园",f["name"]+f["detail"]):
        directions.append("沿一条实际的参观路线或一件作品的变化展开。用一处地点带出一项体验，不要挪用别的楼层、展位或参与人。"
                          "开头给读者一个全貌，结尾让人看见最后发生的动作。只写材料有记录的先后顺序。")
    if (f["mode"]=="预告" and re.search("达标|挑战|记录|纪录|限量|答对|通关|集满",f["detail"])
            and any(copy_cards._BENEFIT.search(line) for c in cards for line in c.evidence)):
        directions.append("资格与对应奖励放在一起。若还比名次或纪录，要分清两类条件。不能把有机会、限量、自愿改成保证。")
    if f["mode"]=="预告" and copy_cards.MULTIPLE.search(f["detail"]):
        directions.append("兼报资格由原条件完整说明。不能拿两个具体项目举例问答，或把‘时间不冲突’说成‘能一起报’。"
                          "给读者一个挑选项目的具体角度。排期未定时不推断选择结果。")
    if f["mode"]=="回顾" and copy_cards._RESULT_FACT.search(f["detail"]):
        directions.append("固定段里的名次、人数、金额或成果要和相应现场放在一起。不同群体分别交代，不求和。"
                          "写到双方签约，先说明双方是谁。请保留已完成与拟进行的时态区别。并列环节没有先后证据就并列写。")
    if f["mode"]=="预告" and re.search(r"联席会|[上传递]交.{0,28}报名表|合唱.{0,18}人数|(?:前|截止).{0,12}伴奏",f["detail"]):
        directions.append("把交材料、赛前会议和上场比赛分开。每个要求写清执行的人，不把领队或教练的任务派给所有队员。")
    rules=[
        "你在校内公众号值班。先确定读者，再找这篇值得他看下去的一件事。标题说的看点，前两段就写到。"
        "题目已经问过，第一段先给答案。摘要写同一件事的新细节，别重复首句。海报副句最多14字，换一个角度。",
        campus_flow.role_instructions(f),*directions,
        "一段讲完一件事。把动作、遇到的限制和随后的变化写在一起。材料充分时可写三到六段、两三百字，"
        "只有一处可靠细节就短写。换人、换场、换任务才分节。把 ## 小标题 单列一项，短稿可以不用。"
        "别给每句话配标题，不虚构摆放位置、观众反应和参与者动作。删掉指挥读者看听想的空话、凑篇幅的提问和赞美。",

        "材料只供核实。不要增添时间、数字、规则、地点、设备、嘉宾、引语、往届经历或承诺。"
        "系统另排活动全名、日期、地点、面向对象、报名入口、署名和试稿提示，不在正文重复这些栏目或写往期说明。"
        "标题和海报用具体名词或动作，避免人数、数字、赛果和绝对结论。只用一次疑问开场。"
        "写动作时用直接自然的动词，避免无意义的一个、一种、一场等量词。海报副句在一行内表达。"
        "小标题只提示下段内容，避免通知、征集、福利、学分、领取、报名、免费等字眼。"
        "事实没有讲清时不要猜。不能把签到、加分、获奖或公开发表的条件写成人人都能享有。"
    ]
    sample=dict(title="推文题目",title_options=["另一个角度"],summary="一句具体摘要",poster="海报副句",
                body=["开头","## 小标题","承接开头的段落"])
    if cards:
        rules.append("下方是已核对的内容。把每个 @编号 原样作为 body 单独一项，放到合适的位置，每项一次。"
                     "系统用本地原句替换编号。带节题的内容前面不用再加同义标题。条件和具体数字不要另外转述。"
                     "若答案在固定段，问题后立刻排该段。前因和后果放在同一节。原文中未编号但能让人理解条件或结果的事实也要写清。"
                     "固定段前的节题用名词概括，不能概括为新承诺。几个条件共同说明一件事时合用一个节题。"
                     "若总活动含多个时段，先讲清每段在做什么。若固定段已能讲完整件事，只需合适的题目、摘要和段落顺序。")
        sample["body"]=["开头","和读者有关的具体细节"]+["@"+str(i+1) for i in range(len(cards))]
    if reference and reference.get("short") and not reference.get("features"):
        rules.append("使用旧稿的短段节奏。一段一件事，按意思停顿。")
    if f.get("past_event"):
        rules.append("本次按过往材料复原当时的写法。不催报名、不用相对日期，不要写“往期活动预告”等字样。")
    if f["mode"]=="回顾":
        rules.append("开场选一个真正发生过的动作，把记录中不同人的职责和选择说清。现场中途改变计划的，讲清实际做了什么。"
                     "若有固定赛果或人数段，保留编号，标题和正文其他位置不再重复。资料中没有出题、得分、获奖或到场人数则不要编。")
    if any(tag in (reference or {}).get("features",[]) for tag in ("现场片段","轻开场","过程叙述")):
        rules.append("旧稿节奏优先于建议段数。时地、报名、现场条件和实际结果仍按本次记录保留。")
    if f["mode"]=="预告":
        rules.extend(elaboration.brief(f["detail"],style))
        sample["details"]=[]
    if style:
        rules.append("语气偏好只影响写法 "+_json(style[:280]))
    table={"@"+str(i):list(c.rows) for i,c in enumerate(cards,1)}
    # Do not pay twice for a long list of conditions. The table retains the
    # public wording. Adjacent context and ordering remain in the brief.
    reduced=f["detail"]
    for i,card in enumerate(cards,1):
        for line in card.evidence:
            if len(line)>=16 or line in reduced.splitlines():
                reduced=reduced.replace(line,"@"+str(i),1)
    reduced=re.sub(r"(?m)^(@\d+)(?:\n\1(?=\n|$))+",r"\1",reduced)
    return "\n".join(rules+["只交一个 JSON 对象，不要代码块。数组每项只放一段。",_json(sample),
                         "已核对的固定段",_json(table),"公开材料",_json(dict(f,detail=reduced))])


def _words(text):
    chars=re.sub(r"[\W_]+","",text)
    return {chars[i:i+2] for i in range(len(chars)-1)}


# Treat a rule as a relation, not a bag of nouns and numbers. Even when
# every word appears somewhere in the plan, the operative sentence must
# remain true as a whole, including exclusions and voluntary actions.
_DIRECTIVE=re.compile(
    r"务必|不必|必须|只要|一律|未到|迟到|弃权|都得|都要|均[需须要得可]|只[收交许限招需能可]|不[可许]|"
    r"不[得能带]|不[用要需].{0,5}(?:交|写|准备|签|出示|买|带|记名|参加|报|贴|领取|发言)|无[须需]|不署名|免[费票交于]|不允许|禁[用止]|不得|强制|限定|仅[限可能]|至少|至多|"
    r"最多|最少|上限|下限|限[报投交收]|\d+\s*(?:个|名|组|张|人|例|门|日|号|月|分钟|时|份|次|元|分|[:：]\d)|"
    r"签到|签退|凭[票证]|不限|不用交|自备|自带|另行|代[交领]|改期|改到(?=.{0,8}(?:\d|周|星期|路|室|楼|门|场|馆|厅|校区))|延期|推迟|"
    r"提前(?:(?:半|几|一刻|[一二三四五六七八九十百\d]+(?:个)?)(?:分|日|天|时|小时)|至|于|到|[，、]?延后)|公开(?:展示|发布)|保密|非公开|"
    r"(?:须|(?<!舍不)得|需|要求|安排(?!放在)|(?<!邀)请|限|可免|可以不|可不).{0,6}(?:上台|发言|提供|朗读|录音|分享|演示|合影|打卡|购买|参加|报名|入场|带稿|脱稿|兼报|签字|署名|拍照)|"
    r"(?:颁发|送给|领取|赠品|礼品|奖品|获赠|均可获|人手一|(?:就|都|即|还能|可)(?:可|能|以|直接|免费){0,3}(?:拿|领|送|得|获|带走))|"
    r"由.{1,15}(?:准备|提供|支付|承担|发放|代办)|收下|采纳|一定能|保证|包教|统一发")
_APPROVAL=re.compile(r"(?:答应|承诺|允许|授权|取消|不再|免去|有权|一经|承办方|主办方|赞助|"
                     r"集体|共同|必须|应当|开放|补签|额外|禁止|取消资格|无需|入选|改为|截止|一概|同意|参与者可)")
_SENSITIVE=re.compile(r"台上|上台|签到|签退|条件|稿|证件|文件名|照片|课程|报名|限额|投稿|获奖|时间|地址|人员|入口|候补|入场|资格|署名|自带|器材|角色|转发|个人|全体|费用|队员|身份证")


def _rule_error(value,f):
    def normalize(t):
        return re.sub(r"[\s，,、。！？；;]","",t)
    exact={normalize(copy_cards._clean_start(s)) for s in editorial.sentences(f["detail"])}
    for sentence in editorial.sentences(value):
        t=normalize(sentence)
        if not t or t in exact:
            continue
        # The character 得 inside 舍不得 is not an obligation. Only a
        # descriptive question may relax 能不能, never an access condition.
        probe=t.replace("舍不得","舍得")
        probe=re.sub(r"能不能(?=(?:从.{0,12})?(?:看|读|听|想|认|分辨|找到|说出))","能否",probe)
        if (_DIRECTIVE.search(probe) or copy_cards._OUTCOME.search(t)
                or (_APPROVAL.search(t) and _SENSITIVE.search(t))):
            return "数量、权限与时间由原文整句保留，另写一个观察"
        if re.search(r"不.{0,3}(?:带稿|脱稿|操作|上台|签到|入场|分享|交稿|署名)",t):
            return "参与要求的正反含义需要核对"
    return ""


def check_line(value,kind,f,style):
    """Reasons are static, safe to log and safe to show to a second writer."""
    if not isinstance(value,str) or not value.strip() or len(value)>480 or re.search(
            r"[\n\r<>@{}\[\]]|https?:|www\.|(?:微信|QQ)号|^[-*#>]",value):
        return "格式不适合直接发布"
    if f["mode"]=="预告" and campus_flow.unverified_completion(value,f["detail"]):
        return "原文只说会准备，未确认已经完成"
    if f["mode"]=="预告" and copy_cards.MULTIPLE.search(f["detail"]):
        if re.search(
                r"(?:报了?|参加了?|选了?).{1,18}(?:还能|还可|也能|也可|又能|再报|再选|又报|一起报)|"
                r"(?:与|及|和|、|跟).{1,16}(?:一起报|同时[报参选]|都[可行能报]|都能参加|兼报)|"
                r"^(?:可以|当然|没问题|能|行|完全可以|是的|放心报)[。！!，,]|"
                r"(?:可以|能够|支持|尽管|允许|随便|都能|放心|当然能|同时|放心大胆地).{0,8}(?:兼报|连报|同时[报选参]|一起[选报参]|报[两多几]个?项)|"
                r"兼报.{0,12}(?:没问题|随便|都行|不受限)|不限项|不会撞场|不会冲突",value):
            return "不能用兼报通则推断具体项目能否同报。只写如何选一个项目，兼报限制保留原句"
    if (kind=="title" and f["mode"]=="预告" and "志愿者" in f["name"]
            and copy_cards._STAFF.search(f["name"]) and not re.search("志愿者|志愿服务|志愿岗|志愿招募",value)):
        return "标题要让读者看出是志愿者招募，不能只写一项工作"
    if kind=="poster" and len(value)>14:
        return "海报副句超过十四字"
    if kind=="heading" and not section_copy._safe_heading(value):
        return "节题需要一个具体动作或物件"
    if guided_draft.internal_line(value,f["detail"]):
        return "含内部或个人信息"
    source=f["detail"]+"\n"+f["name"]+"\n"+f.get("audience","")
    if f["mode"]=="回顾":
        if re.search(r"将(?:会)?(?:捐|交付|交给|转交|转入|赠|拨付|汇)|拟(?:向|捐|用于|转交)",source):
            if re.search(r"已(?:经)?.{0,12}(?:捐|交付|交给|转交|转入|赠|拨付|汇)|(?:捐赠|交付|捐给|赠予|转交|汇入|转入)了|善款.{0,12}(?:到账|送达|捐至|汇入|转入)",value):
                return "不能把计划交付的款物写成已经到账或已经交付"
        # Looking at a reading is not proof of who was measured. Compare
        # ownership of the specific measurement, not other nearby possessions.
        metric=r"心率|脉搏|血压|体温|血氧|肺活量|反应时长|测试成绩|体测成绩|测评结果|测试结果"
        owned=r"(?:自己|本人|个人|各自|每个人|同学们?|学生们?|他们|她们|自[身己]|各人)的?(?:实时|现场|当前|当日|平均|即时)?"
        for m in re.finditer(owned+"("+metric+")",value):
            if not re.search(owned+re.escape(m[1]),source):
                return "资料没有说明读数或成绩属于谁，保留所见和所做的事"
        if (re.search(r"(?:同学|社员|成员|演员|同学们|大家|队员|学生).{0,35}(?:做出|造出|制造|呈现|营造|实现).{0,12}效果",value)
                and not re.search(r"(?:同学|社员|成员|演员|大家|队员|学生)[^，。；]{0,30}效果|效果由.{0,9}(?:同学|社员|成员|演员|大家|队员|学生)",source)):
            return "效果由谁制作没有明确记录。用场景或物件作主语"
        for pattern in (r"(?:选了|选取了?|选定了?|选中[了的]?|挑选了?|确定了?)(?:剧目|作品|曲目)?[《「]",
                        r"(?:摘自|抄自|选自|改编自|改写自|取自|从.{1,9}(?:摘抄|选摘|摘录))",
                        r"自编自导|自导自演|独自完成|独立完成|首创|原创剧本"):
            if re.search(pattern,value) and not re.search(pattern,source):
                return "资料没有交代作品的选择、创作或摘抄来源，只写有记录的动作"
    if _NOQ.search(style) and re.search("[?？]",value):
        return "指定陈述语气"
    if _MEMO.search(value) or _HYPE.search(value) or editorial.generic_aim(value):
        return "换掉套话，从真实动作或选择说起"
    if len(value)>115 and kind=="body":
        return "段落过长，留一个有用的动作"
    if f.get("past_event") and re.search(r"快来|现[正已].{0,4}报名|扫码|立即|还可以报名|欢迎参加|赶紧|赶快|报名中",value):
        return "不要把往期稿写成当前招募"
    if f["mode"]=="回顾" and re.search(r"报名|扫码|等你来|欢迎|敬请|记得报名|约起来",value):
        return "回顾稿不招募"
    # A noun-only heading may describe the verified rule below. It must
    # neither award anything nor substitute a number or add a new right.
    if kind=="heading" and re.fullmatch(r"(?:参与|参赛|活动|准备|材料|用料|第二课堂|人数|组队|与|及|和|加分|名额){1,5}",value):
        if (("加分" in value and re.search(r"(?:加|[+＋])\s*\d+(?:\.\d+)?.{0,17}分",source)) or
                ("名额" in value and re.search(r"(?:名额|活动人数|团体规模)[：:为共]?\s*\d+人",source))):
            if not ("加分" in value and "名额" in value):
                return ""
    if issue:=_rule_error(value,f):
        return issue
    if f["mode"]=="回顾" and any(s not in editorial.sentences(source) for s in editorial.sentences(value)
                                    if copy_cards.SCORE.search(s)):
        return "涉及赛果请用记录原句，保留队名和结果"
    if value in source:
        return ""
    if any(q not in source for q in re.findall(r"“([^”\n]{2,80})”",value) if q):
        return "引语没有原文依据"
    if any(m[0] not in source for m in _RECORD.finditer(value)
           if not (m[0]=="上一次" and value.endswith("？") and "你" in value)):
        return "不得推断现场反应、往期经历或结果"
    if (any(m[0] not in source for m in _COUNT.finditer(value)) or
            any(m[0] not in source for m in _ACTION.finditer(value))):
        return "活动安排或数量缺少依据"
    if any(m[0] not in source for m in _RIGHT.finditer(value)):
        return "新增了参与条件或承诺"
    for why in (participation.promise_issue(value,source),participation.issue(value,source),
                claim_check.issue(value,source,descriptive=True),
                reader_line.changes_choice(value,source) if f["mode"]=="预告" else ""):
        if why:
            return why
    if (guidance.invented_status(value,source) or
            any(q not in source for q in re.findall("《[^》]+》",value))):
        return "活动状态或作品名称缺少依据"
    return ""


def _read_slots(raw):
    if not isinstance(raw,dict):
        raise ValueError("写手未交回完整稿件")
    body=raw.get("body")
    if isinstance(body,str):
        body=[s.strip() for s in body.splitlines() if s.strip()]
    if not isinstance(body,list) or not 1<=len(body)<=42 or not all(isinstance(r,str) for r in body):
        raise ValueError("缺少可读的正文段落")
    slots={}
    for k in ("title","summary","poster"):
        slots[k]=(k,raw.get(k))
    for n,s in enumerate(body,1):
        s=s.strip()
        kind="body"
        if _TOKEN.fullmatch(s):
            kind="fixed"
        elif s.startswith("## "):
            kind="heading"
            s=s[3:].strip()
        slots["p"+str(n)]=(kind,s)
    return slots


def _redundant(text,f):
    """Drop only full housekeeping sentences which have no editorial content."""
    line=text.strip().rstrip("。！ ")
    if f.get("past_event") and re.fullmatch(
            r"(?:本文[为系]|此[稿文]为)?(?:一篇)?往期(?:活动)?(?:预告|试稿|试排|回顾|资料)(?:，?请勿据此报名)?",line):
        return True
    audience=f.get("audience")
    return bool(audience and line.endswith("面向"+audience) and
                re.fullmatch(r"(?:本次|这次|这场|本场|本期)?(?:“[^”]{1,24}”|活动|比赛|工作坊|交流会|讲座|训练营|游园会|手作|"
                             +re.escape(f["name"])+r")?(?:活动)?面向"+re.escape(audience),line))


def _repeats_card(value,cards):
    """Catch a second, shortened list of actions rather than matching a
    topic in common. Avoid treating a question as its own answer."""
    if not 13<=len(value)<=78 or re.search(r"[?？]|怎样|怎么|为何|能否|多少|哪些",value):
        return False
    tokens=_words(value)
    if not tokens:
        return False
    for card in cards:
        for fixed in card.lines:
            for sentence in editorial.sentences(fixed):
                if len(sentence)<13:
                    continue
                common=tokens&_words(sentence)
                if (len(common)>=11 and len(common)>=.78*len(tokens)
                        and len(common)>=.36*len(_words(sentence))):
                    return True
    return False


def _review(slots,f,style,cards):
    flagged={}
    seen=[]
    questions=0
    source=_words(f["name"]+f["detail"])
    mentioned=False
    for slot,(kind,v) in slots.items():
        if kind=="fixed":
            continue
        why=check_line(v,kind,f,style)
        if not why and kind in ("title","body","heading"):
            if v.count("？")+v.count("?")+questions>2:
                why="提问过密，用观察或回答承接"
            elif kind=="body" and seen and seen[0].endswith(("？","?")) and len(seen)==1 and v.endswith(("？","?")):
                why="标题已经问过，开头先用事实回答"
            elif any(copy_cards._key(v)==copy_cards._key(w) for w in seen):
                why="重复标题或上文"
            elif kind=="body" and len(v)>=18 and guidance.near_echo(v,seen):
                why="同一件事无需重复"
            elif kind=="body" and any(copy_cards._key(v)==copy_cards._key(t)
                    for card in cards for t in (*card.lines,*card.evidence)):
                why="这条条件已经由系统排入，写一处有用的观察"
            elif kind=="body" and _repeats_card(v,cards):
                why="这段与固定段重复。只写原文中尚未交代的动作或结果，无新信息就留空"
            if not why:
                questions+=v.count("？")+v.count("?")
                seen.append(v)
                if kind=="body" and _words(v)&source:
                    mentioned=True
        if why:
            flagged[slot]=why
    if not mentioned:
        first=next((k for k,(kind,_) in slots.items() if kind=="body" and k not in flagged),None)
        if first:
            flagged[first]="请用本次活动独有的物件、作品或动作，避免换个社团也能用"
    return flagged


def _fix(slots,issues,f,style,write):
    # Never echo rejected prose. Other slots and locked clauses have no
    # writable destination, even when a provider returns a whole new article.
    ask={k:{"part":slots[k][0],"reason":reason} for k,reason in list(issues.items())[:5]}
    keep={k:v for k,(kind,v) in slots.items() if k not in issues and kind!="fixed" and len(v)<=115}
    prompt="\n".join([REVISION+"。只修改点名的字段或单段，逐项给新文本，不成稿重写。"
              "标题和节题不带格式，副句不超过十四字。材料仅供核对，不能补出权利、名额、流程、结果或新的参与条件。"
              "一句话不能修好时该项留空。只交一个 JSON 对象，如 "+_json({"changes":{next(iter(ask)):"替换文字"}}),
              "待改项",_json(ask),"上下文",_json(keep),"语气",_json(style[:280]),"公开材料",_json(f)])
    try:
        reply=write(prompt)
    except ValueError:
        return {}
    got=reply.get("changes") if isinstance(reply,dict) else None
    if not isinstance(got,dict):
        return {}
    return {k:got[k].strip() for k in ask if isinstance(got.get(k),str) and got[k].strip()}


def _clean_headings(rows):
    out=[]
    last=""
    for row in rows:
        if row.startswith("## "):
            last=row
        else:
            if last and out:
                out.append(last)
            last=""
            out.append(row)
    return out


_DUTY_HEADER=re.compile(
    r"(?:[（(][一二三四五六七八九十0-9]{1,3}[）)]\s*)?"
    r"(?:因|根据)?(?:本次|本场)?(?:活动)?(?:的)?(?:工作|服务)?需要[，,]?"
    r"(?:现|拟|计划)?(?:面向全校)?招募(?:活动)?志愿者若干名[，,](?:具体|具体安排|岗位|具体岗位|岗位信息)如下[：:。]?")


def _essential_detail(clean):
    """Remove only a redundant roster introduction, never times or eligibility."""
    text=clean["detail"]
    if not copy_cards._STAFF.search(clean.get("name","")):
        return text
    lines=text.splitlines()
    if not any(re.search(r"\d{1,2}[:：]\d\d.+\d+\s*[名人]",s) for s in lines):
        return text
    return "\n".join(s for s in lines if not _DUTY_HEADER.fullmatch(copy_cards._clean_start(s)))


def reserve(f,pinned=()):
    """Rebuild verified statements even if the writer failed before it returned.

    A reduced local summary can omit shifts, quantity bounds and conditional
    rewards. Keep the same public input the writer was allowed to read. Only
    replace an exact, unique span when the verified card has a safer rendering
    (e.g. a removed pointer to a table). Never concatenate an unbound quote.
    """
    try:
        clean=public(f)
    except ValueError:
        return "",[]
    cards=copy_cards.build(clean,pinned=pinned)
    if not cards:
        return "",[]
    body=_essential_detail(clean)
    for card in cards:
        if copy_cards.intact(body,[card]):
            continue
        original="\n".join(card.evidence)
        if original and body.count(original)==1:
            body=body.replace(original,"\n".join(card.lines),1)
    return body,cards


def _title_choice(final,source,body):
    """Prefer one already checked alternative over a copied sentence.
    Keep both when a cut would reduce a qualification. Never invent a title.
    """
    title=final.get("title","")
    options=final.get("title_options",[])
    if not title or not options or not (title.endswith(("。","；")) and len(title)>20):
        return False
    if copy_cards._key(title) not in copy_cards._key(body):
        return False
    first="".join(r for r in body.splitlines() if not r.startswith("#"))[:165]
    for i,t in enumerate(options):
        if (8<=len(t)<=26 and not t.endswith(("。","；")) and len(t)<len(title)
                and _words(t)&_words(source["name"]) and len(_words(t)&_words(first))>=3
                and copy_cards._key(t) not in copy_cards._key(body)):
            final["title"]=t
            options[i]=title
            return True
    return False


def _summary_line(valid,cards,clean,style):
    """For an all-facts schedule, use an original, self-contained activity
    sentence as the summary if the proposed rewrite failed both checks."""
    if not valid.get("title") or len(cards)<2:
        return None
    for c in cards:
        for s in c.lines:
            if (14<=len(s)<=72 and s in clean["detail"]
                    and re.search(r"活动期间|参加者|参与者|体验者|选手|市集|摊位|观众|作品",s)
                    and not re.search(r"此前|之前|若|如|仅限|请|条件|发放|时间待|截止|不得|分钟|[（(]|报名|学分|见下|附件|清洁|集合",s)
                    and not check_line(s,"summary",clean,style)):
                return s
    return None


def _recorded_fact(value,clean,cards,style):
    """When a narrative rewrite of a number fails, restore just the original
    schedule line if its count, period and context identify one unique fact.
    Exclude numbered procedures and sentences with negative conditions.
    """
    units=r"(?:[0-9]+|[一二两三四五六七八九十百]+)(?:个)?(?:比赛日|竞赛日|阶段|轮次|场次)"
    quantities=re.findall(units,value)
    if clean.get("mode")!="回顾" or len(quantities)<2:
        return ""
    ready=[s for s in clean["detail"].splitlines()
           if len(s)<90 and re.findall(units,s)==quantities
           and not any(s in item.evidence for item in cards)
           and not re.search(r"原定|尚未|计划|之前|若|如果|未能|取消|预计|调整|曾经",s)
           and not check_line(s,"body",clean,style)]
    return ready[0] if len(ready)==1 else ""


def _arranged(slots,valid,cards,clean):
    """A short, fully protected notice can be complete without new filler prose.

    A single short exhibition description can be the complete article.
    Otherwise require two statements. Each needs full coverage, an on-topic
    title and its own summary. Reject missing, dropped and duplicate slots.
    """
    complete_note=(len(cards)==1 and 40<=len(clean["detail"])<=120
                   and re.search(r"展览|展出|作品展|汇报展",clean["detail"]+clean["name"])
                   and re.search(r"作品|参展|展品|展览",clean["detail"]))
    if (not cards or (len(cards)<2 and not complete_note) or clean["mode"] not in ("预告","回顾") or not all(valid.get(k) for k in ("title","summary","poster"))
            or any(kind=="body" for kind,_ in slots.values())):
        return False
    refs=[v for kind,v in slots.values() if kind=="fixed"]
    if sorted(refs)!=sorted("@"+str(i) for i in range(1,len(cards)+1)):
        return False
    if copy_cards._key(valid["title"])==copy_cards._key(valid["summary"]):
        return False
    if any(not (_words(valid[k])&_words(clean["name"]+clean["detail"])) for k in ("title","summary")):
        return False
    remaining=copy_cards._key(_essential_detail(clean))
    for line in sorted((s for c in cards for s in c.evidence),key=len,reverse=True):
        remaining=remaining.replace(copy_cards._key(line),"",1)
    return not remaining


def run(f,style,reference,write,audit,*,pinned=()):
    """Return a normal draft and the immutable cards for final readback."""
    clean=public(f)
    cards=copy_cards.build(clean,pinned=pinned)
    if pinned:
        audit['marked']=len(set(pinned).intersection(clean['detail'].splitlines()))
    if len(cards)>18 or len(clean["detail"])>6500:
        raise ValueError("稿件包含过多独立规则或段落，保留完整资料稿，请按活动分段")
    audit.update(version=VERSION,genre=genre(clean),cards=len(cards),repairCalls=0,accepted=[],omitted=[])
    raw=write(guide(clean,cards,style,reference))
    slots=_read_slots(raw)
    repeats=[k for k,(kind,v) in slots.items() if kind=="body" and _redundant(v,clean)]
    if repeats:
        audit["boilerplate"]=repeats
        for k in repeats:
            del slots[k]
    flags=_review(slots,clean,style,cards)
    audit["issues"]=flags
    if flags:
        audit["repairCalls"]=1
        patches=_fix(slots,flags,clean,style,write)
        # Re-evaluate in context. An improvement must not turn an original,
        # accepted sentence into an error or create a second copy of it.
        for k,v in patches.items():
            if slots[k][0]=="body" and _redundant(v,clean):
                continue
            revised={**slots,k:(slots[k][0],v)}
            remaining=_review(revised,clean,style,cards)
            if k not in remaining and not remaining.keys()-flags.keys():
                slots=revised
                audit["accepted"].append(k)
    bad=_review(slots,clean,style,cards)
    for slot in list(bad):
        kind,original=slots[slot]
        if (kind=="body" and bad[slot]=="数量、权限与时间由原文整句保留，另写一个观察"
                and (saved:=_recorded_fact(original,clean,cards,style))):
            revised={**slots,slot:("body",saved)}
            issues=_review(revised,clean,style,cards)
            if slot not in issues and set(issues)<=set(bad):
                slots,bad=revised,issues
                audit.setdefault("sourceLines",[]).append(slot)
    audit["omitted"]=list(bad)
    valid={k:v for k,(kind,v) in slots.items() if k not in bad}
    body=[]
    for k,(kind,v) in slots.items():
        if k in bad or kind in ("title","poster","summary"):
            continue
        if kind=="fixed" and int(v[1:])>len(cards):
            continue
        body.append("## "+v if kind=="heading" else v)
    plain=[v for v in body if not v.startswith(("## ","@"))]
    audit["paragraphs"]=len(plain)
    if (not plain and "summary" in bad and (saved:=_summary_line(valid,cards,clean,style))):
        valid["summary"]=saved
        audit["summarySource"]="核对原句"
    if not plain and _arranged(slots,valid,cards,clean):
        audit["composition"]="编排已核实原句"
    elif not plain or not _words("".join(plain))&_words(clean["detail"]+clean["name"]):
        raise ValueError("未收到与本场材料相符的独立正文")
    expanded=copy_cards.resolve(body,cards,audit)
    result=_clean_headings(expanded)
    if not copy_cards.intact("\n".join(result),cards):
        raise ValueError("参与须知缺失")
    final={k:valid[k] for k in ("title","summary","poster") if k in valid}
    options=raw.get("title_options")
    if isinstance(options,list):
        final["title_options"]=[v.strip() for v in options[:2] if not check_line(v,"title",clean,style)]
    if "title" not in final and final.get("title_options"):
        final["title"]=final["title_options"].pop(0)
    if _title_choice(final,clean,"\n".join(result)):
        audit["titleSource"]="与开头对应的备选题"
    offers=raw.get("details")
    details=[p for p in offers[:6] if isinstance(p,dict) and
             not check_line(p.get("text"),"body",clean,style)] if isinstance(offers,list) else []
    final.update(body=result,details=details)
    return final,cards


def queries(f):
    """Flag questions for the organiser without putting guesses into the story."""
    text=f["detail"]
    out=[]
    if f["mode"]=="回顾":
        if re.search(r"拔得头筹|冠军|战胜|胜出",text) and re.search(
                r"篮球|足球|排球|羽毛球|乒乓球",f["name"]+text) and not re.search(
                    r"\d+\s*(?:比|[：:∶-])\s*\d+",text):
            out.append("赛果有记录，未见比分。若能核实比分或关键一球，回顾会更具体。")
        if (re.search(r"(?:金奖|特等奖|一等奖)\s*[0-9一二三四五六七八九十]+(?:名|队|组|项|支|件)",text)
                and not re.search(r"(?:获得|荣获|赢得|摘得)(?:了|本次比赛)?(?:金奖|特等奖|一等奖)|(?:金奖|特等奖|一等奖)(?:得主|名单|获得者|[：:])",text)):
            out.append("只看到奖项数量。请核实能否补上获奖队伍或作品名，未确认前不要猜测。")
        if re.search(r"(?:结果|名单|名次|成绩)(?:如[下上]|(?:详)?见[下上附])",text):
            out.append("原记录指向名单或图片。稿中没有附图时请另核实结果，不能从晋级名额推断获奖者。")
        if re.search(r"旧照|原照|过去拍|去年.{0,26}(?:图片|照片|拍摄|拍的)|未能实拍|没有实拍|没(?:有)?用望远镜",text):
            out.append("如使用资料照片，请标明拍摄日期与来源，避免当成本场实拍。")
        if not re.search(r"《|“|[「『]|例如|其中|最后|反超|转折|意外|第一次|依次|随后|接着",text) and len(text)<220:
            out.append("现场记录偏短。请向在场同学核实一个具体片段，例如一件作品或一道题。")
        return out
    if f["mode"]!="预告":
        return []
    signup=f.get("signup","")
    if (re.search(r"链接|二维码|扫码|下方|附件|阅读原文",signup)
            or (re.search(r"勾选|提交(?:完整|报名)|发邮件|发至|发到|发送报名|邮箱|申请表|报名表",text)
                and not re.search(r"https?://|@|小程序|公众号|线下|现场登记|现场报名",signup))):
        out.append("请核对报名或提交材料的实际入口。原文里的链接、邮箱或附件可能未随稿保留。")
    if re.search(r"申请.{0,8}摊|设摊|摊主|竞标|推报",text) and re.search(r"逛|观众|来宾|游客|游园|参观|(?:同学|同学们|访客|读者|市民|学生|大家)(?:可以?|均可|凭票|免费)?入场",text):
        out.append("材料同时面向来逛的同学和设摊团队。请确认对象、报名截止与申报方式各归哪一方。")
    if copy_cards.MULTIPLE.search(text):
        out.append("有兼报或时间冲突限制。请逐项对照最新赛程，未确认前不要替读者保证能同报。")
    if re.search(r"见下表|见附表|如下表|详见附件",text+" "+f.get("date","")):
        out.append("原文指向表格或附件。发稿前请核实对应内容是否随文展示。")
    if re.search(r"摊主|摆摊|出摊",text) and re.search(r"(?:参加活动的同学|参与人员|参与者|参与活动的同学).{0,22}(?:\+\s*\d|[德教]育分|加分|学分|第二课堂)",text):
        out.append("请核实加分面向摊主、逛摊同学还是两者，以及需要怎样签到。")
    if re.search(r"\bH5\b",text,re.I) and re.search(r"格式(?:要求)?为\s*\.?(?:JPEG|JPG|PNG)",text,re.I):
        out.append("材料同时提到 H5 和图片格式。请核实互动作品应交链接、截图还是完整文件。")
    limits=re.findall(r"(\d+)\s*分钟(?:之|以)?内.{0,5}(?:加|奖励|\+)\s*(\d+)\s*分",text)
    if len({t for t,_ in limits})>1 and not re.search(r"不(?:可)?[叠累]加|取最高|按最高|同时计|可叠加|累[积加]计算|择一",text):
        out.append("多个用时档位可能重叠。请核对同时达标时取最高分还是累计加分。")
    date=f.get("date","")
    if re.search(r"(?:早上|晚上|傍晚|上午|中午|下午|晚间)$",date) and not re.search(
            r"\d\s*[：:点时]|[一二三四五六七八九十]点",date):
        out.append("只给出了大致时段，请补充具体开始时间。")
    if re.search(r"(?:\d+日).{0,3}[-—至~～]",date) and re.search(
            r"\d+月\d+日[^\d]{0,18}(?:下午|上午|中午|晚上)?\d{1,2}[：:]\d\d",text) and re.search(
            r"领取|放票|领票|签到|入场",text):
        out.append("总活动日期与现场办理时段不同，请分别核对日期和开放时间。")
    return out
