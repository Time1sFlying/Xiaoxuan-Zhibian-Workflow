"""Optional, local source selections for blank fields in the plan reader.

Each value is one exact substring. Nothing here adds facts, completes a date,
or joins a separate slogan, school name or room onto a proposed value.
"""
from datetime import date
import re

from . import notice, plan_pages, plan_review, plan_sections


_KEYS = ("name", "account", "date", "place", "detail", "signup")
_NUM = r"(?:[（(][一二三四五六七八九十\d]+[）)]|[一二三四五六七八九十\d]{1,3}[、.．）)]|[①-⑳])?"
_PREFIX = rf"^(?:[#*•-]+\s*)?{_NUM}\s*"
_PRIVATE = re.compile(
    r"人员信息|已省略|省略]|隐去|已删|联络|邮箱|邮件|微信|群号|加群|交流群|群聊|私信|私聊|"
    r"电话|手机|学号|姓名|身份证|联系|老师处|负责人|通讯录|住址|宿舍|寝室|小区|住宅|家里|家中|"
    r"公寓|家庭地址|门牌|[路街弄巷]\s*\d+\s*号|内部|保密|值班|排班|后勤|筹备|彩排|"
    r"执行单位|执行部门|名单|预算|经费|报销|个人信息|[<>@＠]|https?[:：]|www\.|QQ|"
    r"(?:\d[\s.－-]*){7,}", re.I)
_UNSAFE = re.compile(
    r"上(?:届|次|回|一届|学期|年度)|去年|往年|往届|往期|原定|原计划|曾经|曾举办|已于|早在|此前|历史上|"
    r"拟(?:定|于|举办|开展|举行)|初定|暂定|待定|待核|调整|改期|延后|另行|取消|延期|备选|待确认|待通知|待公布|"
    r"估计|预计|拟议|可能|计划(?:在|将|举办|开展|举行)|有变|尚未|旧稿|参考案例|假定|假想|曾于|前一届|"
    r"已结束|已过期|已截止|已关闭|已满额|过期|失效|暂停|作废|变更|更正|改为|改至|改到|更改|推迟|"
    r"不再|暂不|未能|未定|不得|不能|不可|严禁|禁止|假如|假设|如果|能否|示例|例如|参考模板|请勿|草案|草稿|初稿")
_SECTION = re.compile(_PREFIX + r"(?:活动内容|活动流程|活动项目|活动安排|主要内容|具体活动|"
                      r"分项活动|比赛项目|活动细则|分项安排|人员分工|工作安排|附[件录表]\d*)\s*[：:]?$")
_SESSION = re.compile(_PREFIX + r"(?:第[一二三四五六七八九十\d]+(?:场|站|讲|期|轮|阶段)|"
                      r"(?:场次|分会场|子活动|项目|活动)[一二三四五六七八九十\d]+|初赛|复赛|决赛)"
                      r"(?=[：:（(\s]|时间|地点|报名|活动|比赛|讲座|$)")
_TITLE_END = re.compile(r"(?:活动|比赛|竞赛|大赛|联赛|挑战赛|选拔赛|团体赛|讲座|报告会|展览|展演|典礼|晚会|论坛|"
                        r"工作坊|读书会|交流会|分享会|训练营|体验营|游园会|音乐会|嘉年华|市集|"
                        r"跳蚤市场|沙龙|招新|征集|节|宣传周|宣传月|建设月|教育月)$")
_DOCUMENT = r"(?:策\s*划\s*[案书]|方案|(?:的)?通知)"
_COVER = re.compile(r"^(?:#{1,4}\s*)?(?:(?:[\u4e00-\u9fff]{1,26}(?:大学|学院|团委|委员会|协会|学校|书院))?"
                    rf"关于(?:举办|开展|举行))?(.{{3,62}}?){_DOCUMENT}$")
_LABEL = re.compile(_PREFIX + r"(?:总活动|活动|赛事|比赛|竞赛|项目)?(?:全称|名称)\s*(?:[：:]\s*(.*))?$")
_TOPIC = re.compile(_PREFIX + r"(?:活动|比赛|讲座|赛事)主题\s*(?:[：:]\s*(.*))?$")
# Quotes can contain commas. The alternatives do not overlap, even on a
# malformed line with no closing quote.
_HOLD = re.compile(
    r"(?:(?:决定[，,]?|安排|现将|组织|将|特此|特|共同|联合|正式)(?:在(?:本校|校内|[^。；，]{1,18}中))?"
    r"(?:组织开展|开展|举行|举办|组织)(?:了)?|特别策划(?=\s*[“「])|"
    r"(?:大学|学院|学校|协会|团委|委员会|教务处|指导下|支持下|(?:面向|针对)[\u4e00-\u9fff]{2,18}?)"
    r"(?:举办|开展|举行)(?=以[“「]|(?:[\u4e00-\u9fff]{2,14}(?:大学|学院|书院|学校))?第|20\d{2}|[“「]))"
    r"(?:以[“「][^“”「」\n]{2,38}[”」]为主题的)?"
    r"(?:此次|本次|一场|一次)?\s*"
    r"((?:“[^“”\n]{1,45}”|「[^「」\n]{1,45}」|《[^《》\n]{1,45}》|[^“”「」《》，,。？！；;：:\n]){1,60})"
    r"(?=》?[，,。；;！]|$)")
_THEMED = re.compile(r"(?:^|[，,。；])((?:第[一二三四五六七八九十\d]+届|20\d{2}年度?).{2,26}?)以[“「].{2,40}[”」]为主题")
_COMMITTEE = re.compile(r"(?:成立|设立)([^，,。；：:]{3,55}?)组委会(?=[，,。；]|$)")
_EDITION = re.compile(r"本届([\u4e00-\u9fff]{3,14})以“[^”]{2,40}”为主题")
_ATTACHMENT = re.compile(r"^附件\s*[一二三四五六七八九十\d]*\s*[：:]\s*([^：:。；]{5,55}?)"
                         r"(?:作品(?:递交|报送|提交)要求|参赛须知|参赛规则|报名表|竞赛规程)$")
_HOST = re.compile(_PREFIX + r"\d?\s*(?:校内|活动|总)?主办(?:单位|机构|方)?\s*(?:[：:]\s*(.*))?$")
_BY = re.compile(r"(?:^|[，,。；])(?:本次|此次|本届)?(?:活动|比赛|赛事)?由([^，,。；：:]{2,65}?)(?:联合|共同)?主办(?=[，,。；]|$)")
_ORG = re.compile(r"[\u4e00-\u9fff·A-Za-z]{0,30}(?:大学|学院|系|学校|书院|团委|团总支|委员会|"
                  r"学生会|协会|学会|社团|社|俱乐部|中心|辅导站|图书馆|博物馆|工作室|学工部|工作处|教务处)")
_HOST_BAD = re.compile(r"承办|协办|指导|主办|支持|代表|负责人|宣传组|工作组|事务组|各部门|志愿者招募|"
                       r"组织部|执行|项目组|筹备|各学院|邀请|参与|参加|[本我][校系院社]|^[我由和与为]|"
                       r"希望|要求|安排|各部门|委托|推荐|组织方|老师|主席|成员|负责人")
_SUBJECT = re.compile(r"(?:^|[，,。；！])([\u4e00-\u9fff·]{2,32})(?:决定|将|特|联合)(?:举办|开展|举行)$")


def _title(value):
    """Only concrete event names, never the purpose or a slogan by itself."""
    if not 3 <= len(value) <= 62 or re.search(
            r"^(?:[（(]?[一二三四五六七八九十\d]+(?:[、．）)]|\.(?!\d{2}[\u4e00-\u9fff]))|第[一二三四五六七八九十\d]+场)|"
            r"^(?:以|于|在|了|为|由|本届|本次|一系列|一项|一些|有关|各类|此次|相关|关于|组织|活动|报名|参加|请|支持|邀请)|"
            r"[：:；;。！？@#<>\[\]【】|\t]|\d{1,2}月\d{1,2}[日号]|通知|策划|方案|举行|举办|"
            r"开展|参与|参加|报名|负责|承办|主办|组织工作|要求|部门|具体时间|工作安排|如下|以及|等活动", value):
        return False
    if _ORG.fullmatch(value) or value.endswith("环节") or re.fullmatch(
            r"(?:校园|主题|公益|系列|宣传|学生|学校|线上|线下|文体|社团|文化|大型|校级)+活动", value):
        return False
    if re.search(r"(?:活动|比赛|大赛|讲座|展览|工作坊|沙龙|音乐会)[、及与和]", value):
        return False
    return (value.count("“") == value.count("”") and value.count("《") == value.count("》")
            and bool(re.search(r"[\u4e00-\u9fffA-Za-z]", value)))


def _after(rows, i, match):
    number = rows[i][0]
    value = (match[1] or "").strip()
    if not value and i+1 < len(rows) and rows[i+1][0] <= number+3:
        number, value = rows[i+1]
    return number, value


def _headers(rows, offer, multi):
    editions = set()
    has_roles = any(re.search(r"主办|协办|承办|执行部门|组织单位", s) for _, s in rows)
    for i, (n, s) in enumerate(rows):
        if _SECTION.fullmatch(s) or _SESSION.match(s) or _CREW.fullmatch(s):
            break
        if len(s) > 900 or _UNSAFE.search(s):
            continue
        if m := _LABEL.fullmatch(s):
            pos, value = _after(rows, i, m)
            if _title(value) and not _column(value):
                offer("name", pos, value, "原文的名称栏，请核对全称", 5)
        if m := _TOPIC.fullmatch(s):
            pos, value = _after(rows, i, m)
            if _title(value) and _TITLE_END.search(value):
                offer("name", pos, value, "活动主题含活动类型，请核对是否为全称", 1)
        next_is_document = (i+1 < len(rows) and rows[i+1][0] <= n+3
                            and re.fullmatch(_DOCUMENT, rows[i+1][1]))
        if i < 3 and ((m := _COVER.fullmatch(s)) or next_is_document):
            title = m[1].strip() if m else s
            if title.endswith("活动") and _TITLE_END.search(title[:-2]):
                title = title[:-2]
            if _title(title) and _TITLE_END.search(title) and not re.search(r"^[一二三四五六七八九十]+、", title):
                offer("name", n, title, "方案标题，请核对总活动全称", 4)
        if i < 8:
            for m in _HOLD.finditer(s):
                title = m[1].strip()
                if re.fullmatch(r"“[^”]+”|《[^》]+》|「[^」]+」", title):
                    title = title[1:-1].strip()
                if title.startswith("学校“"):
                    title = title[2:]
                typed = (_TITLE_END.search(title) or (title.endswith("”") and _TITLE_END.search(title[:-1])
                         and _ORG.fullmatch(title.partition("“")[0])))
                if _title(title) and typed:
                    offer("name", n, title, "开篇写明举办的活动，请核对全称", 3)
                    if not multi and not has_roles and (host := _SUBJECT.search(s[:m.start(1)])):
                        if _ORG.fullmatch(host[1]) and not _HOST_BAD.search(host[1]):
                            offer("account", n, host[1], "开篇写明举办方，请核实主办身份")
        for pattern in (_THEMED, _COMMITTEE):
            if (m := pattern.search(s)) and _title(m[1]) and _TITLE_END.search(m[1]):
                offer("name", n, m[1], "方案说明中的活动名，请核对届次和主题", 2)
        if (m := _EDITION.search(s)) and not _PRIVATE.search(s):
            editions.add(m[1])
        if m := _HOST.fullmatch(s):
            pos, value = _after(rows, i, m)
            # A following unlabelled institution may be a second co-host.
            if any(0 < k-pos <= 1 and _ORG.fullmatch(t) for k, t in rows[i+1:i+3]):
                continue
        elif m := _BY.search(s):
            pos, value = n, m[1]
        else:
            continue
        value = value.rstrip("。；;")
        if (2 <= len(value) <= 70 and not _HOST_BAD.search(value)
                and all(_ORG.fullmatch(org.strip()) for org in re.split(r"[、,，]", value))):
            offer("account", pos, value, "总方案标明的主办单位" if multi else "原文明确标注主办，请核对单位", 2)

    # A form may be for another activity. Require an independent mention in
    # the introduction and an edition or year in the attachment title.
    if not multi and len(editions) == 1:
        short = next(iter(editions))
        confirmed = []
        for n, s in rows:
            if ((m := _ATTACHMENT.fullmatch(s)) and _title(m[1]) and m[1].endswith(short)
                    and not _PRIVATE.search(s) and not _UNSAFE.search(s)):
                if _TITLE_END.search(short) and re.search(r"20\d{2}年|第[一二三四五六七八九十\d]+届", m[1]):
                    offer("name", n, m[1], "附件和正文都提到这项活动，请核对届次", 2)
                    confirmed.append(n)
        if len(confirmed) == 1:
            return confirmed[0]


_WEEKDAY = r"[（(](?:星期|周)[一二三四五六日天][）)]"
_DAY = (r"(?:20\d{2}\s*年\s*)?(?:0?[1-9]|1[0-2])\s*月"
        rf"(?:\s*(?:(?:[12]\d|3[01]|0?[1-9])\s*[日号](?:\s*{_WEEKDAY})?|[上中下]旬))?")
_CLOCK = r"(?:(?:上午|下午|中午|晚上|晚|早)?\s*(?:[01]?\d|2[0-3])[:：][0-5]\d)"
_TIME = rf"{_DAY}(?:\s*{_CLOCK})?(?:\s*[-–—－~～至到]{{1,2}}\s*(?:{_DAY}(?:\s*{_CLOCK})?|{_CLOCK}))?"
_DATE = re.compile(_TIME)
_CALENDAR = re.compile(r"(?:(20\d{2})\s*年\s*)?(\d{1,2})\s*月(?:\s*(\d{1,2})\s*[日号]"
                       rf"(?:\s*({_WEEKDAY}))?)?")
_EVENT = r"(?:活动|讲座|比赛|竞赛|赛事|展览|展演|演出|沙龙|音乐会|工作坊|分享会|读书会)"
_EVENT_DATE = re.compile(_PREFIX + _EVENT + r"(?:时间|日期)\s*(?:[：:]\s*(.*))?$")
_INTRO = re.compile(rf"{_EVENT}(?:定于|将于)\s*({_TIME})"
                    r"(?:\s*在([\u4e00-\u9fffA-Za-z0-9·]{2,35}))?(?:正式)?(?:举行|举办|开展|开幕|开讲|开赛)(?=[，,。；！]|$)")
_ROOM = re.compile(r"(?:礼堂|会场|报告厅|教室|会议室|活动室|图书馆|操场|体育馆|广场|剧场|"
                   r"教学楼|实验楼|球场|运动场|展厅|音乐厅|草坪|剧院|楼[A-Za-z]?\d{2,4}室?)$")
_DETAIL = re.compile(_PREFIX + r"(?:形式|活动形式|比赛形式|竞赛形式|体验内容|活动玩法|比赛内容|竞赛内容|"
                     r"活动内容|现场体验|参赛内容)\s*(?:[：:]\s*(.*))?$")
_ACTION = re.compile(r"(?:参赛题目(?:须|应|需|必须)从.{2,45}(?:官网|题库|题单).{0,20}(?:选择|选取)|"
                     r"(?:本次|此次)活动以.{2,24}为(?:创作)?载体[，,](?:鼓励|邀请|请)(?:师生|学生|同学|参与者).{6,110}|"
                     r"(?:现场|届时)?(?:参与者|参赛者|观众|同学们|参加者)(?:可以|可|将|将会|需|须)"
                     r"[^。；]{0,32}(?:亲手|动手|现场|分组|轮流|依次|一起)(?:制作|体验|完成|展示|创作|绘制|演奏|朗读).{3,72})[。！]?$")
_SIGN_HEADER = re.compile(_PREFIX + r"(?:参与方式|报名方式|参加方式|参赛方式)\s*(?:[：:]\s*(.*))?$")
_SIGN = re.compile(
    r"(?P<subject>本次活动|本场活动|参赛者|参赛选手|参赛同学|参加者|参与者|观众|同学们|有意参加的同学)?"
    r"(?P<modal>请|须|需|需要|可|可以|均可|可直接)?(?:提前|直接|自行)?"
    r"(?:(?P<walkin>无[须需]|不需)(?:提前)?报名(?:[，,](?:可)?直接(?:到场|入场|参加)(?:即可)?)?|"
    r"(?:(?:扫码|扫描(?:下方|以下|现场|海报上?的?)?二维码|(?:通过|在)校内平台|现场登记)(?:进行|完成|在线|并)?"
    r"(?:活动)?报名)|(?:在线|扫码|扫描(?:下方|现场)?二维码)?"
    r"(?:填写(?:并提交)?|提交|递交|报送|在线填报)(?:电子|在线|活动|参赛)?(?:报名表|报名材料|申请表|报名问卷))"
    r"(?:即可)?[。！]?$")
_HEADCOUNT = r"(?:不超过|不少于|至多|至少|最多|限|共|为)?(?:[1-9]\d?|[一二三四五六七八九十]+)[人名]"
_TEAM = re.compile(r"(?:本次|此次)?(?:竞赛|比赛|赛事|大赛|参赛者|参赛选手|参赛同学)?"
                   r"(?:以组队报名形式参赛|(?:采用|采取|实行)组队报名(?:方式|形式)?|"
                   r"以(?:班级|学院|社团|小组)为单位组队报名)"
                   rf"[，,]每(?:支参赛)?队(?:成员|队员|人数)?{_HEADCOUNT}"
                   rf"(?:[，,、](?:含|包括)?(?:队长|副队长|指导教师|其他队员|队员|成员){_HEADCOUNT}){{0,6}}[。！]?$")
_SUBMIT = re.compile(r"(?:全部|所有)?参赛作品(?:均|统一)(?:以|采用)(?:电子文件|电子版|纸质版|电子稿)"
                     r"(?:的?形式)?(?:提交|报送|递交)[。！]?$")
_BAD_SIGN = re.compile(r"[，、；;]$|上交|发放|汇总|统计|群|短信|个人|信息|招募|问卷星|素拓|"
                       r"给|[交送投][往至到]|寄|发送|私发|办公室|学长|学姐|同学[处收]|部长|社长|"
                       r"截[至止]|到期|逾期|报满|满额|停止|结束|过时|未开放|关闭|尚未|"
                       r"补报|例外|凭证|回收|收集|代填|审核|缴费|缴纳|转账|保证金|附件|下图|另附|"
                       r"以下|如下|方式[一二三\d]|如需|报名后|报名成功|已报名|无需填写|不用填写|"
                       r"不需[要]?填写|不接受|暂未|请勿|不得|不要|拒绝|并非|未获|无法|仅供|[?？]")
_STAFF = re.compile(r"工作人员|志愿者|场务|筹备|宣传部|负责|安排人员|布置场地|工作群|干事|招募|招收|"
                    r"评审|评委|裁判|面试|审批|(?<!落)实习|培训人员|签到表|未报名|除外|候补|校外|另需|老师|同学处")
_CREW = re.compile(_PREFIX + r"(?:(?:活动)?前期(?:准备|宣传)|活动筹备|工作人员|志愿者|场务|后勤|人员|执行部门|内部)"
                   r"(?:招募|报名|时间|准备|安排|签到|分工|集合|培训|通知)?[：:]?$")
_COLUMNS = (_LABEL, _TOPIC, _DETAIL, _SIGN_HEADER, _EVENT_DATE, _HOST, _SECTION, _CREW)
_CELL = re.compile(r"[|｜]? *([^|｜\t]{1,32}?) *[|｜\t] *([^|｜\t]{0,300}?) *[|｜]?")
_CHANGED = re.compile(r"改期|改至|改到|改为|延期|延后|推迟|调整|变更|另行通知|以新通知为准|取消[。！]?$|已结束|已过期|有变")
_CLOSED = re.compile(r"报名(?:已经?|现已|暂时)?(?:结束|停止|关闭|截止[了。！]?$|暂停|满额|已满)|"
                     r"报名(?:时间|期限)?(?:已经?|现已)(?:截止|过期|过)|"
                     r"(?:停止|关闭|暂停|取消|不再接受|尚未开放|暂不接受)报名|名额已满|"
                     r"(?:入口|通道|二维码|链接).{0,5}(?:关闭|失效|取消|过期|未开放|不可用)")
_QUALIFIER = re.compile(r"^(?:[（(注※*]|但|除|仅|还需|另需|须|需|如|若|请同时|并|只限|限于|确认码|邀请码|"
                        r"报名后|报名成功|未报名|已报名|请另|另请|请将|请把|申请后|收到|特别说明|注意[：:])")


def _column(value):
    return (notice.is_column(value) or bool(notice.heading(value))
            or any(rx.fullmatch(value) for rx in _COLUMNS))


def _review_rows(lines):
    """Only unambiguous two-cell tables. All offsets still refer to the original row."""
    parsed = []
    for line in lines:
        s = line.strip()
        if m := _CELL.fullmatch(s):
            label, value = m[1].strip().rstrip("：:"), m[2].strip()
            if _column(label) or plan_sections.PRIVATE.fullmatch(label):
                s = label + "：" + value
        parsed.append(s)
    visible = dict(plan_sections.visible_rows(parsed))
    # A removed non-empty row still separates a heading from the next public
    # row. Keep a barrier there, while leaving actual blank lines skippable.
    return [(n, visible.get(n, "")) for n, s in enumerate(parsed, 1) if s]


def _calendar_ok(value):
    year = 2000  # Only check the calendar. No substitute year is returned.
    days = []
    for y, m, d, weekday in _CALENDAR.findall(value):
        year = int(y or year)
        try:
            days.append(date(year, int(m), int(d or 1)))
        except ValueError:
            return False
        if y and weekday and "一二三四五六日"[days[-1].weekday()] != weekday[-2].replace("天", "日"):
            return False
    if not days or days != sorted(days):
        return False
    clocks = [(int(h), int(m)) for h, m in re.findall(r"(\d{1,2})[:：](\d{2})", value)]
    return days[0] != days[-1] or len(clocks) < 2 or clocks[0] < clocks[-1]


def _sentences(s):
    """A clause after a comma or semicolon may depend on its preceding condition."""
    body = re.sub(_PREFIX, "", s, count=1)
    for sentence in re.split(r"(?<=[。！])", body):
        if sentence.strip():
            yield sentence.strip()


def _registration(s, labelled, offer, n):
    if (_BAD_SIGN.search(s) or s.count("报名") > 1 or re.search(
            r"\d+\s*[年月日号时点]|[一二三四五六日天]前|预约|受限|有条件|[。！](?:但|除|仅|还|另|须|需|如|若)|[|｜\t]", s)):
        return
    for value in _sentences(s):
        if _TEAM.fullmatch(value):
            offer("signup", n, value, "组队报名要求，请另核对提交入口和期限")
        elif _SUBMIT.fullmatch(value):
            offer("signup", n, value, "作品提交形式，请另核对递交入口和各类要求")
        elif m := _SIGN.fullmatch(value):
            if labelled or m["subject"] or m["modal"] or m["walkin"]:
                offer("signup", n, value, "原文中的参与办法，请核对入口和条件")


def _public(rows, offer, confirmed_attachment):
    for i, (n, s) in enumerate(rows):
        if _CREW.fullmatch(s):
            break
        if re.match(r"^附[件录表]", s):
            # Only a universal submission rule in a corroborated attachment
            # belongs to this event. Never read an unrelated form as instructions.
            if n == confirmed_attachment and i+1 < len(rows):
                pos, text = rows[i+1]
                if pos <= n+2 and len(text) <= 150 and not _STAFF.search(text) and any(
                        _SUBMIT.fullmatch(sentence) for sentence in _sentences(text)):
                    _registration(text, False, offer, pos)
            break
        if len(s) > 320 or _UNSAFE.search(s) or _STAFF.search(s) or re.search(r"[|｜\t]", s):
            continue
        heading = notice.heading(s)
        if not (heading and heading[0] == "date" and re.search(_EVENT, s)):
            heading = _EVENT_DATE.fullmatch(s)
        if heading:
            pos, value = _after(rows, i, heading)
            value = value.rstrip("。；;")
            if _DATE.fullmatch(value) and _calendar_ok(value) and not any(
                    _UNSAFE.search(t) or _DATE.match(t) for idx, t in rows[i+1:i+3] if pos < idx <= pos+3):
                offer("date", pos, value, "活动时间栏，请核对完整起止时间")
        for m in _INTRO.finditer(s):
            if re.search(r"报名|签[到退]|截[至止]|提交|排练|彩排|预热|准备|宣发|演练|分场|初赛|复赛|决赛",
                         s[:m.start()]) or not _calendar_ok(m[1]):
                continue
            offer("date", n, m[1], "原文写明的举办时间，请核对日期和时刻")
            if m[2] and _ROOM.search(m[2]):
                offer("place", n, m[2], "原文写明的举办地点，请核对会场")
        if m := _DETAIL.fullmatch(s):
            pos, value = _after(rows, i, m)
            if (9 <= len(value) <= 155 and not _column(value) and not _STAFF.search(value)
                    and re.search(r"可|参加|体验|参赛|选手|作品|同学|观众|每[位人组]|分组|现场", value)
                    and not re.search(r"报名|分工|宣传|如下|详见|附件|方案|联系|递交|准备工作|场次|阶段|截止|"
                                      r"负责人|(?:时间|地点)[：:]|[，、：:；;]$|初赛|复赛|决赛|[|｜\t]", value)):
                offer("detail", pos, value, "活动形式，请核对参加者可以做什么", 2)
        for value in _sentences(s):
            if _ACTION.fullmatch(value) and not re.search(r"报名|签到|截止|提交|评审|筹备|安排|宣传", value):
                offer("detail", n, value, "正文中的参与内容，请核对完整要求")
        if m := _SIGN_HEADER.fullmatch(s):
            pos, value = _after(rows, i, m)
            if value and len(value) <= 150 and not _STAFF.search(value) and not notice.heading(value):
                _registration(value, True, offer, pos)
        else:
            _registration(s, False, offer, n)


def suggest(lines: list[str], fields: dict) -> list[dict]:
    """Return at most one unambiguous selection per empty field, in UI order."""
    proof = fields.get("proof") or {}
    excluded = {k for k in _KEYS if str(fields.get(k) or "").strip()}
    for group in ("locations", "questions"):
        excluded.update(r["field"] for r in proof.get(group, ()) if r.get("conflict"))
    if excluded.issuperset(_KEYS):
        return []
    parts = (not proof.get("selected") and proof.get("parts")) or plan_review.parts(lines)
    if parts and proof.get("selected"):
        return []  # Caller needs to pass just the chosen rows with leading blank lines.
    stop = parts[0]["line"] if parts else len(lines)+1
    rows = _review_rows(lines[:stop-1])
    multi = bool(parts or proof.get("pairs"))
    labels = [h[0] for _, s in rows if len(s) <= 320 and (h := notice.heading(s))]
    labels.extend("date" for _, s in rows if _EVENT_DATE.fullmatch(s) and not notice.heading(s))
    if any(_LABEL.fullmatch(s) and (_UNSAFE.search(s) or _PRIVATE.search(s)) for _, s in rows):
        excluded.add("name")
    intros = sum(len(_INTRO.findall(s)) for _, s in rows if len(s) <= 320)
    if intros > 1 or any(labels.count(k) > 1 for k in ("date", "place", "pair", "name")):
        multi = True
    if any(re.search(r"^(?:[|｜]\s*)?(?:场次|期次|序号)(?:\s*[|｜\t：:]|$)", s) for _, s in rows):
        multi = True
    if intros and "place" in labels:
        excluded.add("place")
    stage = next((i for i, (_, s) in enumerate(rows) if _SESSION.match(s)), len(rows))
    if stage < len(rows):
        excluded.update(("date", "place", "signup"))
        if re.search(r"第[一二三四五六七八九十\d]+场|分会场|子活动", rows[stage][1]):
            excluded.add("detail")
    if any(_STAFF.search(t) and re.search(r"招募|报名|招收|志愿者|工作人员", t) for _, t in rows):
        excluded.add("signup")
    if (any(note in fields.get("checks", ()) for note in
            (plan_review.REMOVED, plan_pages.ROLE_NOTE, plan_review.INVALID_PERIOD))
            or labels.count("signup") > 1 or any(_CLOSED.search(s) for _, s in rows)):
        excluded.add("signup")
    if any(_CHANGED.search(s) and (len(s) <= 20 or re.search(r"日期|时间|报名|活动|比赛|讲座|场次|地点", s))
           for _, s in rows):
        excluded.update(("date", "place", "signup"))
    if plan_review.END_MISMATCH in fields.get("checks", ()):
        excluded.add("date")
    choices = {}

    def offer(key, n, value, why, rank=1):
        if key in excluded or not value:
            return
        row = lines[n-1]
        # A cited multi-year policy is not a contact number.
        if _PRIVATE.search(re.sub(r"(?<!\d)20\d{2}[-－]20\d{2}年", "", row)) or _UNSAFE.search(row):
            return
        if key == "signup":
            before = next((x.strip() for x in reversed(lines[max(0,n-4):n-1]) if x.strip()), "")
            after = next((x.strip() for x in lines[n:n+3] if x.strip()), "")
            if (_QUALIFIER.match(after) or _PRIVATE.search(after) or _BAD_SIGN.search(after)
                    or _PRIVATE.search(before) or re.search(r"仅限|只限|须先|需先|未开放|不得|受限|除外|候补", before)):
                return
        start = row.find(value)
        if start < 0 or row.find(value, start+1) >= 0:
            return
        left = len(row[:start].encode("utf-16-le")) // 2
        right = left + len(value.encode("utf-16-le")) // 2
        item = dict(field=key, value=value, line=n, end=n, why=why, left=left, right=right)
        choices.setdefault(key, {}).setdefault(rank, {}).setdefault(value, item)

    confirmed_attachment = _headers(rows, offer, multi)
    if not multi:
        _public(rows[:stage], offer, confirmed_attachment)
    names = choices.get("name", {})
    if 5 in names:
        # An explicit field may add a missing edition to the cover, never
        # override a different title or replace a different edition.
        labelled = next(iter(names[5]))
        short = re.sub(r"^(?:第[一二三四五六七八九十\d]+届|20\d{2}年度?)", "", labelled)
        if any(candidate not in (labelled, short) for rank in (3, 4) for candidate in names.get(rank, {})):
            excluded.add("name")
    if any(len(group) > 1 for field in ("date", "place") for group in choices.get(field, {}).values()):
        excluded.update(("date", "place"))
    results = []
    for key in _KEYS:
        if key in choices and key not in excluded:
            best = choices[key][max(choices[key])]
            if len(best) == 1:
                results.append(next(iter(best.values())))
    return results
