"""Keep participant-facing rules outside the model's editable prose.

The writer can place whole cards by ID. All values resolve locally from the
same verified public text. Never accept an ID as permission to change a rule.
"""
from dataclasses import dataclass
import hashlib
import re

from . import editorial, guided_draft, participation, reader_turn, section_copy


@dataclass(frozen=True)
class Card:
    label: str
    lines: tuple
    evidence: tuple

    @property
    def rows(self):
        return (("## "+self.label,) if self.label else ()) + self.lines


# Text before/after a range is just as important as the digits. Only fold
# redundant qualifiers on an entire, bounded expression with the same unit.
_NUMBER = r"(?:[1-9]\d{0,3}|[一二两三四五六七八九十百]{1,4})"
_RANGE = re.compile(rf"最少不低于\s*({_NUMBER})\s*(张|页|幅|篇|人|份|件|本|首|分钟)[，,、]?\s*最多不超过\s*({_NUMBER})\s*\2")
_HARD = re.compile(
    r"自愿|匿名|同意|保密|入场|凭证|资格|限[定于时]|上限|至少|至多|不超过|"
    r"不得|必须|自[备带]|允许|仅[限可能]|迟到|报名|签到|提前|轮空|录音|撤回|"
    r"得分|计分|扣分|加分|每题|评奖|一等奖|每[人组队]|每位|同时[兼选]|不能兼|"
    r"仅供|不对外|操作|自选|每场|份数|免[费票]|限额|每件|声明|投稿|提交|截止|实名"
)
_EMBARGO = re.compile(r"[<>]|https?://|www\.|[【\[（(](?:已)?(?:隐去|略去|脱敏|删除|隐藏|遮挡)|(?:^|\s)QQ\s*[:：号]",re.I)
_HEADING = re.compile(r"^[^#*\n<>@]{2,15}$")
_HEADS = {"征集与评选":"从交稿到公布", "证书及奖品设置":"奖项和领取", "评选要求":"评选看什么",
          "参赛要求":"参赛前要知道的", "赛程":"记下这几个日子", "征稿要求":"投稿前对一遍"}


def _clean_start(line):
    if re.search(r"[①-⑳].+[②-⑳]",line):
        return line
    m=editorial.STEP.match(line)
    return m[1].strip() if m else line.strip()


def precise(line):
    """A card may separate clauses but never split off an exception or change its scope."""
    # Literal clauses covered by the existing participation checker take precedence.
    if participation.protected(line) or re.search(r"[“”「」《》()（）]",line):
        return (line,)
    text=_RANGE.sub(lambda m:"至少"+m[1]+m[2]+"，最多"+m[3]+m[2],line)
    if len(text)>56 and re.search(r"[；;](?!但|除|其余|如|若|仅|否则|或|未|不|领完|另)",text):
        parts=re.split(r"(?<=[；;])(?!但|除|其余|如|若|仅|否则|或|未|不|领完|另)",text)
        if all(len(p.strip())>=9 for p in parts):
            return tuple(p.strip() for p in parts)
    return (text,)


def _key(text):
    return re.sub(r"[\s，,。；;：:、*#()（）]","",text)


def _is_in(text, rows):
    s=_key(_clean_start(text))
    return any(s and s in _key(r) for r in rows)


def _group_title(label, rows):
    if label=="赛程" and not any(re.search(r"\d月|\d日|\d号",row) for row in rows):
        return label
    if label=="证书及奖品设置" and not any(re.search(r"领取|领完",r) for r in rows):
        return "奖项设置"
    return _HEADS.get(label,label) if _HEADING.fullmatch(label) else "参与提示"


# Outcomes cannot be reconstructed from isolated numbers. Keep the relevant
# subject, condition and result together, even across a semicolon.
_OUTCOME = re.compile(r"(?:若|则|者|将|未|使其|立即|视[为作]|直接|自动|违反|否则|就|后|[，,]).{0,22}(?:淘汰|出局|弃权|判负|失效|作废|无效|退赛|失去资格|取消.{0,6}资格|无法入场)")
SCORE = re.compile(r"(?:获胜|胜出|桂冠|拔得头筹|名列前茅|第[一二三]名|夺得|战胜|夺冠|冠军|亚军|季军|负于|获奖|晋级|夺得|领先|逆转|赢得(?!了?.{0,10}(?:喝彩|好评|欢呼|赞赏|掌声|称赞|喜爱|认可))|不敌|追平|反超|比分|绝杀|[0-9一二三四五六七八九十]\s*比\s*[0-9一二三四五六七八九十]|(?<!\d)(?:\d{1,3}[∶–-]\d{1,3}|\d{1,3}[：:]\d|\d{2,3}[：:]\d{2,3}(?=胜|负|获|战|不敌|险|落|击|逆|赢|输|晋|领先|比分))(?!\d))")


_PARTICIPANTS=re.compile(
    r"(?:到场|参加|参与|出席|报名|入围|进入[初决复预]赛|本次活动|此次活动|本次比赛|共有|共计).{0,18}\d{1,5}(?:人|名|位|支|组)|"
    r"\d{1,5}(?:人|名学生|名同学|名选手|位选手|支队伍)(?:参加|到场|报名|入围|参与|进入[初决复预]赛)|"
    r"\d{1,5}\s*[名位](?:专业|学生|大众|特邀|现场)?(?:评委|评审|评议员|评选代表).{0,26}(?:评|投票|点赞|打分)")


_BOUND=re.compile(
    r"至少|至多|最[多少]|不少于|不[低高]于|不(?:超过|多于|小于|大于)|起[征步]|[上下]限|每(?:份|幅|件|队|组|名选手|人|次|个队|本)|"
    r"限(?:交|投|报|选|定|制|额)|分辨率|[Jj][Pp][Ee]?[Gg]|文件(?:大小|名)|"
    r"(?:名额|人数|时长|时间|数量|规格|比例|尺寸|格式|费用|提前|截止|迟到).{0,15}(?:[0-9一二三四五六七八九十]|不限)|"
    r"(?:工作人员|协会|社团|主办方|承办方|现场).{0,6}提供.{0,22}(?:材料|工具|器材|用具|纸笔)|"
    r"严禁|自带|自备|自愿|选填|必填|可不(?:交|参加|操作|分享|署名)|需[要得]?(?:交|签|提交|报名|提供|领取|带|携带|出示)|"
    r"仅(?:对|可|能|限)|[不免无](?:可以?)?(?:兼报|需要?(?:报名|准备|参加|带|交|预约)|收费|收取|可以?参加|计入|拍照|拍摄|录音|录制|公开)|"
    r"(?:不可以|可以|允许|禁止|不得)(?:提前|自行|同时|自愿|自选|带稿|脱稿|分享|兼报|匿名|代领)|"
    r"团体规模|入场签到|入场时间|自由组队|不要求|不按|奖项|[个团参]人?队?奖[：:]|等奖|兑换|兑奖|"
    r"获(?:得|赠)|奖品|名额|学分|德育分|第二课堂|安全第一|谨慎报名|留意天气|有受伤风险|通知方式|"
    r"集章|参与奖|录取名单|盖章|每支|报名成功|录取条件|请假|无故缺|报名后|志愿时长|自愿|无法参赛|"
    r"击中|完成时长|积分|签到|计分|得分|每超时|同分|缴费|入场券|每\d+min|满分|[0-9]分[；;，,。]|"
    r"视为放弃|视作放弃|服装选择|不建议穿|衣服不要|定时补水|设有补给站|竞技形式|采用.{0,12}形式|"
    r"(?:若|如果|如遇|遇到|遇上|一旦|因).{1,16}(?:天气|下雨|暴雨|取消|改期|延期|调整)")


# A whole public sentence belongs to the reader when it answers "what would
# I do on this shift?", "what can I try?" or "may I enter?". Do not let a
# later shortening pass discard the only answer along with a flagged number.
_STAFF=re.compile(r"招募(?:校园|活动|服务|迎新)?(?:志愿者|工作人员|讲解员|助理|引导员)|"
                  r"(?:志愿者|工作人员|讲解员|助理|引导员|服务岗).{0,8}(?:招募|招聘|岗位|报名|招新|征集)")
_DUTIES=re.compile(
    r"(?:工作|服务|岗位|志愿)(?:内容|任务|职责|要求|说明|范围|安排|还?包括)[：:]?\S{4}|"
    r"(?:志愿者|工作人员|讲解员|引导员|服务岗|值班员|志愿服务).{0,16}"
        r"(?:负责|需|协助|帮助|须|穿|佩戴|发放|分发|递水|准备|解答|引导|引路|指路|指引|维护|整理|搬运|值守|接待|讲解|巡查|带领|带队|带.{1,6}去)|"
    r"(?:需经|经|岗前).{0,10}培训.{0,8}(?:上岗|持证|到岗)|"
    r"(?:[可不]以?|允许|不得|不可|支持|只限|只能).{0,9}(?:个时段|个班次|个岗位|跨岗|多选|连报|兼报)|"
    r"(?:问卷|表单|申请|报名).{0,9}(?:不可|不再|不能|无法|不得).{0,4}(?:改|撤|重复)|"
    r"(?:根据|按照?|以).{0,14}(?:先后|抽签|面试|顺序).{0,12}(?:录取|遴选|入选|通知|确定)")
_ELIGIBILITY=re.compile(
    r"(?:不得|不准|可兼|不能兼|不可兼|允许兼|不得兼|禁止兼|只可兼|可同时|不允许兼)报|"
    r"(?:体检|健康|保险|资质|资格|在读).{0,8}(?:证明|材料|合格|证书|记录)|"
    r"(?:不能|不许|禁止|不准|不可|不得|不建议|必须|须|务必|需要).{0,8}(?:穿|佩戴|配备|携带|防护|戴好|检录|热身)|"
    r"(?:[参选]赛者?|运动员|参赛队员|参赛选手).{0,15}(?:[须需]|应当|必须|禁止|不得).{0,8}(?:签|出示|提供|提交|穿|佩戴|检录)")
_RESULTS=re.compile(
    r"(?:评出|获评|获得|荣获|获颁|摘得|分获|共设|评选出|评出了|产生了).{0,22}(?:[金银铜]奖|[一二三特]等奖|最佳.{0,6}奖)|"
    r"(?:[金银铜]奖|[一二三特]等奖|最佳.{0,6}奖)\s*[：:]?\s*[0-9一二三四五六七八九十]+(?:人|支|名|队|组|件|项|个)")
# Preserve the *condition* for an award and any quantity limit in the same
# sentence. Merely suppressing an invented benefit can also erase a real one.
_BENEFIT=re.compile(
    r"(?:达成|完成|答对|达标|通关|成功|集齐|集满|解开|限时|满足).{0,36}(?:可[以获得领兑赢]|获赠|获奖|兑换|奖品|礼品)|"
    r"(?:可|有机会|即|将|能)(?:以)?(?:获|领|赢|兑换|得到).{0,22}(?:限量|奖励|礼|文创|纪念|奖|券|积分|学分|时长)|"
    r"(?:赠品|纪念品|奖品|礼品|限量).{0,14}(?:领完|发完|送完|为止|数量有限)")
# Record size, named roles and activity structure as a single assertion.
# Don't require the writer to reproduce arithmetic from disconnected digits.
_SCOPE=re.compile(
    rf"{_NUMBER}\s*(?:余|多|来)?(?:个)?(?:国家|地区|学校|所高校|学院|社团|支队伍|支队|组队伍|家单位).{{0,30}}(?:同学|学生|师生|参加|参赛|参与|参展|队伍)|"
    rf"{_NUMBER}\s*(?:名|位)(?:[\u4e00-\u9fff]{{0,8}})(?:研究生|本科生|学生|师生|志愿者|社员|成员|同学|选手|队员|讲师|老师|校友).{{0,24}}(?:组织|设计|策划|负责|分成|分为|参与|带领|制作|搭建|布置|准备|开设|出席)|"
    rf"(?:设计|设置|分成|分为|设下|设有|共设|规划)(?:了|成)?\s*{_NUMBER}\s*(?:道|个|大|处|项)?(?:关卡|关|展区|体验点|体验站|主题区|项目|站点|环节|展台)")
_BOOTH=re.compile(r"(?:(?:[一二三四五六七八九十\d]+楼|[A-Za-z]{3,}|[一二三四五六七八九十\d]+层).{0,10}(?:展位|摊位|展台|游戏|展区|有人|同学们|参与者)|"
                  r"(?:展位|摊位|体验点|打卡点|展台).{0,10}(?:设在|位于|在).{1,15}[，,])")
_MENU=re.compile(r"(?:体验区|体验站|体验摊|互动区|摊位|游园会|打卡点|工作坊|活动项目|体验项目|体验环节|互动项目|体验内容|体验活动)")


# A schedule imposes conditions on combinations, not just on individual slots.
MULTIPLE=re.compile(r"(?:(?:比赛|项目|排班)?时间|赛程|场次|时段|日程|项目).{0,12}(?:无|不|有|没有|不得|避免)?(?:冲突|撞场|重叠|错开)|"
                    r"(?:兼报|兼项|多报|一人[多两]项|(?:同时|选|连|重复)报.{0,6}(?:多项|多个项目|[轮场项次]))")
_ENTRY=re.compile(
    r"(?:\d{1,2}月\d{1,2}[日号]|(?:初赛|复赛|入围赛|半决赛|决赛|季军战|复活赛|淘汰赛|小组赛|排位赛|预赛).{0,12}(?:安排|排在|设在))"
    r".{0,26}(?:初赛|复赛|入围赛|半决赛|决赛|季军战|复活赛|淘汰赛|小组赛|排位赛|预赛|低年级组|高年级组|选拔赛|\d{1,2}月\d{1,2}[日号].{0,8}(?:讨论|辩题))|"
    r"(?:初赛|复赛|半决赛|决赛|预赛|淘汰赛|小组赛|排位赛|季军战).{0,20}(?:安排|排在|设在|日期|定于|定在|时间为).{0,6}\d{1,2}月\d{1,2}[日号]|"
    r"(?:领队|教练|裁判|赛前|选手).{0,18}(?:会议|联席会|说明会|抽签会|开会|报到)|"
    r"(?:会前|会上|开会时|赛前|活动前).{0,12}(?:提交|上交|缴纳|出示|检录|抽签)|"
    r"(?:合唱|群舞|组队|每[个支]?[队组]|队伍|团体|参赛|上场|人数|班次|演出|表演|队员).{0,10}"
       r"\d{1,4}\s*[到至~～–—－﹣-]{1,2}\s*\d{1,4}\s*(?:位|人|名)|"
    r"(?:名额|报名顺序|录取顺序|额满|满员|招满|报满|先报先得)|"
    r"(?:报名表|报名材料|报名信息|伴奏|参赛作品|稿件|报名文件).{0,72}(?:发到|发邮件|交至|发送|递交|提交|邮寄|上传|发至|邮箱)|"
    r"(?:[上下午早晚]午?|晚间|场次|时间段)[:：]?\s*\d{1,2}[:：]\d\d(?:[、，,]\s*\d{1,2}[:：]\d\d)+|"
    r"(?:前|决出|录取)[一二三四五六七八九十\d]{1,3}名.{0,12}(?:获|进入|晋级|奖励|决赛)|"
    r"(?:初赛|决赛|另评|另设|另颁|单设).{0,28}(?:另评|最佳|另设|优秀|奖杯|奖牌|礼券|奖品)|"
    r"(?:达到|打到|打成|打至).{1,12}(?:分差|平[，,]|封顶)|(?:奖金|奖励)(?:分别|为|[：:]).{1,32}元")
# Do not bind the digits of a clock time as if they were a score.
_RESULT_FACT=re.compile(
    rf"(?:初赛|决赛|资格赛|入围|决出|比赛|晋级|评出|产生|排名).{{0,34}}(?:前{_NUMBER}名|{_NUMBER}强)|"
    rf"{_NUMBER}(?:余|多|来)?(?:家|个|所|支|间|名)(?:校属|校园|学生|参赛|参展|青年)?"
       r"(?:社团|团学组织|学生组织|协会|志愿服务队|俱乐部|学院|学校|高校|参赛队)(?!的)|"
    rf"{_NUMBER}(?:余|多|来)?(?:人|位|名|支)(?:师生|队伍|选手|代表队|同学|学生|读者|队员|社员|志愿者)?"
       r"(?:踊跃|积极|现场|线上|通过|共同|到场|先后|正式|参加了){0,2}(?:报名|到场|参赛|参加|参与|入场)|"
    r"(?:筹得|筹集到|募得|募捐到|善款|义卖收入|捐款总额).{0,14}\d+(?:\.\d+)?(?:万)?元|"
    r"(?:善款|款项|义卖所得|剩余物资|全部收入).{0,12}(?:捐赠|捐给|赠予|捐往|用于|汇入|汇往|转交)|"
    r"(?:签署|签订)(?:了)?.{1,22}(?:协议|备忘录|合作书|意向书)|"
    r"\d{1,5}份.{0,18}(?:赠出|送出|发出|发放完|领完|派送|交付)")
# Protect instructions and results as meaningful whole statements. A date,
# numbered list or an incidental number in a story alone is not sufficient.
_CONDITIONS=re.compile(
    r"(?:不(?:看|限|要求).{0,9}经验|零基础(?:也|亦)?(?:可|能)|无需.{0,8}(?:经验|基础)|停收|停止(?:接收|受理|领号|发票|排队|检票|入场)|以.{1,12}(?:补齐|提交|付费|签到)时间为准|"
    r"提交(?:完整|参赛|报名|队员).{0,6}(?:材料|名单|信息)|(?:在|请在)(?:最后|第[一二三四\d]+)一?栏(?:勾选|填)|"
    r"(?:录取|取|入选|接纳)前[一二三四五六七八九十百\d]{1,4}(?:队|组|人|名|位|支)|"
    r"(?:超过|超出|超额|入选|名额|符合条件|报名者).{0,42}(?:抽签|摇号|选拔|通知|补录|排队|按序)|"
    r"(?:座满|售完|发完|领完|取完|约满|额满|满额)(?:即止|即停|为止|截止|不补)|"
    r"(?:过时|超时|迟到|逾期|缺项|补交|补齐|未到|错过).{0,28}(?:作废|为准|计算|退回|取消|作弃权|让给|视为|不再|顺延)|"
    r"(?:[每各]人|每位|每名|[一每]支队伍).{0,20}(?:只能报|只可报|限制|仅限|限报|不可代|不得代|仅能领|限领)|"
    r"(?:免费|不收费|自费|自备|自带|需带|换取|退回|带走|领取|领回|取回|归还).{0,32}(?:带|押金|自备|提供|出售|不得|不可|不能|仅限|凭|自行)|"
    r"(?:[0-9]{1,2}月[0-9]{1,2}[日号]|[0-9]{1,2}[:：]\d\d).{0,22}(?:取回|回来拿|补领|领号|取号|归还|停收)|"
    r"(?:无|不接受|不接|不提供|暂不|不走|无需|不收取|仅限|只限|只接受).{0,9}(?:预约|报名|线上申请|代领|备件|现场申请|维修|收费|费用)|"
    r"(?:不受理|都不接|一概不收|不予办理|仅面向|不能代领|不可代领|座满为止))")
_QUANTITY=re.compile(
    r"(?:[0-9]{1,6}(?:\.\d{1,2})?|[二三四五六七八九十百千万两]{1,6})(?:余|多|来)?\s*"
    r"(?:人次|个名额|人|位|名|份|万?元|支|队|组|场|届次|张|段|条|册|本|票|件|套|箱|项|种|幅|件套|棵|个名字)")
_REPORTED=re.compile(
    r"收回|回收|选出|选中|挑[了出]|征到|收到|收集|交回|原始片段|试听台|售出|售卖|售书|义卖|募得|筹集|"
    r"捐出|捐赠|送给|送达|送进|送往|入库|转交|购置|结余|净收入|入账|扣除|划入|用于|实际|到场|签到表|"
    r"有效票|投票|得票|票数|试售|每天限|每日限|入选|参展|获奖|晋级|筛选|确认发布|展出了|签收|最终|共计")
_CONTRAST=re.compile(
    r"(?:未能|并未|取消了|没有|并无|全程|全数|均未|也没|没能|从未).{0,20}"
    r"(?:实拍|观测|上台|天台|露天|登台|发放|补领|出售|对外|上线|存档|录制|拍摄|演出|线上|赛果|举行|出场|送达|入选|上场)|"
    r"(?:暂时不|暂不对外|暂未开放|只有现场|仅供现场|仍未开放|仍未确定|不再补|禁止转载|没有线上|有待|再根据.{1,12}讨论)|"
    r"(?:线上|试用|试听|开放|领取|试售|展出|展览).{0,32}(?:为止|截止|结束|限量|暂未)|"
    r"(?:隐私|私人谈话|个人信息|撤回|授权).{0,22}(?:撤|删|去除|允许|确认|发布|移除)")


# Participant-facing rules that the writer may otherwise omit when editing
# out a sentence containing numbers or a condition.
_READER_RULE=re.compile(
    r"(?:不能|不得|不允许|不可|严禁).{0,10}(?:提前|延后|自行更改|代为|代办|改动|推迟)|"
    r"(?:须|需|务必|必须)(?:使用|用|凭|带上|出示).{1,16}(?:打卡|签到|核验|检录|进场|入场)|"
    r"(?:赛|项目|选手|队员|任务).{0,22}(?:\d+分钟内|限时.{0,8}分钟).{0,30}(?:顺序|完成|打卡|找|经过|抵达)|"
    r"(?:赛|场|轮).{0,30}(?:按|依照|按照)(?:规定|指定)?顺序.{0,12}\d+个|"
    r"(?:须|需|要求|请|必须).{0,10}(?:同时提交|统一提交|还须提交|另交)|"
    r"(?:主办|承办|协办)(?:单位)?[：:].{2,38}(?:会|队|部|团|协会|中心|社|学院|大学)$")
_RECORDED_ACTION=re.compile(
    r"(?:[0-2]?\d[:：]\d\d|\d{1,2}时.{0,5}分).{0,34}(?:准时|正式)(?:开赛|开始|开幕|开演)|"
    r"(?:正式|准时)(?:开赛|开始|开幕|开演).{0,8}(?:[0-2]?\d[:：]\d\d|\d{1,2}时)|"
    r"(?:还可|可以|还能|可将|能够|能把).{0,12}(?:带走|带回家)|"
    r"(?:汇报展|作品展|展览|展出|展会).{0,26}(?:率先|拉开帷幕|启幕|揭幕|开幕)|"
    r"\d{1,2}月\d{1,2}日.{0,18}(?:联袂|携手|联合|共同).{0,30}(?:市集|展览|演出|展会)")


def confirmed_rows(detail,binding):
    """Resolve marks against the *entire* approved text, before filtering it.
    A line number alone must never retarget a mark after an insertion or edit.
    """
    if binding is None:
        return ()
    if (not isinstance(binding,dict) or set(binding)!={"digest","lines"}
            or not isinstance(detail,str) or binding["digest"]!=hashlib.sha256(detail.encode()).hexdigest()):
        raise ValueError("活动内容已变化，请重新核对重点句，或清除标记。")
    picks=binding["lines"]
    rows=detail.split("\n")
    if (not isinstance(picks,list) or not 1<=len(picks)<=6
            or any(type(i) is not int or not 1<=i<=len(rows) for i in picks)
            or sorted(set(picks))!=picks):
        raise ValueError("重点句必须对应已确认的活动内容，按顺序选 1 到 6 行。")
    result=tuple(rows[i-1].strip() for i in picks)
    if any(not row or len(row)>500 or "\r" in row for row in result):
        raise ValueError("重点句须为已核对的完整短段。")
    return result


_SUBMIT_BY=re.compile(r"(?:队长|领队|申报人|申请人)(?:请|须|需)(?:在|于)(?:20\d\d年)?\d{1,2}月\d{1,2}[日号]"
                      r"(?:(?:上午|下午|晚上|中午|晚)?\d{1,2}(?:点|时|[:：]\d\d)(?:\d{1,2}分)?)?之?前")
_FILE=re.compile(r"提交(?:完整|报名|参赛|队员|的){1,4}(?:名单|报名表|材料|信息)[。！]?")
_FLOURISH=re.compile(r"[，,](?:共同演绎|既是.{1,22}(?:核心平台|重要平台)|标志着.{1,28}(?:新阶段|新篇章)|"
                     r"让(?:知识|爱心|青春).{1,24}(?:绽放|萌发|传递)|"
                     r"充分展现|充分体现|充分彰显|尽显.{2,15}风采|展现出.{1,15}风貌|彰显了|展示了.{1,20}良好风貌)")
_PROTECTED_TAIL=re.compile(r"\d|名额|至少|必须|不得|仅限|限量|可获|条件|领取|[奖章队分时次]|获胜|[一二三四五六七八九十百]+[个项名组位人]|但|除|若|将|拟|报名|署名|退款|截止|赠送|设有")


def _concise(text):
    """Remove a freestanding invitation or evaluative coda; never clip its facts."""
    text=participation.neutral_reward(text)
    text=re.sub(r"^(?:财务组|账务组|统计组)(?:刚|已|已经)?(?:统计|核对|确认)(?:完|过)?[：:](?=.{2,36}(?:收入|元|售出|份))","",text)
    text=re.sub(r"^(?:[1-9]\d?[.．](?=20\d\d年)|[1-9]\d?\s+(?=[\u4e00-\u9fff]{2,5}[：:]))","",text)
    text=re.sub(r"[，,](?:活动|比赛|参赛)?项目(?:具体|详情)?(?:如下表|见下表)[:：。]?$","。",text)
    # A separate table is not reproduced. Keep a parenthetical correction
    # from the same sentence, even if the pointer is surrounded by a time.
    text=re.sub(r"[，,](?:各个?|具体)?(?:活动|比赛)?项目(?:比赛)?(?:时间|赛程|安排)(?:详?见|如)下表"
                r"(?=（(?:最终|具体|正式).{2,38}为准）[。！]?$)","",text)
    if m:=_FLOURISH.search(text):
        coda=text[m.end():]
        if (len(text[:m.start()])>=12 and not re.search(r"[；;]",coda)
                and not _PROTECTED_TAIL.search(coda)
                and not re.search(r"[“《「（][^”》」）]*$",text[:m.start()])):
            text=text[:m.start()]+"。"
    # An absent photo/table cannot supply a name or result. Retain every
    # preceding score, rule and qualifier, never infer a list of winners.
    text=re.sub(r"[，,；;](?:(?:具体|比赛|竞赛|评选|获奖|晋级|入选|入围|获奖者|最终|分组|决赛){0,3}"
                r"(?:结果|情况|名单|名次|成绩|排名))(?:详?见下[表图]|如下(?:图|表)?(?:所示)?)[：:。]?$","。",text)
    # A fundraising result does not depend on a general acknowledgement.
    if _RESULT_FACT.search(text):
        text=re.sub(r"^在[^。；\d]{3,32}(?:鼎力|大力|共同)?支持下[，,](?=.{0,12}(?:筹得|筹集到|募得))","",text)
    if re.search(r"(?:送达|验收|交付|签收|入库|转交|已发完)$",text):
        text+="。"
    return text


def _menu(sentence):
    """Prefer short, concrete programme lists over vague counts of activities."""
    return bool(_MENU.search(sentence) and 10<=len(sentence)<=150 and
                re.search(r"包括|分别|有|分为|设[有置了]?|开[放设]|涵盖|[：:]|体验了|尝试了",sentence) and
                re.search(r"[^、，。]{2,}、[^、，。]{2,}(?:、|以及|和|与|及)[^、，。]{2,}",sentence))


def _sentences(text):
    return (p.strip() for p in re.split(r"(?<=[。！？])|\n",text) if p.strip())


def build(f,*,pinned=()):
    """Read ONLY the public detail. The caller already stripped non-public fields."""
    text=f["detail"]
    if not text or f["mode"] not in ("预告","回顾"):
        return []
    def visible(t):
        return bool(t and not _EMBARGO.search(t) and not guided_draft.internal_line(t,text))
    groups=editorial.contest_parts(text) if f["mode"]=="预告" else []
    covered=[]
    cards=[]
    for label,entries in groups:
        original=tuple(s for s in entries if visible(s))
        if not original:
            continue
        ready=tuple(line for s in original for line in precise(s))
        if not visible(label):
            label="参与提示"
        cards.append(Card(_group_title(label,original),ready,original))
        covered.extend(original)
    if f["mode"]=="预告":
        # Lists of benefits often have no verbs per line. Keep their common
        # heading so an award is not misrepresented as a universal gift.
        rows=text.splitlines()
        for i,head in enumerate(rows):
            if not re.fullmatch(r"(?:活动福利|活动奖励|比赛奖励|奖品清单|活动权益|参赛奖励|获奖福利|录取条件)[：:]?",head.strip()):
                continue
            bundle=[]
            for item in rows[i+1:i+10]:
                if (not visible(item) or len(item)>85 or re.match(
                        r"^(?:活动|注意|对象|时间|地点|费用|说明|报名|.*?截止|第.{1,3}环节|主办|承办)",item)):
                    break
                bundle.append(item)
            if bundle and not any(_is_in(s,covered) for s in bundle):
                # A broken line explaining how to redeem a token is not an
                # additional prize. Preserve the source lines independently.
                joined=[]
                for value in bundle:
                    if joined and (pair:=participation.redemption_pair(joined[-1],value)):
                        joined[-1]=pair
                    else:
                        joined.append(value)
                cards.append(Card(head.strip("：: "),tuple(joined),tuple(bundle)))
                covered.extend(bundle)
    # A qualifying sentence may follow a manually numbered paragraph. The
    # generic sentence checker deliberately skips such paragraphs; capture
    # permissions from the unnumbered version too.
    required=participation.protected(text)
    # Even model-marked rows must still occur verbatim in the public subset.
    marked=set(pinned).intersection(text.splitlines())
    if f["mode"]=="预告":
        required+=list(reader_turn.protected_demo(text))+section_copy.locked(text)
        required.extend(s for s in _sentences(text) if _OUTCOME.search(s) or _BOUND.search(s)
                        or _ELIGIBILITY.search(s) or _BENEFIT.search(s) or MULTIPLE.search(s) or _ENTRY.search(s)
                        or _CONDITIONS.search(s) or _READER_RULE.search(s))
        if _STAFF.search(f.get("name","")):
            required.extend(s for s in _sentences(text) if _DUTIES.search(s))
        for raw in text.splitlines():
            if editorial.STEP.match(raw) and not groups:
                line=_clean_start(raw)
                if _HARD.search(line) or participation.protected(line):
                    required.append(line)
    else:
        required=[s for s in required if participation.exact_scope(s) or editorial.NO_DETAIL.search(s)]
        required.extend(s for s in _sentences(text) if SCORE.search(s) or _PARTICIPANTS.search(s)
                        or _RESULTS.search(s) or _SCOPE.search(s) or _BOOTH.search(s) or _RESULT_FACT.search(s)
                        or (_QUANTITY.search(s) and _REPORTED.search(s)) or _CONTRAST.search(s) or _RECORDED_ACTION.search(s))
    if f["mode"]=="预告":
        required.extend(s for s in _sentences(text) if editorial.public_form(s))
        # The submitter and time may be a separate verified fragment before
        # the form instruction. Keep the two complete assertions adjacent.
        for a,b in zip(text.splitlines(),text.splitlines()[1:]):
            if _SUBMIT_BY.fullmatch(a) and _FILE.fullmatch(b):
                required.extend((a,b))
    required.extend(s for s in _sentences(text) if _menu(s))
    required.extend(s for s in text.splitlines() if s in marked)
    # Keep a specific time attached to its audience. When one line contains
    # only a date, it qualifies the adjacent activity, not the whole event.
    if f["mode"]=="预告":
        rows=text.splitlines()
        if re.search(r"招募|岗位|班次|志愿者",f["name"]):
            for s in rows:
                if visible(s) and re.search(
                        r"(?:岗位|工作时段|报名时间|报名窗口|录取原则|录取规则|入选通知|招募人数|名额|随机抽签|排班|服务时长)|"
                        r"(?:\d{1,2}\s*[:：]\s*\d{2}|\d{1,3}\s*(?:名|人))",s):
                    required.append(s)
        for i,row in enumerate(rows):
            if re.search(r"\d{1,2}\s*[:：]\s*\d\d",row) and visible(row) and re.search(
                    "摊主|入场|展板|领取|结束|签到|入馆|集合|交换|出发|开场|放票|领票|检票",row):
                if i and re.fullmatch(r"(?:20\d\d年)?\d{1,2}月\d{1,2}[日号]",rows[i-1]):
                    required.append(rows[i-1])
                required.append(row)
    literal=set(participation.protected(text))|set(reader_turn.protected_demo(text))
    def source_order(s):
        pos=text.find(s)
        return (pos if pos>=0 else len(text),-len(s))
    clean_required={raw:_key(_clean_start(raw)) for raw in required if visible(raw)}
    for raw in sorted(clean_required,key=source_order):
        s=raw.strip()
        if any(clean_required[raw] in other and len(other)>len(clean_required[raw]) for other in clean_required.values()):
            continue
        if not visible(s):
            continue
        if any(_key(v) in _key(_clean_start(s)) for v in covered if len(_key(v))>6):
            # Do not consider a second condition covered by a shorter one.
            remainder=_key(_clean_start(s))
            for v in covered:
                remainder=remainder.replace(_key(v),"")
            if not remainder or (groups and re.fullmatch(r".{1,12}(?:要求|设置|规则|流程)",remainder)):
                continue
        if _is_in(s,covered):
            continue
        clean=_clean_start(s)
        # Preserve the exact text of independently checked conditions.
        if s in literal or f["mode"]=="回顾":
            clean=s
        else:
            clean=re.sub(r"^(?:其)?(?:核心|游戏|活动)规则(?:简单(?:而巧妙|易懂)?)?[:：]\s*(?=.{8})","",clean)
            clean=re.sub(r"^[（(][一二三四五六七八九十]{1,3}[）)]\s*(?=.{4})","",clean)
        if s not in literal:
            clean=_concise(clean)
        if not clean or not visible(clean):
            continue
        parts=(clean,) if s in literal or f["mode"]=="回顾" else precise(clean)
        cards.append(Card("",parts,(s,)))
        covered.append(s)
    return _bundle(cards,text)


def _bundle(cards,text):
    """Group adjacent premises, consequences and dates under one movable ID."""
    if not cards:
        return []
    def position(c):
        return min((text.find(s) for s in c.evidence if s in text),default=len(text))
    def category(c):
        line=c.lines[0]
        for label,pattern in (
            ("赛前准备","联席会|领队会|赛前会|开会时|会上提交"),
            ("时间与场次",r"场次安排|(?:上午|下午|晚间)[:：]\s*\d{1,2}[:：]"),
            ("比赛规则","每局|每球|分差|封顶|场地交换|交换场地"),
            ("参赛提醒","安全|伤害|过敏|补给|衣服|天气|保护自己|活动取消|不建议穿|服装|尖锐物"),
            ("成绩怎么算","积分|扣分|每超时|计分|完成时长|取消参赛资格|总时长|满分|记分|扣[0-9]|额外获得"),
            ("获奖与参与","奖品|领奖|参与奖|团队奖|个人奖|一等奖|奖项|兑换|兑奖|集章|拍照打卡|获赠|[0-9]学分"),
            ("确认与请假","名单|录取|请假|人员确定|通知方式|信息反馈|放弃|缺勤"),
            ("活动现场","签到|预约|领取|摊主|活动期间|进场|入场|展板|打卡|出发一组|点位|盖章|上台|轮流|淘汰")
        ):
            if re.search(pattern,line):
                return label
        return ""
    result=[]
    # A real event date located above a time window must travel with it.
    date_only=re.compile(r"(?:20\d\d年)?\d{1,2}月\d{1,2}[日号]")
    ordered=sorted(cards,key=position) if all(not c.label for c in cards) else cards
    for c in ordered:
        if result and not c.label:
            last=result[-1]
            if (not last.label and len(c.lines)==len(last.lines)==1
                    and _SUBMIT_BY.fullmatch(last.lines[0]) and _FILE.fullmatch(c.lines[0])
                    and "\n".join((last.lines[0],c.lines[0])) in text):
                result[-1]=Card("",(last.lines[0]+c.lines[0],),last.evidence+c.evidence)
                continue
            tag=category(c)
            date=date_only.fullmatch(last.lines[-1])
            close=position(last)<position(c) and position(c)-position(last)-sum(len(s) for s in last.evidence)<=6
            if not last.label and close and (date or (tag and tag==category(last) and
                    (len(cards)>=5 or tag in ("赛前准备","时间与场次","比赛规则")) and len(last.lines+c.lines)<=5 and sum(map(len,last.lines+c.lines))<=218)):
                result[-1]=Card("",last.lines+c.lines,last.evidence+c.evidence)
                continue
        result.append(c)
    return result


def resolve(rows,cards,audit):
    """Insert each local card at most once. Restore any omitted card with an audit note."""
    used=set()
    result=[]
    restored=[]
    def add(n):
        used.add(n)
        result.extend(cards[n-1].rows)
    for line in rows:
        if match:=re.fullmatch(r"@([1-9]\d{0,2})",line):
            index=int(match[1])
            if index<=len(cards) and index not in used:
                add(index)
            continue
        # A writer might quote the original instead of inserting the ID.
        if any(_key(line)==_key(s) for c in cards for s in c.lines+c.evidence):
            continue
        result.append(line)
    for n,card in enumerate(cards,1):
        if n not in used:
            restored.append(n)
            add(n)
    if restored:
        audit["restoredCards"]=restored
    return result


def intact(body, cards):
    """Check final paragraph presence and internal order, ignoring extra emphasis."""
    rows=[r.replace("**","").strip() for r in body.splitlines() if r.strip() and not r.startswith("##")]
    compact="".join(_key(s) for s in rows)
    for card in cards:
        # In a submission the layout may move exactly the same sentence to
        # the signup block, or split a long line at punctuation.
        start=0
        for line in card.lines:
            key=_key(line)
            if not key:
                continue
            idx=compact.find(key,start)
            if idx<0:
                return False
            start=idx+len(key)
    return True
