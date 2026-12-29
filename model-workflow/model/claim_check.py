"""Small factual relations worth checking even when all words occur in the source.

Used on generated headlines, alternatives, blurbs and poster captions. These
tests can *refuse* risky compressions, never certify all the facts of a story.
"""
import re

_QTY=re.compile(r"(?<![一二三四五六七八九十百千两\d])"
                r"(?:[一二三四五六七八九十百千两半]+|\d+(?:\.\d+)?)"
                r"(?:件|封|段|处|把|种|场|棵|颗|株|朵|页|条|句|支|台|桌|箱|册|枚|盏|部|组|本|张|个|块|副|瓶|罐|幅|款|项|份|面|名|位|粒|首|只|轮|遍|次|间|根|套|门|篇|辆|双|卷|具|座|天|批|人|盘|列|排|扇|格|道|串)")
_ACTION=re.compile(r"试讲|讲解|引导|整理|带领|走位|陪跑|试跑|集合|取回|领取|制作|操作|开机|抽取|"
                   r"登记|拆封|拆开|试读|回听|录制|拍摄|装订|染色|写生|翻译|展出|归还|切换|调节|"
                   r"试戴|试穿|示范|签到|开放|采访|绘制|演奏|朗诵|剪辑|配音|装箱|审核|颁奖|着色")
_ROLE=re.compile(r"工作人员|志愿者|引导员|讲解员|带队老师|指导老师|主持人|值班同学|师傅|教练|"
                 r"社员|导师|队员|助教|研究员|演奏者|放映员|领队|队长|编辑|摄影师|老师")
_TIME=re.compile(r"(?:[本下上]周[一二三四五六日天末]?|周[一二三四五六日天末]|次日|当天|前一晚|当晚|今晚|明[晚天]|隔天)")
_SPATIAL=re.compile(r"(?:^|[，、！。？])(?:欢迎|一起|大家|你|可以|跟着|请)?(?:走进|去|到|在|来|从|沿着|走到|前往)"
                    r"([^。，！？、｜]{1,11}?(?:之间|旁边|身边|对面|周围|里头|门口|尽头|中间|背面|前面|"
                    r"[湖河池]畔|[桥楼树]下|[校北南西东]门|[园庭路边岸站馆厅楼室场河山桥巷街坡]))"
                    r"(?=一起|一起去|[写拍画做跑练记听看取等找见读玩学聚留捡采印集观]|[。！？，]|$)")


# A difference is not a duration. Treat a time or distance together with
# its qualifier, without doing arithmetic or inferring an unstated endpoint.
_MEASURE=re.compile(r"(?<![一二三四五六七八九十百千两半\d.])"
                    r"(?:[一二三四五六七八九十百千两半]+|\d+(?:\.\d+)?)"
                    r"(?:秒钟?|分钟|小时|厘米|毫米|千米|公里|米(?!饭|粒|粉|糕|线))")
_RELATIVE=re.compile(r"(?:相隔|相差|间隔|推迟|提前|延长|缩短|增加|减少|晚到|早到|早退|"
                     r"(?<!时)(?<!全)(?<!总)(?:长|短|早|晚|高|低|快|慢|多|少)(?:了|出)|"
                     r"不(?:得|能|可)?超过|不足|不到|超过|不少于|不多于|小于|大于|至多|至少|最多|最少|约|接近)(?:了|约)?$")


def _measures(text):
    for m in _MEASURE.finditer(text):
        prefix=text[max(0,m.start()-8):m.start()]
        bound=_RELATIVE.search(prefix)
        # Distinguish 比原来长两秒 from 时长两秒.
        compared=prefix[-1:] if re.search(r"比[^。，；！\n]{0,6}[早晚高低快慢长短多少]$",prefix) else ""
        yield m[0],bound[0] if bound else compared


def measured_change(text):
    return any(term for _,term in _measures(re.sub(r"\s","",text)))


def measure_issue(text,source):
    written=set(_measures(re.sub(r"[\s*#>]","",text)))
    if not written:
        return False
    known=set(_measures(re.sub(r"[\s*#>]","",source)))
    return not written.issubset(known)


def _quantity(line,source):
    for hit in _QTY.finditer(line):
        phrase=hit[0]
        # A numeral followed by 一起、一面…一面… or a name is not in
        # itself a safe data point. Decline the edit on ambiguous cases.
        if not re.search(r"(?<![一二三四五六七八九十百千两\d])"+re.escape(phrase),source):
            return True
        tail=line[hit.end():]
        if not re.match(r"[\u4e00-\u9fff]",tail) or re.match(
                "的|里|中|都|也|各|只|再|没|就|能|要|还|会|先|给|来|带|写|读|试|做|一起|有|在|同样|看|听|放|并|挑|选|走|换|人",tail):
            continue
        # Classifier and first object character must be attested together.
        # With abstract units (次/遍) the qualifier often modifies a verb.
        if phrase[-1] not in "遍次轮组人位天" and phrase+tail[0] not in source:
            return True
        # A shared first character needn't identify the same object (地图 / 地铁票).
        if (phrase[-1] not in "遍次轮组人位天" and re.match(r"[\u4e00-\u9fff]{2}",tail)
                and tail[1] not in "的都只还也就给分来去有会在放上中前后里能可到从和与或及"
                and phrase+tail[:2] not in source):
            return True
    return False


_BLOCK=re.compile(r"不[能可会许得做要必便用再是]|不可|没[有能]|无法|未能|拒绝|谢绝|暂停|取消|暂不|禁止|不允许|尚未|并非")
_IF=re.compile(r"^(?:若|如果|如遇|要是|除非|一旦|只有|假如|遇到|遇上|碰上|待.{1,10}后|经.{1,10}同意)")
_GATED=re.compile(r"需要|必须|务必|仅限|仅能|须先|方可|才可|有条件|获准|授权后|同意后|允许后|只由|仅由")


def _cut_constraint(text,source):
    """Don't detach an invitation from the condition or prohibition introducing it."""
    if len(text)<2 or _BLOCK.search(text) or _IF.search(text) or _GATED.search(text):
        return False
    have=False
    for sentence in re.split(r"[。！？；\n]",source):
        if text not in sentence:
            continue
        for occurrence in re.finditer(re.escape(text),sentence):
            before=sentence[:occurrence.start()]
            adjacent=re.split("[，、：]",before)[-1]
            if (_IF.search(sentence) or _GATED.search(adjacent) or _BLOCK.search(adjacent)):
                have=True
            else:
                return False
    return have


def _evidence_of_actor(role,action,clause,chunks):
    """Only bind an actor on the correct side of a verb; respect a prohibition."""
    for q in chunks:
        if role not in q or action not in q:
            continue
        if (_BLOCK.search(q) and not _BLOCK.search(clause)) or (
                _GATED.search(q) and not _GATED.search(clause)):
            continue
        # 讲解员 is not a 讲解 verb followed by 员.
        clean=q.replace(role,"§")
        if (action in clean.partition("§")[2] or
                re.search(re.escape(action)+r"(?:工作|环节)?由§(?:负责|完成|进行|承担)",clean)):
            return True
    return False


def _actor(line,source):
    chunks=re.split("[，。、！？；：\n]",source)
    for clause in re.split("[，。！？；：\n]",line):
        if clause in source:
            continue
        person=_ROLE.match(clause)
        if person:
            action=re.match(r"(?:先|会|将|再|亲自|现场|负责)?(听|敲|看|挪|说|拍|讲|写|画|印|剪|猜|读|唱|弹|拼|回击|试打)",clause[person.end():])
            if action and not _evidence_of_actor(person[0],action[1],clause,chunks):
                return True
        for act in _ACTION.finditer(clause):
            if act[0] not in source:
                return True
            prefix=clause[:act.start()]
            match=list(_ROLE.finditer(prefix))
            if not match:
                continue
            # Do not bind the object of 和/请 to the previous subject.
            role=match[-1][0]
            if not _evidence_of_actor(role,act[0],clause,chunks):
                return True
    return False


# A ticket is not evidence of a transaction. Keep the operation and
# polarity together, regardless of the headline's lexical overlap.
_FORMALITY=re.compile(
    r"(?:换取|领取|购买|出示|换|领|取|买|购|抢|售|补|退|兑|转让|预订|打印|核销|核验|兑换|查|凭|持|检|验|免)"
    r"(?:纸质|电子|入场|观众|门|入场凭证|第二场的|本场的)?票|"
    r"免(?:登记|预约|签[到退]|报名|费入场)|现场(?:付费|缴费|收费|排队|购票|登记|报名)|"
    r"(?:缴纳|退还|收取|支付|交纳|免收|交|退)押金|凭证入场|刷卡入场|扫码(?:签[退到]|入场)|补签|转票|换座")
_NEGATIVE=re.compile(r"(?:不再|无[需须]|并非|不用|免于|不得|不必|未能|不需要|不能|不可|禁止|不支持|谢绝|取消|暂停|无法|不接受|免去|未开放|拒绝|不允许|不提供|无须)")
_MUST=re.compile(r"务必|须|必须|需要|应当|一定要")
_OPTION=re.compile(r"可以|可选|允许|自愿|也可|可自行|可在")


def _formalities(text,source):
    clauses=re.split(r"[。！？；\n]",source)
    for item in _FORMALITY.finditer(text):
        before=re.split(r"[，。！？；：\n]",text[:item.start()])[-1]
        denial=bool(_NEGATIVE.search(before))
        required=not denial and bool(_MUST.search(before))
        # The same instruction is admissible verbatim, even when qualified.
        for sentence in clauses:
            if item[0] not in sentence:
                continue
            if sentence in (text,text.rstrip("。！？")):
                break
            prefix,_,suffix=sentence.partition(item[0])
            near=prefix.rsplit("，",1)[-1]
            if (_IF.search(sentence) or re.search(
                    r"仅限|只有|才可|另行|待定|尚未|视情况|可能|仅在|暂定|如有|原则上|拟|方可|^若|(?:工作人员|志愿者|嘉宾|已报名者)",prefix)
                    or re.search(r"仅限|才可|方可|视情况|需另行|取消|暂不|仅(?:对|面向)|另行通知|不开放|暂停",suffix)):
                continue
            if bool(_NEGATIVE.search(near))!=denial:
                continue
            if required and (not _MUST.search(near) or _OPTION.search(near)):
                continue
            if not denial and ((_OPTION.search(near) and not _OPTION.search(before))
                               or re.search(r"暂(?:停|不)|目前不|不再|未开放",near)):
                continue
            break
        else:
            return True
    return False


def _occasion(text,source):
    """Do not move a later opening into a protected earlier round."""
    for m in re.finditer(r"(?:首轮|第一轮|第1轮|首场|第一场|第1场)([^。！？；\n]{0,16}?)"
                         r"(补位|补入|补进|入场|入座|加入|递补|进场)",text):
        if re.search(r"不|未|无|禁止|不能|暂停|结束后|之后|[，,]第[二2]|下一轮",m[1]):
            continue
        unit="轮" if "轮" in m[0] else "场"
        part=r"(?:首|第[一1])"+unit
        protected=(part+r"(?:尚未结束|结束前|未结束前|进行中|期间|中)?(?:，)?"
                   r"(?:不能|不得|不允许|不可|不再|不接受|不开放|禁止|暂停|不设|不予)"
                   r"[^。，！？；\n]{0,8}(?:补位|补入|补进|入场|入座|加入|递补|进场)")
        if re.search(protected,source):
            return True
    return False


def _message_object(text,source):
    """A note mentioning a recipient is not necessarily addressed to them."""
    for m in re.finditer(r"(?:留|送|交|寄)(?:了)?(?:一[张封枚个])?(纸条|便签|字条|卡片|明信片|留言条)给",text):
        obj=m[1]
        if (re.search(obj+r"[^。！？；\n]{0,12}(?:写着|写了|写上|注明|标明)[“「『：:]?.{0,6}(?:留给|送给|交给|寄给)",source)
                and not re.search(r"(?:(?:留|送|交|寄)(?:了)?(?:一[张封枚个])?"+obj+r"给|"+obj+r"(?:将|由[^，。]{1,6})?(?:留给|送给|交给|寄给))",source)):
            return True
    return False


def issue(text,public):
    """Supply public actions only. Activity names are not places or instructions."""
    text=re.sub(r"[\s*]","",text)
    source=re.sub(r"[ \t　*]","",public)
    if not text:
        return ""
    if _formalities(text,source):
        return "票务或办理要求缺少原文依据"
    if measure_issue(text,source):
        return "时长、距离或比较关系缺少依据"
    if _quantity(text,source):
        return "数量和对象没有同时出现"
    for value in (text,*re.split(r"[。！？；\n]",text)):
        if _cut_constraint(value.rstrip("。！？"),source):
            return "原文带有限制或否定"
    if text in source:
        return ""
    if _occasion(text,source):
        return "不能把后续机会提前到受限的第一轮或第一场"
    if _message_object(text,source):
        return "留言中提到的人未必是纸条的收件人"
    if any(m[1] not in source for m in _SPATIAL.finditer(text)):
        return "材料没有把这里写成活动地点"
    if _actor(text,source):
        return "动作或执行人缺少依据"
    for m in _TIME.finditer(text):
        # A grounded date is insufficient if it belongs to another action.
        chunks=[z for z in re.split("[。！？；\n]",source) if m[0] in z]
        if not chunks:
            return "时间没有依据"
        suffix=text[m.end():].lstrip("，")
        if re.match("^[取拿还寄送交领换借上开挂拆染发退做改]",suffix) and not any(suffix[0] in z for z in chunks):
            return "时间与动作未对应"
    return ""


def field_issue(key,content,f,public):
    if key not in ("title","title_options","summary","poster"):
        return ""
    # Do not test the label/date/location or the publisher's own original
    # name as model claims. Validate a generated modifier adjacent to it.
    values=content if isinstance(content,list) else str(content).splitlines()
    if key=="poster" and len(values)==5:
        values=values[1:2]
    existing={f.get(k,"") for k in ("name","account","place","date","signup","deadline","audience","mode")}
    basis="\n".join([public,*[f[k] for k in ("place","date","signup","deadline","audience") if f.get(k)]])
    for s in values:
        for part in re.split("[|｜丨]",s):
            if part.strip() not in existing:
                problem=issue(part,basis)
                if problem:
                    return problem
    return ""
