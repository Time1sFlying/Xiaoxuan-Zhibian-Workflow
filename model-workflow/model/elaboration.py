"""Expand one or two well-supported moments without risking the base article.

The optional suggestions travel in the existing reply. Each is removable,
independently of the checks on the prose, poster and information block.
"""
import re
from collections import Counter
from . import claim_check, editorial, guidance, participation, reader_turn, xiumi_flow


_SHORT = re.compile(r"简短|精简|极简|从简|短稿|短文|短一点|短一些|简洁|不要.{0,4}展开|不扩写|"
                    r"少写|【?字数|[一二三四五六七八九十百\d]+\s*字|(?:正文|全文|只写|只要)\s*[一二三四五六七八九十\d]+\s*(?:段|句)")
_PROMISE = re.compile(
    r"演示者|承诺|会安排|特邀|嘉宾|带回|带走|现场提供|发放|赠送|颁发|赠品|证书|名额|报名|预约|"
    r"免费|自带|自备|无需|只需|都可以|均可|不限|必须|只能|同意|禁止|允许|不得|奖品|学分|"
    r"抽奖|抽取|抽签|签到|签退|迟到|弃权|入场|入选|扫码|联系|转发|优惠|折扣|不收|凭票|领取|开放|"
    r"投票|评委|积分|加分|扣分|当天|本周|明天|今晚|截止|取消|延期|改为|更改|问卷|二维码|集合|"
    r"赞助|冠名|每[人组位队]|人手|奖[项励金]|颁奖|福利|送给|送出|获赠|赠予|送[一两二三几]|包邮|优惠券|"
    r"移至|移到|改到|搬到|挪到|顺延|推迟|改期|增设|新增|加开|还设|另设|邀请了|现场[有还将]|请到|"
    r"亲自|亲手|亲身|体验名额|试做|试驾|试吃|试穿|上手|实训|实际操作|动手操作|轮流|原则上|不许|禁止|务必|才[能可]|都得|"
    r"公众号|推送|对外|上网|公开|发布|公示|直播|录播|转载|刊登|公布|上传|授权|售卖|留存|报名表|"
    r"确保|保证|一定能|学会|教会|获得|治愈|绝对|无需经验|零基础|手把手|包教|"
    r"印在|现场将|我们将|届时|将有|会有|安排了|现场还有|还会|提前准备|记得带|欢迎大家")
_CLICHE = re.compile(
    r"不见不散|等你来|心动不如行动|还在等什么|快来|期待你的|让我们一起|一场.{0,12}盛宴|"
    r"不仅.{0,20}还|不仅.{0,20}更|无论.{0,14}都|不负韶华|收获满满|解锁|赋能|开启.{0,12}之旅|"
    r"沉浸式|精彩纷呈|独一无二|感受.{0,12}魅力|邂逅|注入.{0,8}活力|书写.{0,8}篇章|用心感受")
_FORMAT = re.compile(r"[\n\r\t<>#@￥*|\[\]{}：:【】“”‘’「」]|https?://|www\.|[\d０-９]|"
                     r"[两二三四五六七八九十百千万]+(?:个|人|组|场|份|张|米|层|年|月|日|分|时|元|位|次|轮|套|道|枚)")
# A reference establishes the subject, not a licence to add actors or props.
_CONCRETE = re.compile(
    r"咖啡师|社员|主持人|志愿者|老师|教练|学长|学姐|队长|社长|同桌|搭档|讲师|"
    r"试喝|品尝|试用|制作|打卡|上台|实操|演示|示范|指导|教学|私教|讲座|合影|拍照|"
    r"奶泡|牛奶|奶缸|奖牌|礼物|设备|相机|手机|镜头|灯光|道具|音响|舞台|剧场|掌声|"
    r"纸笔|贴纸|印章|手册|纪念品|颜料|画笔|海报|麦克风|明信片|花束|乐谱|"
    r"合唱|合奏|伴奏|独奏|小提琴|钢琴|吉他|歌手|观众|演员|颁奖礼|印刷|打印|借用|助教|队友|陪练|"
    r"社团群|活动群|现场问答|答疑|团队协作|指导老师|工作人员|走廊|展厅|图书馆|教室|"
    r"礼堂|运动场|广场|体育馆|操场|篮球场|会场|报告厅|[东南西北]门|教学楼|实验室|咖啡馆|办公室")
_CLEAN = re.compile(r"[\s，。！？、；…—\-*#.!,?]")
_TERMS = re.compile(r"报名|选手|参赛|时间调整|必须|名额|签到|签退|迟到|弃权|计分|扣分|加分|必答|公告|为准|"
                    r"比赛开始前|严禁|自带|自备|请勿|身份证|学生证|凭证|需要告知|不得|不许")


def budget(source, preference=""):
    """A ceiling on optional text only. Short or predominantly logistical briefs stay short."""
    if reader_turn.fixed_wording(preference) or _SHORT.search(preference):
        return 0, "已指定简短或固定写法"
    visible=[s.strip() for s in editorial.sentences(source) if s.strip()]
    if len(_CLEAN.sub("",source))<44 or len(visible)<2:
        return 0, "材料只够交代一个看点"
    usable=[s for s in visible if not (_TERMS.search(s) or editorial.INTERNAL.search(s)
            or editorial.generic_aim(s) or _CLICHE.search(s))]
    if not usable or len(visible)-len(usable)>=max(2,len(visible)*.65):
        return 0, "主要是参赛、报名或限制条件"
    n=sum(len(_CLEAN.sub("",s)) for s in usable)
    if n<28:
        return 0, "独立的现场细节不足"
    return (44 if n<76 else 68), "围绕动作、观察或现场选择展开"


def brief(source, preference=""):
    size,why=budget(source,preference)
    if not size:
        return [why+"。保留原有信息，按材料自然收尾。details 返回空数组。"]
    return [
        "先在 body 写一篇独立完整的短稿，所有条件和重要内容都放进正文。另用 details 把最值得停一下的细节写具体。"
        "想象读者已经到了现场，写他能留意哪处区别、一个动作怎样接到下一个，或给出可供思考的问题。"
        "每段都要多说清一件事。同一件事不换说法重讲。没有合适的细节就留空。",
        f"details 最多{1 if size==44 else 2}项，合计建议不超过{size}字。每项只接在小标题下的一个完整段落后面，每节至多一项。"
        "after 从所接段落原样抄一段连续短语，evidence 从材料 detail 原样抄一段连续原文，均至少六个字。"
        "text 写一段约二十到四十五字的正文。不要引用对话、加新人物道具、编流程或承诺结果。"
        "时间、数量、片名、报名规则和权限留在原稿。用原文已有名词承接，多给读者一个能观察的细节。"
        "优先用自然的陈述句，少用试着、不妨和也许。前文已有提问，就描写或回答。不要再加设问、二选一的暗示、导语或结尾。"
        "若一段超过三十字且有同样自然的短写法，可以在该项加 compact，保留原动作、对象和语气。没有就省略，排版时只会选一种。"
    ]


def _grams(text):
    raw=_CLEAN.sub("",text)
    return {raw[i:i+2] for i in range(len(raw)-1)}


def _check(item, source, rows, seen, used, remaining):
    if not isinstance(item,dict) or any(not isinstance(item.get(k),str) for k in ("after","evidence","text")):
        return None, "格式不完整"
    anchor,excerpt,text=(item[k].strip() for k in ("after","evidence","text"))
    if not (6<=len(anchor)<=90 and 6<=len(excerpt)<=145 and excerpt in source
            and "\n" not in excerpt and not editorial.INTERNAL.search(excerpt)):
        return None, "原句无法定位"
    indices=[i for i,r in enumerate(rows) if anchor in r and not r.startswith(("#","**",">"))]
    if len(indices)!=1:
        return None, "接续位置不明确"
    idx=indices[0]
    heading=next((i for i in range(idx-1,-1,-1) if rows[i].startswith("## ")),-1)
    if heading<0 or heading in used:
        return None, "保留导语或已有细节"
    if "？" in text and (text.count("？")>1 or any("？" in s or "?" in s for s in seen)):
        return None, "避免连续设问"
    if not (14<=len(text)<=min(55,remaining)) or not text.endswith(("。","？")):
        return None, "篇幅或句子不合适"
    if (_FORMAT.search(text) or _PROMISE.search(text) or editorial.INTERNAL.search(text)
            or participation.promise_issue(text,source) or claim_check.issue(text,source,descriptive=True)
            or participation.issue(text,source) or any(m[0] not in source for m in _CONCRETE.finditer(text))
            or any(m[0] not in source for m in re.finditer(r"《[^》]+》",text))):
        return None, "可能新增事实或条件"
    if (editorial.generic_aim(text) or _CLICHE.search(text) or len(_grams(text)&_grams(excerpt))<2):
        return None, "缺少具体依据"
    # Anchoring the first clause cannot validate a second announcement.
    # No optional paragraph may introduce a scheduled event, role or offer.
    if any(m[0] not in source for m in re.finditer(
            r"(?:当天|另外|还|现场|旁边|专门)有|(?:当天|另外|还|也|并|都|会|现场|旁边|专门|免费|将)(?:为.{1,5})?(?:设有|安排|举办|组织|提供|准备|发送|赠送|开设|开放|设置|教学|带领|教授|颁|带来|开展|演出|评出|教你|体验)",text)):
        return None, "细节中包含新的安排"
    plain=_CLEAN.sub("",text)
    if (plain in _CLEAN.sub("","\n".join(seen)) or guidance.near_echo(text,seen)
            or any(guidance.near_echo(s,seen) for s in editorial.sentences(text))
            or len(_grams(text)-_grams("".join(seen)))<len(_grams(text))*.32):
        return None, "和原稿重复"
    return (idx,heading,text), ""


def _compact(item, original, source, rows, seen, used, remaining):
    """Try a second wording only for a grounded, already accepted addition."""
    alternative=item.get("compact")
    if not isinstance(alternative,str) or len(alternative)>55:
        return None
    alternative=alternative.strip()
    if (not len(original)*.65<=len(alternative)<len(original)
            or original[-1]!=alternative[-1] or alternative.count("？")!=original.count("？")):
        return None
    # Neither an unsupported assertion nor an unrelated anecdote should win
    # solely by wrapping neatly. Never splice either candidate into the other.
    if (not xiumi_flow.sparse_endings(original) or xiumi_flow.sparse_endings(alternative)!=0
            or len(_grams(original)&_grams(alternative))<len(_grams(alternative))*.30):
        return None
    match,_=_check(dict(item,text=alternative),source,rows,seen,used,remaining)
    return match[2] if match else None


def apply(draft, prepared, material, preference, validate, audit):
    """Operate only on the already accepted draft. Do not log rejected material."""
    source=material["detail"]
    size,reason=budget(source,preference)
    rows=prepared.get("body",[])
    extras=prepared.get("details",[])
    if not isinstance(extras,list):
        extras=[]
    original=sum(len(row.replace("**","")) for row in rows if not row.startswith("#"))
    allowed=min(size,original//2,max(0,224-original))
    survey={"limit":allowed,"reason":reason,"offered":len(extras),"added":0,"characters":0}
    audit["development"]=survey
    used=set()
    seen=[s for s in draft["body"].splitlines() if s]+[draft["title"]]
    skip=Counter()
    if not allowed:
        if size:
            survey["reason"]="原稿已经完整或没有展开空间"
        return draft
    for item in extras[:4]:
        if len(used)>=(1 if size==44 else 2):
            break
        match,issue=_check(item,source,rows,seen,used,allowed-survey["characters"])
        if match and "？" in match[2] and re.search(r"陈述句|无问号|[不无别勿禁].{0,5}问",preference):
            skip["不符合语气要求"]+=1
            continue
        if not match:
            skip[issue]+=1
            continue
        idx,heading,text=match
        lines=draft["body"].splitlines()
        if lines.count(rows[idx])!=1:
            skip["接续位置不明确"]+=1
            continue
        pos=lines.index(rows[idx])
        lines[pos+1:pos+1]=["", text]
        candidate=dict(draft,body="\n".join(lines))
        if not validate(candidate):
            skip["整稿复核未通过"]+=1
            continue
        compact=_compact(item,text,source,rows,seen,used,allowed-survey["characters"])
        if compact:
            lines[pos+2]=compact
            shorter=dict(draft,body="\n".join(lines))
            if validate(shorter):
                candidate,text=shorter,compact
                survey["compact"]=survey.get("compact",0)+1
        draft=candidate
        used.add(heading)
        seen.append(text)
        survey["added"]+=1
        survey["characters"]+=len(text)
    if skip:
        survey["skipped"]=dict(skip)
    return draft


def locate(draft, optional, audit):
    """Expose positions in final non-empty rows only. Never persist suggestions.

    Arrangement may move a paragraph, drop it, or use it as a caption. Only
    offer reversible comparison for unique, untouched, independently optional
    prose, leaving the original draft and all source evidence where they are.
    """
    survey=audit.get("development",{})
    rows=[s for s in draft["body"].splitlines() if s.strip()]
    if not optional or len(optional)!=survey.get("added") or len(set(optional))!=len(optional):
        return
    if any(rows.count(s)!=1 or s in draft.get("summary","") or s in draft.get("poster","")
           or s.startswith(("#","**",">","-")) for s in optional):
        return
    if sum(len(s) for s in optional)!=survey.get("characters"):
        return
    survey["positions"]=sorted(rows.index(s) for s in optional)
