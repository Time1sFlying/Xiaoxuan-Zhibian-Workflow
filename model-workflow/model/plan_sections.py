"""Boundaries in an incoming plan, before a writer sees the public material.

Labels describing a shift assignment belong to the whole line. An isolated
heading also covers its list until a new document section. A public sentence
about a staff demonstration, training for volunteers or a reader's ticket
stays eligible.
"""
import re

_MARK = r"(?:#{1,6}\s*|[一二三四五六七八九十]+[、．]|[（(][一二三四五六七八九十]+[）)]|(?:[（(]?\d{1,2}[.．、)）]|[①-⑳]))"
_PREFIX = r"^\s*(?:" + _MARK + r"\s*)?"
_STAFF = (
    r"内部(?:备注|流程|安排|说明|分工)|(?:工作人员|志愿者|工作|任务|后勤|场务|人员|宣传|后期|执行|筹备|值班|拍摄)分工|"
    r"(?:执行|人手|人员|值班|工作人员|场务|后勤)安排|内部备料|(?:发稿|排版|文案|采编|编辑|配图|选图|美编|发布)(?:备注|提示)|给(?:美编|场务|编辑|后勤|宣传组)|物[料资](?:清点|清单)|材料清单（内部）|"
    r"负责人|(?:经费|活动)?预算|经费|报销|排班表|写作(?:风格|要求|方向|提示)|排版(?:要求|参考)|风格(?:参考|样例|要求)|"
    r"(?:题图|配图|封面|宣传|文案)(?:建议|要求|风格|参考|说明|提示词)|参考(?:推文|样稿|文案|素材)|编辑建议"
)
# Kept separate from a public rule for a *participant* submitting a poster.
DESK = re.compile(
    r"(?:(?:这次|本次|本期|本篇|这篇)?(?:宣传图|推送用图|宣传海报|推文首图|发布文案|封面图|海报上|推送时|发稿时|排版时|发布时)"
    r"(?:上|里|的|时)?(?:请|记得|直接|写上|写清|建议|务必|改成|别|用|不要|标明|首选|注意|需要)|"
    r"(?:给(?:主编|小编|编辑|美编|场务|采编|后勤|宣传组)|(?:周报|推文|本期)?(?:排版|文案|美编|选图|编辑|发稿|配图)(?:备注|说明|建议|提示|要求))\s*[：:]|"
    r"(?:照片|配图|插图|题图|封面|首图)(?:首选|用第|优先选)|(?:共享盘|内部网盘|群文件|值班群|备货单|签收单|内部备料|供社内分工)|"
    r"(?:这一段|这部分|此处|这里)(?:有视频|有照片|插图|配图|放图|放[一两三\d]张))")
PRIVATE = re.compile(_PREFIX + r"(?:" + _STAFF + r")\s*"
                     r"(?:[（(【\[]\s*(?:仅供)?(?:内部|组内|社内|工作人员)(?:使用|版|可见|参考|专用)?\s*[）)】\]]\s*)?"
                     r"(?:[：:]|$)")
_NEXT = re.compile(r"^\s*(?:#{1,6}\s+|[一二三四五六七八九十]+[、．]|[（(][一二三四五六七八九十]+[）)])")
_PUBLIC = re.compile(_PREFIX + r"(?:活动(?:目的|流程|内容|对象|时间|地点|信息|安排)|主要安排|其他事项|其他说明|"
                     r"温馨提示|注意事项|参加须知|参与须知|报名(?:方式|须知|要求|时间|截止)?|"
                     r"参与方式|参加方式|现场流程|入场须知|补充说明|对外说明|公开说明)\s*(?:[：:]|$)")
# A chore in a separate sentence is different from a public admission rule
# such as “请比工作人员提前半小时到场” or “等工作人员到场后再入场”.
CHORES = re.compile(
    _PREFIX + r"(?:工作人员|值班同学|后勤组|干事|志愿者|场务)(?:需|须|将|请|统一|负责)?"
    r"(?:提前(?:[一二三四五六七八九十两半百\d]+(?:个?小时|分钟|刻钟))?(?:到场|集合|到岗)(?:准备)?"
    r"|(?:提前)?(?:领取|归还|清点|搬运|整理|收拾|摆放|回收|搬回)(?:剩余|备用|活动|借用的)?"
    r"(?:钥匙|工具|物料|桌椅|饮水箱|物资|器材|立牌|路牌))"
    r"(?:[。；！]|$|，(?:会前|事先|统一|布置|检查|打开|准备|归还|恢复|清点|收回|整理))"
)


def visible_lines(text):
    for _,line in visible_rows(text.splitlines()):
        yield line


def visible_rows(lines):
    """One-based positions let the local reader navigate only public spans."""
    hidden = False
    for position,raw in enumerate(lines,1):
        line = raw.strip()
        match = (PRIVATE.match(line) or re.fullmatch(_PREFIX + r"(?:现场|人员|拍摄|当日|执行)?安排[（(](?:仅)?供(?:社内|内部|组内|工作人员)分工[)）]",line))
        if match:
            # A labelled sentence is self-contained. An actual section title
            # (possibly followed by a colon alone) is a boundary.
            hidden = hidden or not line[match.end():].strip()
            continue
        if hidden:
            if not (_NEXT.match(line) or _PUBLIC.match(line)):
                continue
            hidden = False
        yield position,raw


# Reader instructions frequently occur after the last numbered step or
# outside a “活动流程” section. Keep the full sentence, including exceptions.
REMINDER = re.compile(
    r"自带|自行携带|(?<!无)需备|(?:无[须需]|不必|不用|请|须|需|可)自备|凭.{0,12}(?:入场|签到|入馆)|"
    r"(?:每[人位组队]|每位同学)(?:最多|至少|仅限|限[领取做用购选带报]|只[能可限]|上限)|"
    r"仅[限对]|不接受|不提供|不计入|不允许|不能(?:代|兼|中途|入场)|不得(?:代|兼|转|携带)|"
    r"(?:只|仅)(?:能|可|限)在.{0,14}(?:观看|操作|试听|观摩|旁听|使用|展示|播放|分享)|"
    r"(?:另行|再次|重复|逐一|单独)(?:确认|报名|登记)|(?:不再|尚未|允许|无需|须|需要|请)(?:现场|提前|单独|另行)?报名|"
    r"(?:仅|只|不)(?:在.{0,12})?(?:外传|回放|播放|公开展示)|可以只听|可只看|(?:发言|分享|参与|合影)(?:完全)?自愿|"
    r"(?:全程|现场|录音|照片|影像|视频|内容|文件|记录|原件|资料|音频|作品|材料)?(?:不[做作予再]?|不会|不得|无须|无需|禁止)"
    r"(?:对外)?(?:存档|存储|留存|外传|上传|录像|录制|录屏|录音|拍摄|拍照|公开|试吃|爬楼|上[下楼]|走楼梯|参加全程)|"
    r"(?:(?:现场|录音|照片|影像|视频|资料|原件|文件|材料|作品|内容|音频|留言).{0,18})(?:销毁|删除|清除|匿名|仅供|仅限|仅用于)|"
    r"(?:可(?:以)?|允许|无需|不用|不必)(?:只|仅|随时|直接|自行|全程|选择|不参加).{0,14}"
    r"(?:参与|参加|旁听|观看|离开|退出|离场|停止|中止|跳过|休息|撤回|发言|朗读|负责|操作|代领|换组|拒绝)|"
    r"(?:无障碍|轮椅|电梯|坡道|楼梯|无台阶|无须登楼|无须爬楼|无障碍通道).{0,24}"
    r"(?:开放|可用|关闭|暂停|通行|可走|入口|直达|绕行|不通|故障|维修|到达|同行)|"
    r"(?:允许|可(?:以)?|请勿|不能|禁止|不必|不用)(?:全程|自行)?(?:旁听|试吃|拍摄|录音|跳过|触碰|动手|爬楼)"
)
LABEL = re.compile(_PREFIX + r"(?:温馨提示|特别提醒|友情提示|其他事项|其他说明|参与须知|参加须知|入场须知|"
                   r"注意事项|参加前|报名须知|参与要求|准备事项|携带物品|个人准备)\s*[：:]\s*")
SIGNPOST = re.compile(_PREFIX + r"(?:活动目的|活动意义|活动背景|活动宗旨|活动目标|主要安排|现场安排|活动流程|活动内容|"
                     r"活动信息|其他说明|其他事项|注意事项|参加须知|参与须知|活动安排)\s*[：:。]?$")


def public_demo(label, text):
    """A public task performed by the presenter, or a participant check-in."""
    if (re.search(r"准备|分工|内部|签到表|物料|物资|场务|签到台|名单|安排专人|负责签到|试音|彩排|对接|工作人员", label + text)
            or re.search(r"主持人|组长|值班|志愿者|场务|干事", label)):
        return False
    return bool(
        re.match(r"^(?:主持人|讲解员|组长|领队)(?:会|先|将|带大家|现场|用|给大家|向大家|和大家)", text)
        and re.search(r"示范|演示|示例|分享|演奏|讲[解述]|朗读|读|报一遍|唱|展示|带读|介绍|领读", text)
        or re.match(r"^(?:(?:参与者|参加者|大家|同学们)(?:先|请|须|需)?|请)?在[^，。]{1,18}(?:签到|集合)", text)
    )
# A purpose header, a statement of an educational aim and an actual lead
# have different jobs. Keep any eligibility, pledge or unresolved fact.
_PURPOSE = re.compile(
    r"^(?:活动(?:目的|宗旨|意义|目标)[：:]|"
    r"为了?(?:进一步)?(?:丰富|促进|培养|增进|增强|提升|培养|提高|加强)|"
    r"通过[^。]{2,24}，(?:以期|旨在)?(?:丰富|促进|提升|培养|增进|增强|提高|加强)|"
    r"让更多[^，。]{1,12}(?:了解|认识|接触|感受))"
)
_SPECIFIC = re.compile(
    r"[0-9“”《》「」]|[一二两三四五六七八九十][人场次名件组队]|"
    r"截止|名额|面向|报名|登记|每[人组队]|参加|实物|领取|欢迎|请|务必|要求|提供|承诺|免费|"
    r"对象|允许|自愿|学分|自备|现场|不得|不能|禁止|不再|取消|若|遇雨|仅|须|需要|待定|暂定|可选|限于"
)


def preamble(sentence):
    return bool(SIGNPOST.fullmatch(sentence) or
                (_PURPOSE.match(sentence) and not _SPECIFIC.search(sentence)
                 and not REMINDER.search(sentence) and len(sentence)<=60))
