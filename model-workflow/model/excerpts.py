"""Read a caption on its own before putting it on a poster.

Fallback for the local article editor. The unit of selection is a public
sentence, then an independent clause. Keep the actor, permission and object.
Never truncate by width. Retain the existing layout if nothing qualifies.
"""
import re

from . import editorial, participation


# Unlike a paragraph, the isolated second line of a poster has no antecedent.
_DEPENDS=re.compile(
    r"^(?:分别|另[一有]|接下来|仍然|时候|其中|再次|接着|再把|再将|然后|之后|还|也|又|随后|至于|"
    r"接过|读完|做完|写完|最后|结束时|第[二三四五六七八九十][个轮站步]|这样|上面|下面|后面|前面|同时|这[一两张个枚次里]|按下去)|"
    r"(?:把|为|给|对|用|将|让|从|拿|跟着|给了|选|挑|比较)(?:它们?|他[们的]?|她[们的]?|这[些张枚一两件个种]|那[些张枚一两件个种])|"
    r"从中|其中|在此基础上|一部分|(?:比较|听听|看看)(?:[一二三四五两])(?:次|种|遍|张|段|组|个)的|(?:各自|分别).{0,7}(?:之后|以后|了再)|(?:选|挑|取|带走|领取|交回|拿)(?:出)?[一两二三四五六七八九十\d]+"
    r"(?:枚|张|个|把|片|根|件|本|卷|幅|盏|种|支|段|条|封)(?:$|印|画|放|贴|给|交|作|读|带|装|回|来|写|上|摊|拍|走|[，。])")
_GUARD=re.compile(
    r"待定|计划|安排|视情况|只要|若|如果|下雨|下周|也许|可能|取决于|待确认|暂|备选|取消|假设|更改|"
    r"假如|如遇|一旦|前提|除非|万一|否则|候选|等到|尚|未|优先|原本|学分|将决定|仅|不建议|不得|仍需|"
    r"报名|填表|条件|仅限|仅供|仅由|仅在|只能|只有|尚未|还未|不能|未能|不[许宜可开放要]|禁止|不同意|"
    r"不代表|并非|务必|须|自备|预计|确认|审核|延期|拟|联系|通知|授权|录取|费用|领取|申请|发放|"
    r"承诺|才可|才会|才能|免费|选中|入选|每人限|证件|转发|截止|名额|退票|放弃|交费|试排|不可|风险|"
    r"收拾|归还|清点|取回|留空|门牌|电话|备用|审核|个人信息|只能|入场|扫码|代办|试稿|虚构|校外|仅[有能]|备份|先到|选拔|同意|撤回")
_END=re.compile(r"(?:的|和|或者|把|让|后|前|之后|时|期间|时候|分别|而|但|如果|须|在|尤其|地点|对象|时间|完成后|再|而且|完毕|分为|后再|其中)$")
_CHARACTERS=re.compile(r"^[\u4e00-\u9fffA-Za-z0-9 ，、·]{5,16}$")
_SCENE=re.compile(
    r"还在|挂在|留在|放在|插在|排在|贴着|摆着|摆在|敲在|落在|贴在|收在|躺在|边有|摊开|弹起|响起|响了|照亮|出现|"
    r"盖着|藏着|亮着|铺着|留下|排成|围成|叠成|推开|升起|响着|飘起|滑过|留有")
_ACTION=re.compile(
    r"共用|分到|写在|交换|互换|两人一组|轮流|合做|两两|结成|演示|带来|展示|尝试|试着|"
    r"观察|拿着|敲一敲|听一听|比一比|找一找|试一试|收集|做一|听一|挑选|贴一|放进|画下|写下|拍下|"
    r"播放|翻到|比较|标出|描出|读出|记录|辨认|讨论|准备一|带一|取一|抽取|取出|换一|动手|调好|调节|"
    r"缝|剪|印在|拓印|涂上|折成|改写|投影|朗读|绘制|拍摄|抖动|写一|拆开|对照|采集|翻看|誊写")
_ROLE=re.compile(r"^(?:同学们?|大家|每人|参加者|参与者|每位同学|我[们]?|你们?|两位同学|每组|两组|一组|正反方|每队|社员|老师|导师|队员|教练|讲解员|观众|师傅)")
_GENERIC=re.compile(r"^校园(?:预告|回顾|通知)$|^(?:活动|现场|精彩)(?:预告|回顾|通知|速览|介绍|内容|流程|亮点|环节|安排)$")
_ACCESS=re.compile(r"^(?:没[有学]|从没|没接触|不懂|不熟悉|零基础).{1,10}(?:也能|也可|也可以)(?:参加|来|报名)$")
_MATERIAL=re.compile(r"(?:本人|信息|登记|授权|报名|是否|确认|署名|联系|同意|只供|仅限|未经|通知|到场|撤销)")
_WEAK_START=re.compile(r"^(?:第[一二三四五六]个?环节|本场|本次|此次|活动|每一个|接下来|欢迎|大家好|请注意|请大家|我们将|体验课|本活动)")


def dependent(text):
    """Can an unfamiliar reader recover the object of this clause?"""
    return bool(_DEPENDS.search(text) or re.search(r"[它他她]们?(?:往|向|放|贴|[，。]|$)",text))


def _standalone(text):
    return bool(_CHARACTERS.fullmatch(text) and not _END.search(text)
                and not _WEAK_START.match(text) and not dependent(text)
                and not re.search("十[一二三四五六七八九]?点|分组为|的同学$|等候|仅作|若干|请留意|等到|零件由|清场|开始时|之前|指定|现场仅|赠送",text))


def independent(line,f):
    return (_standalone(line) and line not in f["name"] and not editorial.INTERNAL.search(line)
            and not _GUARD.search(line) and not re.search(r"^\d+$",line))


# Adjacent labels separating groups cannot disappear on a poster.
_PAIR=re.compile(r"一(组|队|边)([^，。]{2,16})，另一\1([^，。]{2,16})。")
_SITE=re.compile(r"^(?:在|往|向|朝)[\u4e00-\u9fff]{1,5}?(?:里|下|上|边|内|外|口|前|旁|中)(?=抖|挥|拍|倒|敲|放|撒|摆|吹|摇|写|唱|读|贴|画|抛|扔|洒|抬|转|弹|照|记录)")
_UNSAFE_ACTION=re.compile(r"可|只|不|没|禁止|请勿|才能|负责|须|若|当|得|需|必须|获准|看着|尚未|不必|是否|自愿|允许|择一|备选")


def _parallel(s):
    m=_PAIR.fullmatch(s)
    if not m or _UNSAFE_ACTION.search(s) or re.search("建议|假如|万一|仅|预计",s):
        return ""
    actions=[_SITE.sub("",a) for a in (m[2],m[3])]
    if ((actions[0]==m[2])!=(actions[1]==m[3])) or actions[0]==actions[1] or any(len(x)<2 or re.search(r"^[再也还将把]|[的把和]$",x) for x in actions):
        return ""
    return "一"+m[1]+actions[0]+"，一"+m[1]+actions[1]


def _phrases(s,mode,verbatim):
    """Every offered span must survive separately, with its subject."""
    if not s.endswith("。") or re.search(r"[<>：#*\[\]“”]|https?://",s):
        return
    whole=s[:-1]
    if _ACCESS.fullmatch(whole):
        yield 4,whole,"原句交代新手也可以参加"
        return
    if _GUARD.search(whole) or editorial.INTERNAL.search(whole) or participation.alone(s):
        return
    if mode=="预告":
        if re.fullmatch(r"(?:请)?(?:把|将)[\u4e00-\u9fff]{3,10}(?:叠起来|摊开|贴在一起|折成两半)，[^，。]{3,16}",whole):
            first=whole.split("，")[0]
            if not _UNSAFE_ACTION.search(whole) and _standalone(first):
                yield 7,first,"先呈现手上正在做的事"
        # Don't detach a permission from a protected activity. Use the
        # original requirement intact if it stands as its own sentence.
        if re.fullmatch(r"[^，。]{2,6}(?:不用|无需|可不)署名",whole):
            yield 5,whole,"说明这一项是否需要署名"
            return
        call=re.fullmatch(r"(?:征集|请投稿|欢迎分享)(?:同学们|大家|你)?([^，。]{6,16}的(?:一[段件张篇则份封])?[^，。]{2,4})",whole)
        if call and not re.search("不|未|没|可选|需|仅|每人|请|须|交|一共|他们",whole):
            yield 7,call[1],"从征集句中取出完整对象"
        if _PAIR.fullmatch(s):
            if not verbatim:
                text=_parallel(s)
                if _standalone(text):
                    yield 8,text,"两组的动作成对读，保留分组"
            return
        # Keep a staff demonstration attached to its performer. The
        # compressed label never invites the audience to do it themselves.
        if not verbatim:
            demo=re.fullmatch(r"(教练|老师|导师|助教|师傅|社员|队员|讲解员|主持人)把[^，。]{3,25}"
                              r"(?:放|摆|铺|摊|挂|贴)(?:在|到)[^，。]{2,6}，(?:分别|依次|先后)"
                              r"((?:敲一敲|拍一拍|抖一抖|摇一摇|轻敲|弹一弹|展示|试读|写下|示范)[^，。]{2,6})",whole)
            if demo and not _UNSAFE_ACTION.search(whole.replace("不同","")):
                yield 7,demo[1]+demo[2],"保留做示范的人和动作，细节留在正文"
    if mode=="回顾":
        obj=re.fullmatch(r"(?:同学们|大家|社员们|志愿者们)把((?:[一二两三四五六七八九十百\d]+)[^，。]{2,10}"
                         r"(?:排成|摆成|拼成|装成|分成|叠成|堆成)[^，。]{2,5})",whole)
        if obj and not _UNSAFE_ACTION.search(whole):
            yield 7,obj[1],"保留数量和现场实际摆出的样子"
    # Do not make a suggestion, reservation, or negative into a firm invitation.
    if re.search(r"无需|建议|不必|不需|仍要|还需|需要|(?:^|，)(?:但|只是|不过|还要|仅|限|须|无|原先|然而)|(?<!人)才[能可]|请勿",whole):
        return
    chunks=whole.split("，")
    guarded=participation.protected(s)
    for i,clause in enumerate([whole]+(chunks if len(chunks)>1 and not guarded else [])):
        if (i and not _ROLE.match(clause) and not _SCENE.search(clause)
                and not (i==1 and re.match(r"^(?:请|先)?(?:在|把|用|将|拿|挑|画|选|带一)",clause))):
            continue
        if (not verbatim and len(clause)>14 and mode=="预告" and not guarded):
            clause=re.sub(r"^(?:请每位(?:参与者|参加者|同学)|大家先|同学们先|先)(?=带一|在|用|把|将|拿|挑|画|选)", "",clause)
        if not _standalone(clause):
            continue
        if mode=="回顾":
            if _SCENE.search(clause) and not re.search("仅|只有|以后|如果|未来|计划|准备|交给|收回|离场|有人称|据说|希望",clause):
                yield 7-int(bool(i)),clause,"保留读者可以独立看懂的现场细节"
            continue
        if _ACTION.search(clause) and not re.search(r"首先|^由|(?:社员|工作人员|主办方)$|未|没|[不无](?!同)|只[可供]|之一|一共|只用|^(?:两|各)组各",clause):
            yield 5-int(bool(i))+int(bool(_ROLE.match(clause))),clause,"从原段挑一处完整动作，保留操作者"


def recorded_detail(f,s):
    """A numbered photo or recording named by the title may carry its own observation.

    The prefix must be the same, e.g. a last frame cannot stand in for a
    second one. Keep verbs, quantities, and words like 只 in the caption.
    """
    if f["mode"]!="回顾" or not s.endswith("。"):
        return ""
    m=re.fullmatch(r"((?:最后一|第[一二三四五六七八九十]{1,3})[张幅格帧段页](?:照片|底片|录音|视频|影像|画面)?)"
                   r"((?:只|还|仅)?(?:拍到|录到|照出|拍下|录下|留下)了[\u4e00-\u9fff]{2,10})。",s)
    if (not m or not f["name"].startswith(m[1]) or s not in f["detail"] or editorial.private_note(s,f["detail"])
            or not independent(m[2],f) or re.search("不|没|似乎|误以为|后来|原来|据说|听说|称|他们|这个|那张",s)
            or re.search("人脸|隐私|姓名|身份|账号|学号|电话|证件|误传|误认|澄清|授权|不得|禁止|不公开|仅供|更正|拍错|原以为|据说|听说|撤回|配文有误|内部备注",f["detail"])):
        return ""
    return m[2]


def reserve_detail(f,s,verbatim=False):
    """A last resort for a poster still showing only the article type.

    Use complete conditions and concrete actions, never a dangling ‘another
    participant’ or a preventive reminder stripped of its audience.
    """
    source=f["detail"]
    if (not s.endswith("。") or s not in source or f.get("past_event") or editorial.private_note(s,source)
            or editorial.INTERNAL.search(s)
            or re.search(r"撤销|不适用|暂停|暂定|临时改|另行通知|误传|未经|澄清|仍在讨论|需要确认|待定|拟定|取消|不再|未定|更正|并非|传闻|原则上|以.+为准|不要公开",source)):
        return "",""
    # A sentence that appears only as the second half of a quotation,
    # condition or exception is not an independent excerpt.
    if not re.search(r"(?:^|[。！？\n])\s*"+re.escape(s),source):
        return "",""
    line=s[:-1]
    if f["mode"]=="预告" and independent(line,f):
        if re.fullmatch(r"(?:初次|第一次)[\u4e00-\u9fff]{1,7}的(?:同学|队员|社员)只(?:走|用|参加|练|听|做)[\u4e00-\u9fff]{1,5}",line):
            return line,"把新手的适用范围和限制一起写明"
        if re.fullmatch(r"(?:如遇|遇)(?:雨|雨天|大风|暴雨)(?:就)?改(?:看|听|读|做|在)[\u4e00-\u9fff]{2,10}",line):
            return line,"保留天气条件和对应的替代安排"
        if re.fullmatch(r"[两二三四五六七八九十\d]{1,2}[个件张块片份组][\u4e00-\u9fff]{1,5}(?:合|拼|叠)在一起，(?:只|刚好|正好)?(?:做出|搭出|拼出|拼成|叠成|组成|印出)[\u4e00-\u9fff]{2,7}",line):
            return line,"用完整的一句说明几份材料能做出什么"
        if (re.fullmatch(r"[\u4e00-\u9fff]{2,6}(?:外|上|边|旁|前|里|下)(?:画|印|标|写|刻|摆|挂)着[一二两三四五六七八九十\d]{1,2}[张条行排本盏幅个枚块片][\u4e00-\u9fff]{1,6}",line)
                and not re.search("曾经|过去|以前|原来|平常|去年|旧时|未必",line)):
            return line,"从原文保留一处读者到场能看到的标记"
    if f["mode"]=="回顾" and not verbatim:
        # Omit a venue only when no other venue, time or negation is
        # embedded in the phrase. Keep the number and order of the speakers.
        m=re.fullmatch(r"((?:上半场|下半场|第一节|第二节|第一场|第二场|第一轮|第二轮)，"
                       r"[一二两三四五六七八九十\d]{1,2}位(?:同学|队员|社员|老师|志愿者)(?:轮流|一起|分别))"
                       r"在(?:场边|看台上|讲台上|台上|舞台上|台下|教室里|活动室里|操场上)"
                       r"((?:做|作|朗读|演示|讲解|介绍|进行)[\u4e00-\u9fff]{2,7})",line)
        if m and independent(m[1]+m[2],f) and not re.search("不|未|可|打算|尝试|差点|原定|要求|仅|准备|预计",line):
            return m[1]+m[2],"把发生时段、人数和动作放在一起"
    return "",""


def reader_action(f,rows,*,verbatim=False):
    """First look for a reader's documented action, never an invitation
    inferred from a teammate's demonstration or a weather contingency.
    """
    source=f["detail"]
    if (f["mode"]!="预告" or f.get("past_event")
            or re.search("取消|拟定|未定|暂停|澄清|改为|不再|可能|转为|假设|如能|另行通知|有误|例句|举例|假如|无法|待定|尚未确认|是否开放|仅限队员|更正|未能|并非|禁止|若能",source)):
        return "",""
    for s in editorial.sentences("\n".join(rows)):
        if (not s.endswith("。") or s not in source or editorial.private_note(s,source)
                or not re.search(r"(?:^|[。！？\n])\s*"+re.escape(s),source)):
            continue
        if (len(s)<=15 and re.match(r"(?:观众|大家|同学们|参与者|参加者|每人)(?:可以|可)?(?:标出|辨认|观察|记录|圈出|选出|听听|对照|比较|收集|画下)",s)
                and independent(s[:-1],f) and not re.search("，|若|也许|之前|之后|他们|这些|那些|其次|必须|自愿|仅供|过后|中途|其余|先前|[它这那其]",s)):
            return s[:-1],"保留参加者能做的事，示范者的动作留在正文"
        if verbatim:
            continue
        loc=re.fullmatch(r"(?:大家|参加者|参与者|同学们)(在(?:看台上|场边|座位上|观众席上|看台旁))"
                         r"把(每次|每一轮|每个球|每架飞机)(?:落地的位置|落下的位置)(标到|标在|画在|记在)(图上|纸上|表里|地图上)。",s)
        if loc:
            text=loc[1]+"把"+loc[2]+("" if loc[2]=="每次" else "的")+"落点"+loc[3]+loc[4]
            if len(text)<=14 and independent(text,f):
                return text,"保留读者记录落点的位置，进场限制仍在正文"
    return "",""


def caption(f,rows,*,verbatim=False):
    if f.get("past_event") or f["mode"] not in ("预告","回顾"):
        return "",""
    choices=[]
    backup=[]
    for j,s in enumerate(editorial.sentences("\n".join(rows))):
        if s not in f["detail"] or editorial.private_note(s,f["detail"]) or editorial.STEP.match(s):
            continue
        candidate,reason=reserve_detail(f,s,verbatim)
        if candidate:
            # If a complete novice condition and a landmark are both
            # available, prefer the condition. Weather plans stay in the
            # article unless no action or other concrete detail fits.
            priority=0 if re.match("^(?:如遇|遇)",candidate) else 2 if re.match("^(?:初次|第一次)",candidate) else 1
            backup.append((priority,-j,candidate,reason))
        observation=recorded_detail(f,s)
        if observation:
            choices.append((8,-j,-len(observation),observation,"标题已有记录对象，保留实际拍到或录到的部分"))
        # When an observation is a complete sentence it can stand by itself.
        if (f["mode"]=="回顾" and re.fullmatch(
                r"(?:两|三|四|五)[段张幅枚页份][\u4e00-\u9fff]{1,7}(?:里|中|上)?都(?:有|少了|印着|写着|能听见|能看到|留下了)[\u4e00-\u9fff]{2,7}。",s)
                and independent(s[:-1],f) and not re.search("传言|听说|据说|误认|否认|澄清|原本|并非|去年|有人说|其实|似乎|好像|不要公开",f["detail"])):
            choices.append((7,-j,-len(s),s[:-1],"用原句里可以看到或听到的共同细节"))
        for score,text,reason in _phrases(s,f["mode"],verbatim):
            if (text not in f["name"] and (independent(text,f) or (_ACCESS.fullmatch(text) and _standalone(text)))
                    and (not verbatim or text in f["detail"])
                    and not re.search("时间|预约|值班|通知|收回|自带|资料|门票|老师看",text)):
                choices.append((score,-j,-len(text),text,reason))
    return max(choices)[-2:] if choices else (max(backup)[-2:] if backup else ("",""))


def connected_summary(summary,body,detail,rows):
    """Include an immediately preceding antecedent rather than invent a noun."""
    if not summary or not dependent(summary):
        return summary
    shown=[s for s in editorial.sentences(body.replace("**","").replace("> ",""))]
    if summary not in shown:
        return summary
    index=shown.index(summary)
    if index==0:
        return summary
    previous=shown[index-1]
    if (previous not in detail or not previous.endswith("。") or previous not in rows
            or editorial.private_note(previous,detail) or dependent(previous)
            or _GUARD.search(previous) or len(previous+summary)>60):
        return summary
    return previous+summary


_PRIVACY=re.compile(r"不用署名|可不写|请勿.{0,12}(?:姓名|学号|手机号)|匿名|联系方式.{0,4}留空|同意.{0,8}才会|授权.{0,10}才")
_UNRESOLVED=re.compile(r"(?:尚未|仍未|暂未|没有)(?:确定|确认|核实|定论|查明|公布)|有待(?:确认|核实)")


def contextual_summary(summary,body,detail,rows):
    """A rule on its own rarely explains what the reader is signing up for.

    Keep both source sentences intact. They must concern the same item and
    still appear in the copy. Avoid adding multiple scenes or relocating a limit.
    """
    if not summary or summary not in body or summary not in detail or not summary.endswith("。"):
        return summary
    if _PRIVACY.search(summary) and not _ACTION.search(summary):
        for s in editorial.sentences("\n".join(rows)):
            if (s==summary or len(s+summary)>60 or not s.endswith("。") or not 8<=len(s)
                    or s not in body or s not in detail or detail.index(s)>=detail.index(summary)
                    or editorial.private_note(s,detail) or editorial.STEP.match(s) or dependent(s)
                    or re.search(r"[\n#*<>\[\]：]|若|如果|拟|入选|暂定|获准|请勿|不要|不能|需|审核|费用|条件|只有|仅|取决|同意",s)):
                continue
            if not (_ACTION.search(s) or re.match("征集|征稿|请投稿",s)):
                continue
            # Same physical medium, or consecutive writing steps with no new actor.
            if (any(re.search(key,s) and re.search(key,summary) for key in (
                    "纸|便签|卡片", "音频|录音|声音|音轨", "照片|相片", "视频|影片", "地图|标出|门牌号",
                    "文章|征稿|投稿|文字", "画作|图画|绘画", "作品|投稿"))
                    and not re.search("仅限|取消|不再|改为|调整为|谢绝|改成|禁止",detail[detail.index(s):detail.index(summary)])):
                return s+summary
    if re.search("说法|观点|看法|推测|争议|无法判断",summary):
        for s in editorial.sentences("\n".join(rows)):
            if (summary+s in detail and s in body and _UNRESOLVED.search(s) and len(summary+s)<=60
                    and not editorial.private_note(s,detail)):
                return summary+s
    return summary


def finish(f,result,rows,fixed,*,lead=False):
    """Repair *local* captions only. Keep an author's existing complete text."""
    if not rows or f.get("past_event") or f["mode"]=="通知":
        return ""
    lines=result["poster"].splitlines()
    if len(lines)!=5:
        return ""
    summary=result.get("summary","")
    if not fixed and not lead and not summary.startswith(("**","##")):
        summary=connected_summary(summary,result["body"],f["detail"],rows)
        result["summary"]=contextual_summary(summary,result["body"],f["detail"],rows)
    current=lines[1]
    weak=bool(_GENERIC.fullmatch(current) or dependent(current) or current in f["name"])
    exact=current in result.get("summary","") and any(current in s for s in result.get("title_options",[]))
    another=bool(not fixed and (_MATERIAL.search(current) or editorial.NO_DETAIL.search(current)) and current in summary)
    reason=""
    host=bool(re.match(r"^(?:队员|老师|导师|教练|助教|师傅|讲解员|社员|演员|工作人员|如遇|遇雨|遇大风)",current))
    text=""
    if weak or another or host:
        text,reason=reader_action(f,rows,verbatim=fixed)
    if weak or another or (host and text):
        if not text:
            text,reason=caption(f,rows,verbatim=fixed)
        if text and text!=current:
            lines[1]=text
            result["poster"]="\n".join(lines)
        elif weak and dependent(current):
            # A generic label is preferable to an unsupported pronoun.
            lines[1]="校园"+f["mode"]
            result["poster"]="\n".join(lines)
            reason="候选副句单独读不清楚，保留稿型"
    if (exact and (weak or _MATERIAL.search(current) or (len(current)>=12 and not re.search(r"\d",current)))) or dependent(current):
        result["title_options"]=[s for s in result.get("title_options",[]) if current not in s]
    return reason
