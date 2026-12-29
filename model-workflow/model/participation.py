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
