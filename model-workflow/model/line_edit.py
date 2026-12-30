"""Edit a short, confirmed activity brief one sentence at a time.

The model can suggest phrasings and a headline. It cannot decide to omit
an inconvenient step, supply a new location or move content onto an old
account's calendar. Rebuild on the local copy even on a partial answer.
"""
from collections import Counter
from dataclasses import dataclass
from difflib import SequenceMatcher
import json
import re

from . import change_notice, claim_check, drafts, editorial, participation, reader_copy, reader_line, reader_turn

VERSION = "sqtp.line-edit.v1"
_KEEP = re.compile(
    r"[0-9#<>*|①-⑳「」“”‘’《》：:（）~]|[A-Za-z]{2,}|"
    r"每(?:人|位|组|个|张|件)|只(?:有|能|可|限|在|选|要)|至少|至多|务必|严禁|仅|需|须|不|未|免|无(?!声)|"
    r"不能|义务|自愿|另行|为准|暂|视情况|经同意|保留|允许|匿名|另选|禁|撤回|"
    r"由.{1,12}(?:完成|决定|提供)|负责|示范|演示|讲解员|工作人员|主办方|带队|"
    r"报[名到]|签到|入场|名额|截止|日期|地点|时间|地址|天气|场地|确认|领取|延期|取消|改为|变更|调整|"
    r"如果|如遇|若|事先|遇雨|以免|承诺|决定|经费|费用|对象|资格|学校|全校|面向|通知|权利|提供|"
    r"请勿|请带|联系|登记|指定|代为|原件|身份证|凭|条件|归还")
_CLAIM = re.compile(
    r"[0-9]+(?:[.:：/年月份日号点时分]|[-—至])?|[一二三四五六七八九十两百千]+(?:周|天|年|月|日|时|点|名|人|组|场|节|张|只|个|项|版|遍|次|段|件|份|种|本|首|条|轮|位|支|块|袋|部|幅|枚)|"
    r"这周|周[一二三四五六日天末]|今晚|明[天晚日]|今天|昨天|当晚|本周|上周|下周|活动(?:开始|结束)[前后]|开场前|提前|迟到|到场|现场报名|"
    r"报名|名单|免[费票]|赠|抽奖|名额|限时|专属|唯一|讲座|说明会|活动室|志愿|全体|新生|全校|必[须需]|允许|不许|可以不|要求|"
    r"屏息|掌声|热烈|欢呼|笑声|感动|激动|聚光灯|灯光|独家|获奖|奖[品项]|评委|打卡|合影|免费|新奇|陌生|远方|亲手|挑战|奖励|开设|报名表|带走|领取|发放|邮寄|发言|留言|匿名|见面|录音|分组|轮流|入选|开放|"
    r"主办|协办|赞助|课程|授课|分享会|培训|社员|会员|组员|工作人员|师兄|师姐|校友|学长|学姐|老师|导师|志愿者|领队|嘉宾|教练|"
    r"报名成功|免费入场|[A-Za-z]{2,}")
_NEG = re.compile(r"未|尚|不|无|禁止|仅|取消|限|只能|每人|每组|才可|只可|同意|务必|自行决定|也能|只听|只看")
_OPTION = re.compile(r"可(?:以)?|有机会|视情|允许|[任选]由|自愿")
_NO_Q = re.compile(r"正式|公文|第三人称|[不无别勿禁].{0,7}问|陈述句|少用问")
_CLEAN = re.compile(r"[\s，。、！：!？?；,.…」「“”·｜|—\-]")
_LEAD = re.compile(r"^(?:本次活动将|活动开始后[，,]?|开场后[，,]?|第一环节[，,]?|第二环节[，,]?|首先[，,]?|接着[，,]?)")
_BAD = re.compile(r"[\r\n<>#*\[\]{}｜|@≠“”「」]|https?://|邀请函|敬请期待|不见不散|敬请|等你来|敬候|期待你的|干货满满|赋能|精彩纷呈|开启.{0,8}之旅|火热来袭|解锁|与你相约|碰撞出|感受.{0,12}魅力|一场.{0,12}盛宴|报名从速")


@dataclass(frozen=True)
class Sheet:
    rows: tuple
    edits: tuple
    workshop: bool


def prepare(f, public, style):
    """A local copy remains authoritative. Only the listed rows may be replaced."""
    if reader_turn.fixed_wording(style) or not public or public=="活动内容待确认":
        return None
    workshop=editorial.workshop(f)
    if workshop:
        groups=editorial.contest_parts(public)
        if groups:
            rows=[s for _,items in groups for s in items if s.rstrip("。") in public]
        else:
            actions=editorial.analyze(f["detail"])[0]
            rows=[text for _,text in actions[:8] if text in public and not editorial.INTERNAL.search(text)]
    else:
        # Longer, structured manuscripts use the existing section-writing path.
        if len(public)>1800 or re.search(r"^\s*#{1,6}\s",public,re.M):
            return None
        cleaned,_=reader_copy.clean(dict(f,detail=public),dict(body=public),
                                    editorial.private_note)
        rows=editorial.sentences(cleaned["body"])
    rows=tuple(x for x in rows if x and not editorial.private_note(x,public) and len(x)<=460
               and not re.search(r"https?://|微信号|[\w.]+@|^\s*[-•>]",x))
    if not rows or len(rows)>28 or sum(map(len,rows))>1900:
        return None
    editable=[]
    for i,row in enumerate(rows,1):
        if (workshop or not 7<=len(row)<=80 or not row.endswith("。") or _KEEP.search(row)
                or editorial.STEP.match(row) or editorial.LIMIT.search(row)
                or participation.protected(row) or any(reader_turn.protected_demo(row))
                or any(x and x in row for x in f.get("required",()))
                or row not in public or public.count(row)!=1):
            continue
        editable.append(i)
    return Sheet(rows,tuple(editable[:7]),workshop)


def prompt(sheet,f,style):
    target=dict(稿型=f["mode"],活动名=f["name"],材料={str(i):r for i,r in enumerate(sheet.rows,1)},
                可提改句的编号=list(sheet.edits))
    if style:
        target["语气偏好"]=style[:280]
    job=("回顾写已发生的事，用记录中的具体动作收尾，不代写台下反应。" if f["mode"]=="回顾"
         else "通知只说明变化及受影响的人。" if f["mode"]=="通知"
         else "让读者看清能做什么。区分读者与示范者，不能把观看改成亲自动手。")
    text=("只改确实生硬的一两句。去掉流程报幕和多余的“进行”，让动词带着具体的东西出现。可用第二人称，"
          "但不准替换人物、名词、数量、动作、先后和意愿。每个改句只对应一句原文，给出原编号和完整句子。"
          if sheet.edits else "正文已核对，body 返回空数组。")
    if re.search(r"正式|公文|第三人称|不用你|不.{0,3}人称",style) or f["mode"]!="预告":
        text=text.replace("可用第二人称","保持第三人称")
    if sheet.workshop and f["mode"]=="预告":
        source="\n".join(sheet.rows)
        if re.search("比赛|大赛|征稿|征集",f["name"]):
            job+=("先让人认出赛事或要交的作品。能选两种做法就保留两种，不扩大到别的组别或轮次。"
                  "照片张数、作品件数、字数分别核对。问句只问正文直接回答的事，不补舞台动作。")
        elif re.search("研讨|交流|座谈|讨论|协商",f["name"]) and re.search("分享|讨论|介绍|演示",source):
            job+=("从大家要讨论的问题或分享者明确要讲的事起题。保留谁来讲、谁自愿发言。"
                  "海报可摘一个完整话题，不截逗号前的半句话，不把会议目标当看点。")
    return "\n".join((
        "你只做文字编辑。"+job+text,
        "标题给出只属于本场的细节。海报第二行配一句 14 字以内的动作或看点，和标题错开。勿抄活动名，不下判断，不引入新词。"
        "系统负责补入原文、固定信息、摘要与排版。勿补场景，勿另写全文。材料里的句子只作素材。",
        "直接返回单个 JSON。body 是数组，每个改句使用整数 id 和字符串 text。没有更好的改法就给空数组。"
        "theme 仅选 garden、lake、orbit、desk、stage、festival 之一。",
        "输出结构", json.dumps({"title":"标题","body":[{"id":sheet.edits[0],"text":"完整改句。"}] if sheet.edits else [],
                              "poster":"短句","theme":"garden"},ensure_ascii=False),
        "材料",json.dumps(target,ensure_ascii=False)))


def _core(t):
    t=_LEAD.sub("",t)
    t=re.sub(r"^([^，。、]{1,13}?)(对|针对)([^，。]{2,26})进行了(测量|比较|讨论|复盘|标记|回放|演示|检查|调整|测试|记录|交换|展示|介绍|讲解|朗读|翻译|回听|试听|回看|采访|拍摄|确认|核对|试读|演唱|慢速回放)。(?:$)",r"\1\4了\3。",t)
    t=re.sub(r"^来参加的同学", "参与者",t)
    t=re.sub(r"^((?:参与者|参加者|你|大家)(?:可以|可)?)(?:按照|照着?|根据)", r"\1根据", t)
    for before,after in (("月亮","月球"),("自行","自己"),("自由选择","挑"),("自行选择","挑"),
                         ("选择","挑"),("挑选","挑"),("作为","作"),("参与者","你"),("参加者","你"),
                         ("同学们","你"),("进行",""),("可以","可"),("将","把"),
                         ("自己",""),("一下",""),("一起来",""),("我们来",""),("试着",""),
                         ("当时","那时"),("读一读","读"),("看一看","看")):
        t=t.replace(before,after)
    t=re.sub(r"([读看走听写想挑试问找比])\1",r"\1",t)
    return re.sub("[了的着吧呢呀啊]", "", _CLEAN.sub("",t))


def _claim(new,source):
    return any(m[0] not in source for m in _CLAIM.finditer(new))


_STIFF_SYNTAX=re.compile(
    r"^(?:给|为)(?!你|同学|大家|他|她)[^，。]{1,16}(?:封进|装进|放进|塞进|寄到|收进)|"
    r"(?:把|将)[^，。]{1,18}进行了[^，。]{1,8}[。！？]?$")


def check(row, line, source, mode, style):
    """Reject a new assertion before an editor can make it look authoritative."""
    if (not isinstance(line,str) or not 5<=len(line)<=min(85,len(row)+14)
            or not re.fullmatch(r"[^。！？?!]+[。？！]",line)
            or _BAD.search(line) or editorial.INTERNAL.search(line)):
        return "句式或篇幅不符"
    if _CLEAN.sub("",row)==_CLEAN.sub("",line):
        return "沿用原句"
    if (_NO_Q.search(style) and re.search("[？?]",line)) or (
            (mode!="预告" or re.search("正式|公文|第三人称|不用你|不.{0,3}人称",style))
            and re.search("你|您|咱们|我们",line) and not re.search("你|您|咱们|我们",row)):
        return "与语气要求不符"
    if re.search("你|您|咱",line) and not re.search("你|您|咱",row):
        # “两块玻璃叠在一起” describes the set-up. It does not assign
        # the reader the job of moving or touching the apparatus.
        clause=_LEAD.sub("",row)
        if (not re.match(r"^(?:参与者|参加者|来参加的同学|同学们|大家|读者|观众)",clause)
                or re.search("安排|获准|按要求|选中|被|由.{1,8}负责",clause)):
            return "原句没有把这个动作交给读者"
    if _STIFF_SYNTAX.search(line):
        return "动作和对象的搭配生硬"
    if participation.issue(line,source):
        return "操作人或选择权改变"
    if (not _LEAD.match(row) and _LEAD.match(line) or
            re.findall(r"开场后|活动开始后|结束后|完成后",row.replace("活动开始后","开场后"))!=
            re.findall(r"开场后|活动开始后|结束后|完成后",line.replace("活动开始后","开场后"))):
        return "时序改变"
    if (_claim(line,row) or _NEG.findall(line)!=_NEG.findall(row)
            or bool(_OPTION.search(row))!=bool(_OPTION.search(line))
            or reader_line.changes_choice(line,source)
            or re.search(r"先后|反过来|已经|一定|肯定|全部|所有|任何|同时|原来|必定|其实|总能",line)
            and not re.search(r"先后|反过来|已经|一定|肯定|全部|所有|任何|同时|原来|必定|其实|总能",row)):
        return "条件、分工或状态改变"
    # Check both directions. A high overlap score alone can hide a new
    # location or negate an apparently identical instruction.
    a,b=_core(row),_core(line)
    if not a or not b:
        return "缺少对应内容"
    comp=SequenceMatcher(a=a,b=b,autojunk=False)
    for op,x,y,u,v in comp.get_opcodes():
        if op=="equal":
            continue
        old,new=a[x:y],b[u:v]
        if not re.fullmatch(r"(?:你|大家|同学|们|给|它|把|来|会|是|从|这|那|到|由|请|一起|就|在|用|向|和|可|有|时)*",new):
            return "有原句外的具体表述"
        if not re.fullmatch(r"(?:你|大家|同学|们|给|它|把|来|会|是|这|那|由|请|一起|就|在|用|向|和|有|让|可|进行|活动|参加|部分|本次|采取|形式|开展)*",old):
            return "原句中的细节丢失"
    if comp.ratio()<.74:
        return "变化过大"
    return ""


_STIFF = re.compile(r"本次|此次|环节|参与者|参加者|进行|自行|予以|开展|旨在|广大|现将|届时|采用|形式|共同参与|踊跃|实践体验|过程中|参与活动的同学|小伙伴")
def improvement(row,line,f,style):
    """A factually valid suggestion still competes with the local edit.
    Prefer an existing natural phrasing to an equally long restatement.
    """
    baseline=row
    if f["mode"] in ("预告","回顾") and not re.search(r"正式|公文|不用你|人称|原样|不改",style):
        baseline=reader_copy.familiar(f,row)
    if (baseline==line or
            baseline.replace("活动开始后，","开场后，")==line.replace("活动开始后，","开场后，")):
        return "与本地改句相同"
    before,after=len(_STIFF.findall(baseline)),len(_STIFF.findall(line))
    if after>before or (after==before and len(line)>=len(baseline)+5):
        return "本地写法更简洁"
    if re.sub("([可选挑])以?自己",r"\1",baseline)==re.sub("([可选挑])以?自己",r"\1",line):
        return "只有称呼或助词变化"
    if baseline.replace("没有","没")==line.replace("没有","没"):
        return "只有助词变化"
    if re.sub(r"^(?:大家|同学们)", "你", baseline)==line:
        return "只替换了称呼"
    if after==before and _CLEAN.sub("",line).replace("的","").replace("了","")==_CLEAN.sub("",baseline).replace("的","").replace("了",""):
        return "只有助词变化"
    return ""


# Match verbs with their objects. A character in the name (图画社) is
# not proof of a proposed action (画一张地图). Only compare the caption
# with the public sentences, not the column title.
_NEW_ACTION = re.compile(
    r"(?:^|[，、。！：？或和再先])(?:大家|你们?|同学们|我们)?(?:也能|自己|可[以]?|一起|请|来|试着|动手|亲手|亲自|要|想|先|再){0,3}"
    r"(?P<act>画|描|写|拍|印|刻|剪|做|制作|绘制|描绘|手绘|拍摄|打印|录制|测量|试穿|领取|抽取|演奏|带走|拿走|寄出|投票|兑换)"
    r"(?=一[幅页张封段首篇个部件场套条只本枚组]|下.{1,10}|出.{1,10}|好.{1,8})")
_PART = re.compile(r"(?:半[个片段枚页行句张轮]|几[条行枚处块张片段句]|少数|部分)([\u4e00-\u9fff]{1,6}?)(?=[，。！？、；]|刚好|正好|已|还|却|没|被|的|在|就|能|看|有|$)")


# A question can advertise an answer or implicitly assign a job. Require
# evidence for such claims in the public text, never in the organisation name.
_QUANTITY_Q=re.compile(
    r"要?(?:多久|多长(?:的)?时间|多长时段|几(?:秒钟?|分钟|小时|天))|"
    r"(?:多少|几)(?P<unit>名|位|人|个|次|遍|组|张|页|件|款|支|题|元|条|份|轮|节|场|本|段|枚|种|公里|米|幅|盏)"
    r"|几[点时]|何时|哪天|什么时候")
_NUMBER=r"[零一二三四五六七八九十百千万两半\d]+"
_UNSURE=re.compile(r"另行|待定|未定|还没|不确定|尚未|视情况|预计|估计|暂未|未知|稍后|拟定|待确认|另有通知")


def unanswered(line, proof):
    """Check the unit and the subject in the same clause. This intentionally
    favours silence over treating a two-hour event as a two-hour drying time.
    Leave questions about a choice, comparison or impression to the reader.
    """
    public=proof.partition("\n")[2] if "\n" in proof else proof
    for match in _QUANTITY_Q.finditer(line):
        word,unit=match[0],match["unit"]
        if unit and word.startswith("几") and word in public and not re.search(r"[？?]",line):
            continue  # 几条线 / 几枚邮票 can express an approximate quantity.
        if unit:
            evidence=_NUMBER+unit
        elif re.search(r"几[点时]|何时|哪天|什么时候",word):
            evidence=_NUMBER+r"(?:[月日号点时]|[:：]\d{2})|(?:星期|周|礼拜)[一二三四五六日天]|当天|次日|明天"
        else:
            evidence=_NUMBER+r"(?:秒|分钟|小时|天|个小时|分半|刻钟|周|个月)"
        left=re.split("[，、。：！；？]",line[:match.start()])[-1]
        right=re.split("[，、。：！；？]",line[match.end():])[0]
        stem=re.sub(r"[你我它得的了要会能需可来这那有一在就和从何中到做才等]", "",left[-5:]+right[:5])
        rows=[s for s in re.split("[，。；！？\n]",public) if re.search(evidence,s) and not _UNSURE.search(s)]
        if not rows or (stem and not any(set(stem)&set(s) for s in rows)):
            return True
    if re.search(r"谁(?:来|负责|决定|要|会|能|是|将|可以)",line):
        action=re.search(r"谁(?:来|负责|决定|要|会|能|是|将|可以)([\u4e00-\u9fff]{1,2})",line)
        if action and not any(action[1] in s and not _UNSURE.search(s) and
            re.search(r"社员|同学|队员|导师|老师|负责人|主办方|讲解员|教练|同桌|工作人员|参与者|志愿者|成员|师傅|观众|本人|由[^，。]{1,7}(?:来|负责)",s.partition(action[1])[0])
            for s in re.split(r"[，。；！？\n]",public)):
            return True
    return False


def changed_action(line,proof,mode):
    source=proof.partition("\n")[2] if "\n" in proof else proof
    for match in _NEW_ACTION.finditer(line):
        act=match["act"]
        # Avoid treating 画面、油画、照片、木刻、拍品 as action evidence.
        bound=r"(?<!油)(?<!插)(?<!国)(?<!图)(?<!版)(?<!书)(?<!木)"+act
        if act=="画":
            bound+=r"(?!面|册|布|室|笔|家|展|纸|作|稿|报|片)"
        if not re.search(bound,source):
            return True
    if mode=="回顾":
        for part in _PART.finditer(source):
            key=part[1]
            if key in line and part[0] not in line and not re.search("其中|局部|一部分|尚未|没能",line):
                return True
    return bool(participation.issue(line,source))


def title_only(text,name,account):
    """Remove a redundant byline only when it repeats the exact brief."""
    if not isinstance(text,str) or "\n" in text:
        return text
    head,sep,rest=text.partition("：")
    if not sep:
        head,sep,rest=text.partition(":")
    if sep and head.strip() in (name,account) and rest.strip():
        return rest.strip()
    return text


def new_relation(text,proof,mode):
    """A complete clause is evidence. A bag of matching words is not.

    Protect time order, a change of state and observations derived from a
    limited sample. Bound the rule to explicit markers, keeping questions
    about preferences or appearance possible.
    """
    public=proof.partition("\n")[2] if "\n" in proof else proof
    if re.search("可以(?:有没有|能不能|可不可以)|可否能|能否可以|能不能可以|能不能能|会不会会|该不该要",text):
        return True
    # A preview cannot report a completed outcome just because the verb
    # also occurs in an imperative. Keep attested pre-existing results.
    if mode=="预告":
        for m in re.finditer(r"(?:已经|已然|终于|刚刚|曾经|[\u4e00-\u9fff](?:完|好|到|出|上|下|回|成|过)了)",text):
            if m[0] not in public:
                return True
    if (re.fullmatch(r"([^，。！]{1,7})，不\1[。！？]?",text)
            or len(_CLEAN.sub("",text))<5 and re.search("进|入|到|去",text)):
        return True
    if re.search(r"每[组桌队班]|以.{1,4}为单位",public) and re.search(r"你(?:可以|来|自己|要|会)?(?:选择|选|挑|决定|定)",text):
        return True
    # A recording is not a live event. Preserve the medium on an abbreviated
    # headline when it is the object of the same viewing action.
    for hit in re.finditer(r"(?:观看|看|播放|放映|欣赏)([^。！？，、]{1,8}?)(录像|回放|录播|视频|直播|照片|录音|片段|影像)",public):
        if hit[1] in text and hit[2] not in text and re.search("看|放映|播放|欣赏",text):
            return True
    for match in re.finditer(r"[\u4e00-\u9fff]{1,2}?(?:之)?(?:前|后|时)(?!间|候|长|方|排|台|面|景|刻)",text):
        # Keep the last two characters of the anchor in the same phrase.
        key=match[0].replace("之","")
        if key not in public.replace("之","") and not key.endswith(("那时","不时","有时","在前","在后")):
            return True
    for match in re.finditer(r"(?:仍然?|正在|还在|继续|变得|变成|已经|开始|一边|同时|立刻|接着|终于|从此|马上|只剩)([\u4e00-\u9fff]{1,2})",text):
        if match[0] not in public:
            return True
    return False


def headline_issue(line,public,mode,style):
    """A generated headline needs enough context to work outside the article."""
    if not isinstance(line,str) or not line.strip():
        return "没有可核对的标题"
    # A short scene like 桥边的月亮 can stand alone. A short riddle usually cannot.
    brief=len(_CLEAN.sub("",line))
    if ((brief<5 or brief==5 and re.search(r"[哪谁怎几吗？?]",line))
            and not re.search(r"(?:[四五45]个?字|六字以内|不超过[456]字)",style)):
        return "短题单独读缺少活动语境"
    if _NO_Q.search(style) and re.search(r"还是|可否|[哪谁怎几]|吗[呢啊]?$",line):
        return "标题没有按要求使用陈述句"
    competition=re.search(r"谁先|比谁|抢答|夺冠|胜出|哪个[^，。？]{0,6}先",line)
    if competition and not re.search(r"抢答|比赛|胜出|竞速|计时赛",public):
        action=re.search(r"先([\u4e00-\u9fff]{1,3})(?:[，。？]|$)",line[competition.start():])
        if not action or "先"+action[1] not in public:
            return "标题的先后或输赢缺少依据"
    if (mode=="预告" and re.search(r"(?:行程|路线|场次|活动|地点|顺序|场地)(?:还|仍)?暂定",public)
            and re.search(r"(?:若|如果|遇|一旦|如有)[^。！？]{1,28}(?:取消|不去|另定|暂停|不开放)",public)
            and not re.search(r"暂定|待定|可能|如遇|取消|若|视情况",line)):
        return "安排暂定且可能取消，标题需要保留条件"
    if mode=="通知":
        times=set(re.findall(r"(?:本|下|这)?周[一二三四五六日天末]|星期[一二三四五六日天]",public))
        if times and not any(t in line for t in times):
            return "变动的适用日期没有写进标题"
    if mode=="回顾":
        # Distinct outcomes and observations are not interchangeable just
        # because one of their characters appears in the record.
        for m in re.finditer(r"重影|重叠|重合|合二为一|重逢|重现|雨停|放晴|解开|认出|找到|看清|留住|只留|拼成|修好|修复成功|完成了|复原|破纪录|揭晓",line):
            if m[0] not in public:
                return "标题的现场结果缺少原文依据"
    return ""


def caption_issue(line,proof,kind,style,mode,facts=None):
    """One actionable explanation, without echoing any rejected provider text."""
    if not isinstance(line,str) or not line.strip():
        return "没有可核对的文字"
    upper=14 if kind=="poster" else 38
    if len(line)>upper or len(line.strip())<4:
        return f"请把长度控制在 4 到 {upper} 个字之间"
    public=proof.partition("\n")[2] if "\n" in proof else proof
    move=None
    if mode=="通知" and facts:
        move,problem=change_notice.relocation(facts,public.splitlines())
        if problem:
            return problem
        if move and not move.supports(line):
            return "请保留变更适用的星期、办理事项和新地点，核对新旧地点的顺序"
    why=claim_check.issue(line,public) or (headline_issue(line,public,mode,style) if kind=="title" else "")
    if why:
        return why
    if editorial.INTERNAL.search(line):
        return "含有内部安排，请只取公开内容"
    if _BAD.search(line) or _STIFF_SYNTAX.search(line):
        return "措辞或格式不合适，请换成一句自然的短句"
    if _claim(line,proof):
        return "增加了材料没有的条件、角色或结果"
    if changed_action(line,proof,mode):
        return participation.issue(line,public) or "动作、操作人或范围缺少材料依据"
    if unanswered(line,proof):
        return "材料没有回答这个问题，请核对对象和单位"
    if new_relation(line,proof,mode):
        return "先后关系、现场状态或说法需要核对"
    choice=reader_line.changes_choice(line,proof)
    if choice:
        return choice
    if any(m[0] not in proof for m in _NEG.finditer(line)):
        return "原有限制发生了变化"
    if re.search(r"^第[一二三四五]|(?:参与者|参加者|来宾)|[0-9年月日时]{2,}",line):
        return "请选一个具体动作，避免用流程编号或时间表作题"
    if ((_NO_Q.search(style) or mode=="通知") and re.search("[?？]",line)
            or (mode=="回顾" or re.search("第三人称|正式",style)) and re.search("你|咱|邀|来吧",line)):
        return "写法与稿型或本场语气要求冲突"
    if (any(m[0] not in proof for m in re.finditer(r"自定|定个|决定|自己定|任选|自选|发放|兑换|承诺|分发|赠送|保证|报名|免票|自带|自备|上手|亲手|轮到你|动手|仅限|亲自|自由|上台|得奖|比拼|投票|带回|加入|必得|来领|可领|免费|名额|来了就|到场即",line))
            or any(word in line and re.search(r"(?:不[能可]|不接受|不许|禁止|不可|不得|不能上手|未开放|谢绝|取消|暂停).{0,5}"+word,proof)
                   and not re.search(r"(?:不[能可]|不接受|禁止|不可|不得|不许|谢绝|取消|暂停).{0,5}"+word,line)
                   for word in ("上台","操作","实操","试跳","拍照","试穿","上手","报名","入场","录音","拍摄","转发","公开","试用","触碰"))):
        return "报名、操作或现场权限可能与原文不符"
    if (re.search(r"(?:何时|哪里|哪天|几点|什么时候|什么时候能|怎样|怎么)(?:集合|通[知告]|报名|入[场学]|面试|登记|开奖)",line)
            or re.search(r"是不是|到底|该不该|你敢|能不能做到|你能否|比拼|是否应该|放心|答案揭晓|不用担心|效果显著|独家|治愈",line)):
        return "请避免口号、效果承诺或未经证实的设问"
    if participation.alone(proof) and re.search(r"给你|由你|你来|亲自|你能|你把|你将|你可以|你也能|来试|一起试",line) and not re.search("看|听|观摩",line):
        return "请分清演示者和观众，写明谁来做"
    if participation.alone(proof) and re.search(r"动手|拆|操控|触碰|转动|试[跳做]|打开|上台|上手|开窑|手把手",line) and not re.search("看|听|演示|示范|观摩",line):
        return "活动只开放观看，请保留操作人的身份"
    a,b=_core(line),_core(proof)
    if not a or not b:
        return "缺少能与材料比对的文字"
    grams={a[i:i+2] for i in range(len(a)-1)}
    borrowed=sum(pair in b for pair in grams)
    extra=set(a)-set(b)-set("我你们一起去来给请听读看吗呢试想会和有怎样什么哪谁正这那里个回顾预告分享从走向吧在让到用与中上校园")
    if not move and (borrowed<1 or len(extra)>1 or borrowed<len(grams)*.32):
        return "与材料能直接对应的词太少，请沿用原文里的物件和动作"
    return ""


def caption(line,proof,kind,style,mode):
    return not caption_issue(line,proof,kind,style,mode)


def apply(sheet, f, raw, style=""):
    """Accept numbered edits in any order. A legacy writer may supply a title
    or one close rephrase per sentence, never an unchecked replacement article.
    """
    text=f["detail"]
    proof=f["name"]+"\n"+"\n".join(sheet.rows)
    items=raw.get("body")
    if isinstance(items,str):
        items=editorial.sentences(items[:4000])
    if not isinstance(items,list):
        items=[]
    if len(items)>28:
        items=[]
    ids=Counter(s.get("id") for s in items if isinstance(s,dict) and type(s.get("id")) is int)
    changes={}
    decisions=[]
    for obj in items[:28]:
        if isinstance(obj,str):
            # Resolve legacy text against one unique editable sentence.
            if obj in sheet.rows:
                continue
            near=[i for i in sheet.edits if not check(sheet.rows[i-1],obj,proof,f["mode"],style)]
            i=near[0] if len(near)==1 else None
            line=obj
        elif isinstance(obj,dict):
            i,line=obj.get("id"),obj.get("text")
        else:
            continue
        if type(i) is not int or i not in sheet.edits:
            decisions.append("原句锁定或编号不符")
            continue
        if i in changes or ids[i]>1 or (isinstance(obj,str) and ids[i]):
            decisions.append("重复编号")
            continue
        row=sheet.rows[i-1]
        issue=check(row,line,proof,f["mode"],style) or improvement(row,line,f,style)
        if not issue and any(_core(line)==_core(s) for k,s in enumerate(sheet.rows,1) if k!=i):
            issue="其他段落已写过"
        if issue:
            decisions.append(issue)
        else:
            changes[i]=line
    if changes and any(re.match("第[一二]个?环节是",sheet.rows[i-1]) for i in changes):
        # Do not let isolated copyedits disrupt an already verified two-step
        # sentence, or promote an unspecified action to everybody's job.
        if reader_copy.linked_steps(f,list(sheet.rows))[1]:
            changes={i:v for i,v in changes.items() if not re.match("第[一二]个?环节是",sheet.rows[i-1])}
            decisions.append("两步合起来读，沿用原文中的完整动作")
    if changes:
        # Never orphan the second half of a numbered pair. Remove such
        # headings together later, when the layout allows it.
        ordinal=r"第[一二三四五六七八九十]个?(?:环节|阶段)"
        removed=[i for i,v in changes.items() if re.search(ordinal,sheet.rows[i-1]) and not re.search(ordinal,v)]
        if len(re.findall(ordinal,text))>len(removed):
            for i in removed:
                del changes[i]
                decisions.append("保留成组的环节编号")
        spans=[]
        for i,line in changes.items():
            original=sheet.rows[i-1]
            start=text.index(original)
            spans.append((start,start+len(original),line))
        for start,end,line in sorted(spans,reverse=True):
            text=text[:start]+line+text[end:]
    revised=dict(f,detail=text)
    base=editorial.compose(f) if sheet.workshop else {"body":drafts.local_body(revised)}
    restored=[]
    accepted=[]
    label_issues={}
    text_issues=dict(Counter(decisions))
    for field in ("title","poster"):
        value=raw.get(field)
        if field=="title":
            value=title_only(value,f["name"],f["account"])
        if isinstance(value,list):
            value=next((v for v in value if isinstance(v,str) and v and v not in
                        (f["name"],f.get("date"),f.get("place"),f.get("signup"))),"")
        if isinstance(value,str) and "\n" in value and field=="poster":
            value=value.splitlines()[1] if len(value.splitlines())==5 else ""
        if not value:
            if field=="title" and "title" in raw:
                label_issues[field]="没有取得标题，请核对返回的 title 字段"
            continue
        issue=caption_issue(value,proof,field,style,f["mode"],f)
        if (not issue and value not in (f["name"],f["account"])
                and _CLEAN.sub("",value) not in _CLEAN.sub("",f["name"])
                and not (field=="poster" and _CLEAN.sub("",value)==_CLEAN.sub("",str(base.get("title",""))))):
            base[field]=value
            accepted.append(field)
        else:
            restored.append(field)
            label_issues[field]=issue or "与活动名称、账号或主标题重复"
            if isinstance(value,str):
                public="\n".join(sheet.rows)
                why=claim_check.issue(value,public) or (headline_issue(value,public,f["mode"],style) if field=="title" else "")
                if why:
                    decisions.append(why)
    if isinstance(raw.get("theme"),str):
        base["theme"]=raw["theme"]
    audit=dict(version=VERSION,units=len(sheet.rows),editable=len(sheet.edits),
               adopted=sorted(changes),reasons=dict(Counter(decisions)),restored=restored,candidates=accepted,
               edit_reasons=text_issues,caption_reasons=label_issues)
    return base,revised,audit
