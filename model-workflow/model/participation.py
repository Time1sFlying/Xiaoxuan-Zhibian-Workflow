"""Read explicit participation limits from public copy. Keep subject and condition together.

The same evidence feeds the writer brief, the layout editor and the field-level
fallback. This catches specific contradictions, not all possible paraphrases.
"""
import re
from . import claim_check, editorial

# Do not split conditions off at a comma. A remark about a staff role is not
# sufficient evidence that the activity is spectator-only.
_VIEW = re.compile(
    r"(?:只|仅)(?:能|限|可|开放|允许)(?:在座位上|在台下|现场)?(?:看|听|旁听|观看|观摩)|"
    r"(?:观众|参与者|同学|参加者|大家|现场)?(?:不能|禁止|不得|不可|不开放|不接受)(?:现场|自行|直接)?"
    r"(?:上手|动手|操作|触碰|实操|上台|试[做跳用]|拆装|试穿)|"
    r"只有[^。，；]{1,12}(?:可以|能|才可)(?:操作|触碰|开|拿|拆|组装)")
_EXCLUSIVE = re.compile(r"(?:只由|仅由|只能由|仅能由|只允许|仅允许)[^，。！？；]{1,18}|"
                        r"(?:只有|仅有)[^，。！？；]{1,12}(?:可以|能|才可|有权)")
_RIGHTS = re.compile(
    r"自愿|不强制|可以不|也能参加|也可以只|可以只|(?:允许|可|只|限)旁听|无需.{0,8}经验|不要求.{0,6}经验|"
    r"由(?:你|你们|自己|本人|个人|作者)(?:自行)?决定|(?:不|仅在组内|只在组内)(?:外传|公开|录音|录制|拍照|回放|分享)|"
    r"匿名|不用署名|不署名|不点名|撤回|同意|授权|禁止拍|只选|只能选|不得另选|仅限|不接受|"
    r"(?:不能|不可以|不得)(?:自行|擅自)|(?:仅|只)限.{1,15}参加|需(?:要)?自备")
_READER = re.compile(
    r"(?:^|[。！？、，：]|到时)(?:换|轮到)?(?:你们?|大家|同学们?|每个人|每位同学|参与者|参加者|观众)"
    r"(?:也|就|将|可以|能|可|来|亲自|亲手|自己|自行|要|会|有机会|试着|试试|不妨|一起|上台|直接|动手|上手){0,5}"
    r"(?P<action>操作|试[穿用跳]|开窑|拆装|演示|示范|转动|调节|控制|触碰|操控|登台|上台|拆开|启动|组装|安装|翻拍|装订|演唱|打孔|按下|推[动拉]|走位|掌镜|指挥|切换)")
_INVITE = re.compile(
    r"(?:亲自|亲手|轮到你|换你|自己来|交给你|让你|上手试|体验一把|你也可以来试)|"
    r"(?:^|[，。！？])(?:来|试着|试试|请|可以|动手)(?:来|自行)?(?:上手|操作|动手|拆装|拆开|触碰|上台)")
_FALSE_CONSENT = re.compile(
    r"(?:每人|每位同学|每个人|全员|所有人|全体|统一|依次|轮流|必须|务必|需要|请大家|都要)"
    r"(?:都|要|须|在最后|一起|参加|上台|留下|必须|进行|参与){0,5}"
    r"(?P<action>录音|合影|拍照|分享|发言|朗读)")
_TEMPORARY = re.compile(r"拟定|拟邀|计划中|如有变动|能否|另行确认|待定|视情况|可能|如有需要|尚未|未定")


def alone(source):
    return bool(_VIEW.search(source))


def exact_scope(row):
    """Keep exclusive roles and measured comparisons intact in every type of post."""
    return bool(_EXCLUSIVE.search(row) or claim_check.measured_change(row))


def protected(source):
    """Return intact public sentences, never a staff note or a partial quotation."""
    found=[]
    for row in editorial.sentences(source):
        if (len(row)>160 or editorial.private_note(row,source) or editorial.STEP.match(row)
                or re.search(r"[<>#*]|https?://",row)):
            continue
        if exact_scope(row) or _RIGHTS.search(row) or alone(row) or editorial.NO_DETAIL.search(row) or editorial.ENTRY_RULE.search(row) or editorial.intermission(row,source):
            found.append(row)
    return list(dict.fromkeys(found))


def missing(source, body):
    """Permit formatting changes around a protected claim, never a changed quantity or role."""
    def plain(text):
        return re.sub(r"[\s*#>]", "", text).rstrip("。！？")
    shown = plain(body)
    return [s for s in protected(source) if plain(s) not in shown]


def _allowed(action, source):
    # Multiple activities may share a room. The host demonstrating one tool
    # does not forbid readers from using a different one explicitly offered.
    for line in re.split(r"[，。！？；\n]", source):
        if action not in line or _VIEW.search(line) or _TEMPORARY.search(line):
            continue
        if re.search(r"(?:参加者|参与者|观众|同学们|你们?|每人|每组|大家)(?:也)?(?:轮流|可|能|来|负责|自行|亲自|自己|练习|将|一起|跟着)",line):
            return True
    return False


def issue(text, source):
    """Treat second-person questions and affirmative invitations as claims too."""
    if not text or text in source:
        return ""
    for m in _FALSE_CONSENT.finditer(text):
        if re.search(r"无须|无需|不必|不要求|不用|不需要|不强制|不让|没有要求|不限制", text[max(0,m.start()-5):m.start()+2]):
            continue
        action=m["action"]
        if any((action in s or action in ("发言","分享") and re.search("发言|分享",s))
               and re.search(r"自愿|不强制|可以不|只听|旁听|由本人决定|不点名|不用轮流",s)
               for s in editorial.sentences(source)):
            return "原文允许自行决定，不要改成全体参加"
    restricted=alone(source)
    demo=bool(re.search(r"演示|示范|由.{1,12}完成|负责", source))
    if not restricted and not demo:
        return ""
    for m in _READER.finditer(text):
        action=m["action"]
        if _allowed(action,source):
            continue
        if (restricted or any(action in s and re.search(r"演示|示范|由.{1,12}完成|负责",s)
                              for s in editorial.sentences(source))):
            return "请保留原操作人，不能把示范或专人操作写成读者动手"
    if restricted and _INVITE.search(text) and not re.search("无需|不能|不必|禁止|切勿|不可|不得",text):
        return "材料限制了操作权限，请核对谁可以动手"
    return ""

# These clauses are easy to invert even if every noun and number is present.
# Check them alongside the plan, before the layout reviewer sees the prose.
_REWARD=re.compile(
    r"奖品|礼品|礼物|纪念品|奖状|奖金|抽奖|伴手礼|赠品|人手一份|人人有份|"
    r"(?:进门|到[场店]|到场者|到场的同学|来|报名|入场|入校|签到|参加|参与|完成|参赛)(?:活动|互动|比赛|即可|就能|者|均|都|可|即|就){0,3}"
    r"(?:有礼|[获领]赠|送出|送给|送(?!往|至|达|到)|得礼|领到|领取)|免费送|包邮送|免费领|随到随领|一律赠送")
_LIMIT_COUNT=r"[一二三四五六七八九十百千两\d]+"
_POST_LIMIT=re.compile(rf"(?:限投|限交|限发|每人(?:可(?:以)?|至多|最多|只可)?(?:投稿|提交|交|投|上传))\s*{_LIMIT_COUNT}")
_RESTRICTED_SHARING=re.compile(r"(?:只|仅)在(?:组|小组|班|社团|社|队|课|活动|现场)内|不外传|不公开|不发表|不外发|不发布|未获授权|不得外传|限内部")
_BROADCAST=re.compile(r"公开(?:展出|展示|发布|发表|分享|传播|播出|放映|展映|推送|刊登)|对外(?:展出|发布|展示|推送|转发)|"
                      r"(?:上传至?|发到|登上|刊登在?|发布在?|发布至)(?:学校|社团|学院)?(?:官微|官网|公众号|网站|网上|社交平台)|全校(?:展示|公开|展出)")
_HANDS_ON=re.compile(r"(?:大家|同学们?|参与者|观众|自己|你们?|自行|亲自)(?:也|都|能|可|可以|亲自|直接|上手|亲手|动手|自行|来|试着){0,5}(?:操作|使用|操控|调试|拆装|上手|实操)")
_OBLIGATION=re.compile(
    r"(?:必须|务必|务须|(?:请|须|需|得|要)(?:自行|自己)?|切记|一定要|记得|别忘(?:记)?)(?:提前|自己|自行|随身)?"
    r"(?:准备|携带|带上|自带|自备|备好|带(?!给|来分享|来表演))|"
    r"(?:没带|未带|忘带|不带|未携带).{0,12}(?:无法|不能|不可|不得|谢绝)|必带|必备物品|统一自备|一律自带")
_OPTIONAL=re.compile(r"自愿|可以自[备带]|可自[备带]|选带|可选|有条件|自[备带]也可|不用带|不必|不强制|无需|不要求|不需要|不必自带")
_FREE_ACCESS=re.compile(r"(?:没(?:有)?报(?:上名?|名|到)|未(?:能|成功)?报(?:上名?|名)|没抢到|未获(?:得)?名额|无(?:需|须)预约|"
                        r"不(?:用|必|需要)?报名|不预约|未预约|没预约|未入选|未中签|没[有]?名额|未报上)"
                        r"[^。！？；\n]{0,16}(?:照样|也能|也可|仍可|都能|就能|可以|可直接|直接(?:参加|加入|进场)|[能可]参加|[能可]体验)")
_SCORE_LOSS=re.compile(r"(?:倒扣|扣除?|减)(?:[零一二三四五六七八九十百两半0-9.]+)?分")
_NO_LOSS=re.compile(r"(?:不会|不予|不|无须|免|无需|没有|并未|不作|不进行|无)(?:倒扣|扣除?|减)(?:[零一二三四五六七八九十百两半0-9.]+)?分")
_QUOTA=re.compile(rf"仅收|仅招|名额(?:为|共|只|仅|有限)|限额|限招|限报|上限(?:为|是)?{_LIMIT_COUNT}人|招满即止|报满(?:即|为)止|"
                  rf"(?:最多|只能|仅能|至多|只)(?:有|收|招|限|容纳|接受|允许)?{_LIMIT_COUNT}[个名人位]")
_EXPERIENCE=re.compile(r"现场实操|动手实操|现场实拍|现场跟拍|实拍练习|[亲动]手拍摄|手把手带你拍|每个人都能上手")


def redemption_pair(a,b):
    """Join only consecutive token and redemption lines of the same list."""
    if (re.match(r"^(?:于|在|用于|可在|可于|能够在|可用于).{0,30}兑[换奖]",b)
            and re.search(r"(?:币|券|凭证|票|积分|兑换码)[”」》）]?[，,]?$",a)):
        return a.rstrip("，,")+"，"+b
    return ""


def neutral_reward(row):
    """The local typesetter may remove a list marker or a stand-alone invitation.

    A complete reward clause is still required verbatim. In particular a
    numbered threshold or a condition after the reward must never disappear.
    """
    plain=re.sub(r"^\d{1,2}\s+(?=(?:奖励|奖项|奖品|奖金|参赛奖励|获奖福利|比赛奖励)\s*[:：])","",row.strip())
    return re.sub(r"[，,](?:丰厚的?|精美的?)?奖品等你来拿[。！!]?$","。",plain)


def promise_issue(text,source):
    """A question can raise uncertainty. It cannot itself grant permission or a reward."""
    def pieces(s):
        return [v for word in re.split(r"[。！!；;\n]|(?<=[？?])",s)
                if (v:=re.sub(r"[\s*#>]+","",word))]
    evidence=pieces(source)
    exact=set(evidence)
    original=source.splitlines()
    for row in original:
        if _REWARD.search(row) and (compact:=neutral_reward(row))!=row:
            exact.update(pieces(compact))
    for left,right in zip(original,original[1:]):
        if joined:=redemption_pair(left.strip(),right.strip()):
            exact.update(pieces(joined))
    # The ordered contest formatter drops a leading list number only. Do
    # not drop any actual eligibility clause or threshold from the evidence.
    exact.update(re.sub(r"^(?:[（(]?\d{1,2}[）)、]|[①-⑳])","",row).rstrip("：:")
                 for row in evidence if re.fullmatch(r"(?:[（(]?\d{1,2}[）)、]|[①-⑳])(?:证书及)?奖[品项]设置[：:]?",row))
    # A whole list item is evidence with or without a purely typographical
    # prefix. Never strip a decimal, a range, a score or a condition.
    exact.update(m[1] for row in evidence if (m:=re.fullmatch(
        r"(?:\d{1,2}[.．、](?!\d)|[（(][一二三四五六七八九十\d]{1,2}[）)]|[①-⑳])([\u4e00-\u9fff].{2,})",row)))
    closed=any(_RESTRICTED_SHARING.search(v) for v in evidence)
    exclusive=any(_EXCLUSIVE.search(v) or _VIEW.search(v) for v in evidence)
    for s in pieces(text):
        if s in exact or any(s.removeprefix(label)==v for label in ("报名","原报名说明","报名方式","活动对象","对象")
                             if s.startswith(label) for v in evidence):
            continue
        if closed and _BROADCAST.search(s):
            return "作品或分享有范围限制，不能自行扩展成公开展示"
        if exclusive and _HANDS_ON.search(s) and not _allowed("操作",source):
            return "设备由指定人员操作，不应另邀参与者操作"
        if _POST_LIMIT.search(s):
            return "投稿数量与原文不一致，请保留数量和单位"
        if _REWARD.search(s):
            # The condition may be the only difference between a draw and a giveaway.
            return "赠品或获奖条件没有原句支持"
        if _OBLIGATION.search(_OPTIONAL.sub("",s)):
            return "请核对自备物品，不能把可选写成必带"
        if _FREE_ACCESS.search(s):
            return "未报名或未入选时可以参加哪些环节须保留原句"
        if _QUOTA.search(s):
            return "报名上限没有原句支持，预计人数不能当成限额"
        if _SCORE_LOSS.search(s):
            if not any(_SCORE_LOSS.search(v) for v in evidence):
                return "扣分说法没有原文依据"
            if re.search(r"(?:扣分|减分)(?:吗|么|不|嘛)[？?]$",s) and not re.search(r"为什么|为何|肯定|一定",s):
                continue
            if _NO_LOSS.search(s) and not _SCORE_LOSS.search(_NO_LOSS.sub("",s)):
                if any(_NO_LOSS.search(v) for v in evidence) and not any(
                        _SCORE_LOSS.search(_NO_LOSS.sub("",v)) for v in evidence):
                    continue
            return "得分条件或扣分方向可能有变化"
        if _EXPERIENCE.search(s) and not any(_EXPERIENCE.search(v) for v in evidence):
            return "活动资料没有写明可以现场实操"
    return ""
