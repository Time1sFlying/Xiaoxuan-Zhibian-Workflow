"""One-based selections in a plan, separate from non-selectable timetable notes.

Only self-contained, contiguous sections can be selected for extraction.
Rounds, shared registration and information in parallel columns stay in the
original document. A reference points to a line and never copies its text.
"""
import re

from . import plan_sections


_CN = r"[一二三四五六七八九十]{1,3}"
_MAJOR = re.compile(rf"^{_CN}[、.．]\s*(.*)")
_PAREN = re.compile(rf"^[（(]({_CN})[）)]\s*(.*)")
_NUMBER = re.compile(r"^(\d{1,2})(?:、|[.．](?!\d{1,2}(?!\d|[vV])))\s*(.*)")
_SUB = re.compile(r"^[（(](\d{1,2})[）)]\s*(.*)")
_LEVELS = (_MAJOR, _PAREN, _NUMBER, _SUB)
_END = re.compile(r"^(?:附件|附录|附表|经费预算|人员分工|落款)(?:[：:\s\d一二三四五六七八九十]|$)")
_COMMON = re.compile(r"^(?:统一|全部项目|所有项目|各项目|所有场次|各场次|各赛道|共用)"
                     r"(?:报名(?:方式|时间|要求|须知|截止)?|参赛要求|参与须知|注意事项)[：:]?")
_CATEGORY = re.compile(r"^(?:.{2,12}类[：:]|线上活动|线下活动|Part\s*\d+[\s.．].*)$", re.I)
_PRIVATE = re.compile(r"@|＠|https?[:：]|www\.|[<>]|[群微]信号|微信|QQ|学号|电话|手机|邮箱|"
                      r"联系|联络|负责人|短信|私聊|私信|身份证|姓名|人员信息|住址|(?:收件|家庭|通讯|收货)地址|"
                      r"经费|预算|报销|内部|保密|已省略|已隐去|"
                      r"(?:\d[ \-]*){7,}", re.I)
_PROGRAMME = re.compile(r"系列活动|各子活动|具体分项|[多各]项活动|艺术节|文化节|体育节|读书节|"
                        r"活动月|具体活动|活动项目|活动主要项目|核心活动|校级层面活动|活动方案|"
                        r"各项比赛|宣传周|读书月|文明月|服务月|赛道设置|分赛道|赛制安排|设.{1,3}个赛道")
_MENU = re.compile(r"活动(?:内容|项目|安排|实施|设计)|主要内容|具体活动|具体安排|比赛安排|比赛项目|"
                   r"赛制安排|赛道设置|活动主要项目|校级层面活动|核心活动|项目介绍")
_IGNORE = re.compile(r"^(?:活动|比赛|大赛|赛事)?(?:奖项|奖励|评审|评分|评比|经费|预算|附件|组织机构|流程|"
                     r"参赛对象|参加对象|参与对象|工作要求|注意事项|宣传|工作分工|人员安排|后勤|报名|"
                     r"总结|总体要求|赛程|晋级规则|应急|工作安排|日程|组织领导|筹备|准备|分工|评委)")
_TOGETHER = re.compile(r"任选(?:其)?一项或(?:两|二|多|全部)项|(?:两项|两者|各项)(?:均可|可同时|可以同时|可兼)"
                       r"(?:参与|参加|报名|报)|可(?:任)?选其一.{0,6}(?:也可|或可).{0,5}同时参加")
_EVENT = re.compile(r"大赛|比赛|竞赛|挑战赛|辩论赛|球赛|作品赛|运动会|赛道|专场|征集|活动|推介|展览|征文|"
                    r"工作坊|分享会|讲座|演出|展演|演唱会|晚会|论坛|报告会|游园会|市集|读书会|团体辅导|"
                    r"沙龙|招募|招新|见面会|摄影展|歌手赛|设计赛|评比|推荐会|戏剧节|音乐节|文化节|培训|"
                    r"开幕式|闭幕式|工坊|朗读会|书展|公益|志愿服务|义卖|拍卖|讲堂|展播|越野赛|"
                    r"评选|朗诵会|捐赠|打卡.{0,8}计划|仪式|典礼|嘉年华|展销|座谈会|创意赛|征稿|体验坊")
_STAGE = re.compile(r"^活动(?!之|[：:])|^(?:前期|后期|中期|赛事|比赛|大赛|项目)(?:内容|背景|目的|简介|时间|日期|地点|"
                    r"对象|名称|主题|形式|方式|安排|流程|筹备|须知|要求|规则|前|中|后|情况|当天|介绍|准备|组织|"
                    r"环节|方案|意义|项目|宣传|实施|效果|分工|经费|预算|期间|开始|结束|反馈|步骤|总结|说明)|"
                    r"^(?:所有|组织|请|由|各|协助|参加|邀请|鼓励|负责|安排|完成|指导|本场|每[位名人组项]|"
                    r"开展|宣传|奖项|评分|报名|预告|工作人员|志愿者招募|赛前|赛后|表彰|奖励|初赛|预赛|复赛|"
                    r"合影|嘉宾致辞|领导讲话|主持人|致辞|开场白|开场介绍|自由交流|场地布置|选手候场|"
                    r"半决赛|决赛|总决赛|海选|筹备|彩排|签到|分工|注意|工作|主题班会安排)|"
                    r"流程|阶段|奖项|评分|要求|规则|方式|细则|报名|注册|晋级|公示|承办|主办|注意事项|"
                    r"负责|布置|资格|筹备|时间|地点|工作安排|设置|分配|人员|拟定|事项|评审|预算|领奖|须知|"
                    r"(?:安排|准备|结果|表格|模板|总结|方案|申请表)$")
_ROUND = re.compile(r"海选|初选|复选|初赛|预赛|复赛|半决赛|总?决赛|淘汰赛|晋级赛|选拔赛|小组赛|循环赛")
_KNOCKOUT = r"(?:(?:四|八|十六|三十二|六十四|4|8|16|32|64)强(?:赛)?\s*(?:[-—–~～]{1,2}|至|到)\s*)?"
_ROUND_RANGE = re.compile(_KNOCKOUT + rf"(?:{_ROUND.pattern})")
_META = re.compile(
    r"^(?:[（(]?[\dA-ZＡ-Ｚ]{1,3}(?:\.\d+|[、.．)）])\s*)?(?:具体)?"
    r"(?:活动|比赛|参赛|参加|参与|举办|项目|讲座|演出|报名(?!时间|日期|地点)|竞赛|承办|牵头)?"
    r"(时间|日期|地点|对象|人员|形式|内容|简介|方式|参与方式|报名方式|报名时间|单位|部门|组织|场地)"
    r"(?:[：:\s]|$)")
_SIGNED = re.compile(r"^(.{3,62}?)\s*[，,]\s*(?:负责单位|牵头单位|承办单位)\s*[:：]")
_MONTH = re.compile(r"[（(](?:\d{4}年)?\d{1,2}月?(?:\s*[-—至]\s*\d{1,2})?月[）)]$")
_PREFIX = rf"^(?:{_CN}[、.．]|[（(](?:{_CN}|\d{{1,2}})[）)]|\d{{1,2}}[、.．])?\s*"
_DUTY = re.compile(r"\s+—{2,}\s*.*(?:部|办公室|负责|社团|工作室|中心)")
_STEP = re.compile(r"^(?:报名|参与方式|报名表|届时|选手|参赛者|请|通过|下载|填写|扫码|提交|登录|"
                   r"时间|地点|内容|完成|活动流程|活动对象|介绍|评选方法|评审|奖项|一等奖|二等奖|"
                   r"三等奖|注意事项|报名须知|参赛要求|具体要求|举办|作品要求|[每各][人位名组队项])")


def _title(text, *, card=False):
    # A title can contain a comma. A numbered sentence with a final stop or
    # a table of contents ending in a page number is not a title.
    text = _DUTY.split(text, maxsplit=1)[0].strip()
    if text.endswith("活动方案"):
        text = text[:-2].rstrip()
    check = re.sub(r"(?<=.)[！!](?=.)", "", text) if card else text
    if (not 3 <= len(text) <= 64 or re.search(r"[。；;！!？?]|[：:]$|[.．…·]{2,}\s*\d+$", check)
            or _PRIVATE.search(text) or _STAGE.search(text) or plan_sections.PRIVATE.match(text)):
        return ""
    if re.search(r"[：:]", text) and not re.match(r"^.{2,9}(?:活动|专场)[：:]", text):
        return ""
    return text.removesuffix("赛制").strip()


def _outline(lines):
    """Keep every structural stop, even when its title cannot be offered."""
    for n, raw in enumerate(lines, 1):
        text = raw.strip()
        if _END.match(text) or _COMMON.match(text):
            yield (n, -1, "", "")
            continue
        if _CATEGORY.match(text):
            yield (n, 1, "", "")
            continue
        for level, pattern in enumerate(_LEVELS):
            m = pattern.match(text)
            if m:
                body = m[2].strip() if level else m[1].strip()
                # Repeated numbering within a programme often restarts for
                # each application step. These lines must stay in that range.
                if level > 1 and not _SIGNED.match(body) and (
                        _META.match(body) or _STEP.match(body)
                        or re.search(r"[。；;！!？?]|阶段|结果公示", body) or _ROUND.match(body)):
                    break
                yield (n, level, m[1] if level else "", body)
                break
    yield (len(lines)+1, -1, "", "")


def _without_blanks(lines, read):
    """Ignore empty paragraphs for layout only. Restore all source offsets."""
    positions = [i for i, row in enumerate(lines, 1) if row.strip()]
    if len(positions) == len(lines):
        return read(lines)
    results = read([lines[i-1] for i in positions])
    for row in results:
        row["line"] = positions[row["line"]-1]
        row["end"] = positions[row["end"]-1]
    return results


_FLOW = re.compile(_PREFIX + r"(?:活动|现场|当日|当天|比赛)(?:流程|环节)[：:]?$")
_SESSION_FIELD = re.compile(_PREFIX + r"(?:活动|比赛|举办)?(时间|日期|地点|场地|报名方式)\s*(?:[：:]|$)")
_DAY = re.compile(r"(?:20\d{2}年)?\d{1,2}月\d{1,2}[日号]?|(?:周|星期)[一二三四五六日天]")
_ENTRY_ONLY = re.compile(r"报名|提交|交表|预约|报送|投稿")


def single_session(lines, headings):
    """Numbered activities under a shared run sheet may just be steps."""
    if all(_ROUND.search(t) for _, _, t in headings):
        roots = {_ROUND_RANGE.sub("", t).strip(" （）()") for _, _, t in headings}
        if len(roots) == 1:
            return True
    first = headings[0][0]
    public = {n: s.strip() for n, s in plan_sections.visible_rows(lines)}
    if not any(n < first and _FLOW.fullmatch(s) for n, s in public.items()):
        return False
    shared = {m[1] for n, s in public.items() if n < first and (m := _SESSION_FIELD.match(s))}
    if not (shared & {"时间", "日期"} and shared & {"地点", "场地"}):
        return False
    # Separate calendar dates or entry forms can corroborate a real series.
    # Clocks alone describe steps such as check-in and prize collection.
    starts = [n for n, _, _ in headings] + [len(lines)+1]
    days, entries = set(), set()
    for n, end in zip(starts, starts[1:]):
        rows = [public[i] for i in range(n+1, end) if public.get(i)]
        fields = {}
        for j, row in enumerate(rows):
            if not (m := _SESSION_FIELD.match(row)):
                continue
            value = row[m.end():].strip() or (rows[j+1] if j+1 < len(rows) else "")
            if value and not _SESSION_FIELD.match(value) and not _PRIVATE.search(value):
                fields.setdefault(m[1], re.sub(r"\s+", "", value))
        when = fields.get("日期") or fields.get("时间", "")
        if (day := _DAY.search(when)) and not _ENTRY_ONLY.search(when):
            days.add(day[0].rstrip("日号") if "月" in day[0] else day[0])
        if "报名方式" in fields:
            entries.add(fields["报名方式"])
    return len(days) < 2 and len(entries) < 2


def assigned_events(lines):
    """A short menu may place a title and an assignment on the same line."""
    return _assigned(list(_outline(lines)), {n for n, _ in plan_sections.visible_rows(lines)})


def _assigned(outline, visible):
    items = []
    for i, (n, level, _, text) in enumerate(outline[:-1]):
        if level not in (2, 3) or n not in visible or not (match := _SIGNED.match(text)):
            continue
        title = _title(_MONTH.sub("", match[1].strip()))
        if not title or not _EVENT.search(title) or _ROUND.search(title) or re.search(
                r"开幕|闭幕|颁奖|会场|签到|裁判|宣传|保障|收尾|结束|组织$", title):
            continue
        # Do not retain an accidental trailing subtitle or another assignment.
        items.append(dict(title=title, line=n, end=outline[i+1][0]-1))
    return items if 3 <= len(items) <= 30 and len({x["title"] for x in items}) == len(items) else []


def _fields(lines, n, end):
    result = set()
    for raw in lines[n:min(n+12, end)]:
        row = raw.strip()
        if m := _META.match(row):
            result.add(m[1])
            if m[1] in ("时间", "日期") and re.search(r"\d+\s*月|星期|每周|周[一二三四五六日天]", row):
                result.add("日程")
        elif row.startswith(("本次活动旨在", "活动旨在", "活动目的：", "本项活动")):
            result.add("简介")
        elif re.match(r"^(?:游戏|闯关|挑战)(?:规则|玩法|说明)[：:]", row):
            result.add("玩法")
        elif (not result and 18 <= len(row) <= 520 and (row.endswith(("。", "！")) or row.count("，") >= 2)
              and not (_PRIVATE.search(row) or re.match(r"^(?:[（(一二三四五六七八九十\d]|工作人员|任务分工)", row))
              and re.search(r"参与|学生|同学|开展|发放|体验|提供|创作|观看|组织|志愿|服务|活动|协助", row)):
            result.add("说明段")
    return result


def _blocks(lines, outline, visible, level, first, last, context):
    """Look for one family of sibling headings at a time.

    A list of months after numbered titles is strong evidence of separate
    sessions even if none of the titles ends in 活动. Numbered tasks are not.
    """
    blocks = []
    chapter = context
    rows = []
    heads = [x for x in outline if first <= x[0] <= last and x[1] <= level]
    heads.append((last+1, -1, "", ""))
    for i, (n, depth, num, title) in enumerate(heads):
        # Subcategories share one programme, but their headings are still
        # firm end points for the previous item.
        if depth < level and depth > 0 and first == 1:
            continue
        if depth < level:
            if rows:
                blocks.append((chapter, rows))
                rows = []
            if n > last:
                break
            chapter = title
            continue
        if not num or n not in visible or not title:
            continue
        end = heads[i+1][0]-1
        rows.append((n, num, _title(title), _fields(lines, n, end), end))
    return blocks


def _menu(rows, context, programme):
    if _IGNORE.match(context) or len(rows) < 2:
        return []
    valid = [row for row in rows if row[2]]
    if len({row[1] for row in valid}) < 2:
        return []
    # Separate dates do not turn qualifying and final rounds into independent
    # events. Even fully spelled-out titles can share one entry form.
    roots = [_ROUND.sub("", r[2]).strip(" （）()") for r in valid if _ROUND.search(r[2])]
    if len(roots) == len(valid) or len(set(roots)) < len(roots):
        return []
    scheduled = sum(bool(row[3] & {"时间", "日期", "地点", "场地"}) for row in valid)
    if scheduled < 2 and sum("玩法" in row[3] for row in valid) >= 2:
        return []  # Stations inside a shared session are not separate events.
    if scheduled < 2 and sum(bool(re.search(r"开幕式|闭幕式|颁奖典礼|启动仪式", row[2])) for row in valid) >= 2:
        return []  # A ceremony's agenda alone does not establish a programme.
    names = sum(bool(_EVENT.search(row[2])) for row in valid)
    tracks = sum(bool(re.search(r"赛道|专场", row[2])) for row in valid)
    # Lists of short, parallel titles can have descriptions instead of
    # date/venue labels. Require a substantial run of descriptions under a
    # programme heading. Do not promote instructions, lists of jobs or games.
    explained = sum("说明段" in row[3] for row in valid)
    prose = (bool(_MENU.search(context)) and names >= 2 and len(valid) >= 3
             and explained >= 3 and 2*explained >= len(valid))
    structured = tracks >= 2 or (scheduled >= 2 and (names >= 1 or sum("日程" in row[3] for row in valid) >= 2))
    if not (structured or prose or names >= 2 and (programme or
            _MENU.search(context) and any(v[3] - {"说明段"} for v in valid))):
        return []
    result = []
    for n, num, title, fields, end in valid:
        if not prose:
            fields = fields - {"说明段"}
        if _ROUND.search(title) and not (scheduled >= 2 and re.search(r"大赛|比赛|剧|评选", title)):
            continue
        if (not _EVENT.search(title) and not (fields and (scheduled >= 2 or programme or prose))
                and not (names >= 2 and _MENU.search(context) and "“" in title)):
            continue
        if re.search(r"[，,]", title) and not fields and not re.search(r"“|”|——|＂", title):
            continue
        result.append((n, title, fields, end))
    if not 2 <= len(result) <= 30 or len({x[1] for x in result}) != len(result):
        return []
    return result


def _sections(lines, outline, visible, first, last, context, programme, start_level=1):
    choices = []
    for depth in range(start_level, 4):
        blocks = _blocks(lines, outline, visible, depth, first, last, context)
        for chapter, rows in blocks:
            selected = _menu(rows, chapter, programme)
            if not selected:
                continue
            rich = sum(bool(fields & {"时间", "地点", "日期", "场地"}) for _, _, fields, _ in selected)
            if start_level > 1 and rich < 2 and not (
                    rich and len(selected) == 2 and re.search(r"类活动|系列活动|季[（(]|专场", context)):
                continue  # e.g. games at a single booth with one public registration
            score = (bool(re.search(r"比赛安排|赛制安排|具体活动", chapter)), rich > 1, len(selected))
            choices.append((score, depth, chapter, selected))
        if choices:
            break
    if not choices:
        return []
    best, depth, chapter, selected = max(choices, key=lambda x: x[0])
    # Several categories can each restart at （一）. Do not merge repeated
    # outlines in eligibility or awards sections back into the programme.
    if depth == 1 and best[1] and chapter.endswith("类活动"):
        combined = [row for score, _, name, rows in choices
                    if name.endswith("类活动") and score[1] for row in rows]
        if len(combined) > len(selected) and len({r[1] for r in combined}) == len(combined):
            selected = combined
    sections = []
    for n, title, _, end in selected:
        if depth < 3 and end-n >= 4:
            children = _sections(lines, outline, visible, n+1, end, title, programme, depth+1)
            if children:
                sections.extend(children)
                continue
        sections.append(dict(title=title, line=n, end=end))
    return sections


_TABLE = re.compile(r"(?:序号|编号)活动名称(?:活动|举办)?(?:时间|日期)(?:活动地点|地点)?(?:活动简介|活动内容|主要内容)")


def _table_events(lines, visible):
    """Handle only a complete vertical export with a consistent column order."""
    for start, raw in enumerate(lines):
        if raw.strip() not in ("序号", "编号"):
            continue
        header = "".join(s.strip() for s in lines[start:start+7])
        if not _TABLE.match(header):
            continue
        items = []
        for pos in range(start+1, len(lines)):
            row = lines[pos].strip()
            if _MAJOR.match(row) or _END.match(row) or _COMMON.match(row):
                break
            if not re.fullmatch(r"\d{1,2}", row):
                continue
            if int(row) != len(items)+1 or pos+3 >= len(lines) or pos+2 not in visible:
                return []
            title = _title(lines[pos+1].strip())
            if not title or not re.match(r"^(?:20\d\d\s*年)?\s*\d{1,2}\s*月", lines[pos+2].strip()):
                return []
            if items:
                items[-1]["end"] = pos
            items.append(dict(title=title, line=pos+2, end=len(lines)))
        else:
            pos = len(lines)
        if 2 <= len(items) <= 30 and len({x["title"] for x in items}) == len(items):
            items[-1]["end"] = pos
            if all(x["end"]-x["line"] >= 2 for x in items):
                return items
    return []


_RESET = re.compile(r"^一[、.．：:]\s*(?:活动|竞赛|大赛|赛事|比赛|参赛)?"
                    r"(?:目的|宗旨|主题|背景|名称|时间|日期|地点|内容|对象|主办|组织单位)")
_FORM_FIELD = re.compile(rf"^{_CN}[、.．：:]\s*(?:活动|大赛|比赛|竞赛|赛事|集合|参赛)?"
                         r"(日期|时间|地点|对象|办法|规则|安排|主办|场地|流程|奖励|评选)")
_ATTACHED_TITLE = re.compile(rf"^附件\s*(?:\d{{1,2}}|{_CN})\s*[：:]\s*")


def _documents(lines, visible):
    """A collection of plans restarting at 一、… after a standalone title.

    Stop at *every* restart and attachment, including a redacted sibling.
    A contents page listing several attachment titles has no local forms.
    """
    resets = []
    for i, text in enumerate(lines):
        if not i or not _RESET.match(text.strip()):
            continue
        # i is also the one-based line number of the preceding title.
        resets.append(i)
    if not 2 <= len(resets) <= 32:
        return []
    docs = []
    for j, top in enumerate(resets):
        raw = lines[top-1].strip()
        heading = _ATTACHED_TITLE.sub("", raw)
        if top not in visible or _MAJOR.match(heading) or "\t" in heading or _ROUND.search(heading):
            continue
        heading = re.sub(r"(?<=赛)竞赛规程$|规程$", "", heading)
        title = _title(heading)
        if not title or not (_EVENT.search(title) or title.endswith("赛")):
            continue
        end = resets[j+1]-1 if j+1 < len(resets) else len(lines)
        end = next((k for k in range(top, end) if _END.match(lines[k].strip())), end)
        kinds = {m[1] for row in lines[top:end] if (m := _FORM_FIELD.match(row.strip()))}
        if len(kinds) >= 2 and kinds & {"时间", "日期", "地点", "场地"}:
            docs.append(dict(title=title, line=top, end=end))
    return docs if 2 <= len(docs) <= 30 and len({d["title"] for d in docs}) == len(docs) else []


def _chapter_forms(lines, outline, visible):
    """Repeated top-level titles each followed by a numbered intake form."""
    chapters = [x for x in outline if x[1] <= 0]
    found = []
    for i, (n, level, _, text) in enumerate(chapters[:-1]):
        if level or n not in visible or _IGNORE.match(text) or _ROUND.search(text):
            continue
        title = _title(text)
        end = chapters[i+1][0]-1
        if not title or end < n+3:
            continue
        body = lines[n:min(n+12, end)]
        labels = {m[1] for row in body if (m := re.match(
            r"^\s*(?:[（(]?\d{1,2}[、.．)）])\s*(?:活动|比赛|竞赛|参赛|报名(?!时间|日期))"
            r"(时间|日期|地点|主题|内容|对象|要求|方式)\s*[：:]", row))}
        if len(labels) >= 3 and labels & {"时间", "日期"} and labels & {"地点", "方式", "对象"}:
            found.append(dict(title=title, line=n, end=end))
    return found if 2 <= len(found) <= 30 and len({x["title"] for x in found}) == len(found) else []


_INTRO = re.compile(rf"^(?:{_CN}[、.．]\s*)?(?:活动|项目|赛事)(?:简介|概况|介绍)[：:]?$")
_CAPSULE = re.compile(r"^([^，,。；;：:\t]{0,16}(比赛|竞赛|演出|拍卖|义卖|市集|展销|讲座|展览|"
                      r"工作坊|体验课|音乐会|分享会|游园会))[：:]\s*(.{16,450}[。！])$")
_ROUTE = re.compile(r"^(?:实施|安排|时间|日期|地点|场地|报名|规则)(?:[：:]|$)")


def _capsules(lines, visible):
    """A short overview may define several programmes on adjacent lines.

    Their detailed rules may appear later, in a different order. Select just
    the definition. A separate schedule for a named programme corroborates
    the split, but cannot be copied onto either adjacent description.
    """
    for i, text in enumerate(lines):
        if not _INTRO.fullmatch(text.strip()):
            continue
        items = []
        kinds = set()
        for n in range(i+2, min(i+10, len(lines))+1):
            row = lines[n-1].strip()
            m = _CAPSULE.fullmatch(row)
            if not m:
                if items:
                    break
                continue
            if (n not in visible or _PRIVATE.search(row) or _ROUND.search(m[1]) or not _title(m[1])
                    or not re.search(r"同学|参与|参加|团队|观众|参赛|来宾|学生|听众|体验|读者", m[3])):
                return []
            kinds.add(m[2])
            items.append(dict(title=m[1], line=n, end=n))
        if len(items) < 2 or len(kinds) != len(items):
            continue
        names = kinds | {x["title"] for x in items}
        for n in range(items[-1]["end"]+1, len(lines)+1):
            raw = lines[n-1].strip()
            if _END.match(raw) or _INTRO.fullmatch(raw):
                break
            if n not in visible or _PRIVATE.search(raw):
                continue
            tail = re.sub(_PREFIX, "", raw)
            if any(tail.startswith(k) and _ROUTE.match(tail[len(k):]) for k in names):
                return items
    return []


_HOST_ROW = re.compile(_PREFIX + r"(?:举办|主办|组织)单位\s*[：:]\s*\S")
_DATE_ROW = re.compile(_PREFIX + r"(?:活动|举办)(?:时间|日期)\s*[：:]\s*\S")
_PLACE_ROW = re.compile(_PREFIX + r"(?:活动|举办)(?:地点|场地)\s*[：:]\s*\S")
_ENTRY_ROW = re.compile(_PREFIX + r"(?:报名|参与)(?:方式|途径|入口)\s*[：:]\s*\S")


def _bulletins(lines, visible):
    """Short unnumbered titles, one introduction and a repeated local form.

    End at the last verified field, never at the next title. A group heading,
    a redacted contact or an incomplete entry may intervene.
    """
    items = []
    for i in range(2, len(lines)-2):
        if not _HOST_ROW.match(lines[i].strip()):
            continue
        if (not _DATE_ROW.match(lines[i+1].strip()) or not _PLACE_ROW.match(lines[i+2].strip())
                or _ENTRY_ONLY.search(lines[i+1])):
            continue
        intro = lines[i-1].strip()
        title = _title(lines[i-2].strip(), card=True)
        if (not title or _IGNORE.match(title) or _STEP.match(title) or not re.search(r"[\u4e00-\u9fffA-Za-z]", title)
                or not 12 <= len(intro) <= 600 or not re.search(r"[。！!?？]$", intro)
                or any(k+1 not in visible or _PRIVATE.search(lines[k]) or _STAFF.search(lines[k])
                       for k in range(i-2, i+3))):
            continue
        end = i+3
        if (end+1 in visible and _ENTRY_ROW.match(lines[end].strip())
                and not _PRIVATE.search(lines[end]) and not _STAFF.search(lines[end])):
            end += 1
        items.append(dict(title=title, line=i-1, end=end))
    if not 2 <= len(items) <= 30:
        return []
    roots = {_ROUND_RANGE.sub("", x["title"]).strip(" （）()") for x in items}
    return items if len(roots) == len(items) else []


_GENRE = re.compile(_PREFIX + rf"[\u4e00-\u9fff]{{2,14}}类(?:[（(](?:{_CN}|\d{{1,2}})[）)])?[：:]?$")
_FORM_STEP = re.compile(r"^(\d{1,2})[.．、]?\s*活动(时间|日期|地点|对象|组织|内容|形式|简介)\s*(?:[：:]|$)")
_GROUP_INVITE = re.compile(r"^(?:所有|全体|各项)?(?:参与者|参加者|参赛者|参与同学)(?:请|统一)?(?:进|加入)(?:活动|交流|通知)?群[：:]?$")


def _category_forms(lines, visible):
    """Category, title, introduction and a form restarting from 01."""
    borders = [i for i, raw in enumerate(lines) if any(pattern.match(raw.strip())
               for pattern in (_GENRE, _COMMON, _END, _GROUP_INVITE, _MAJOR))] + [len(lines)]
    items = []
    for i, end in zip(borders, borders[1:]):
        if not _GENRE.fullmatch(lines[i].strip()) or end-i < 5 or i+1 not in visible or i+2 not in visible:
            continue
        title = _title(lines[i+1].strip())
        if not title or not _EVENT.search(title) or _ROUND.search(title) or _IGNORE.match(title):
            continue
        steps = []
        for j in range(i+2, min(end, i+14)):
            if j+1 in visible and (m := _FORM_STEP.match(lines[j].strip())):
                if int(m[1]) != len(steps)+1:
                    break
                if not steps:
                    date = lines[j].strip()[m.end():].strip()
                    if not date and j+1 < end and j+2 in visible:
                        date = lines[j+1].strip()
                    if (not date or _FORM_STEP.match(date) or _ENTRY_ONLY.search(date)
                            or _PRIVATE.search(date) or _STAFF.search(date)):
                        break
                steps.append(m[2])
        if (len(set(steps)) >= 3 and steps[0] in ("时间", "日期")
                and set(steps) & {"对象", "组织", "地点"}):
            items.append(dict(title=title, line=i+2, end=end))
    return items if 2 <= len(items) <= 30 and len({x["title"] for x in items}) == len(items) else []


_INDEPENDENT = re.compile(r"(?<!非)各(?:个|项)?(?:比赛|赛事|项目|活动)(?:之间)?"
                          r"(?:相互|互相|彼此|均为)?独立(?=[，,。；;！\s]|$)")
_NAMED_CONTEST = re.compile(r"^([^，,。；;：:\t]{1,32}(?:比赛|竞赛|大赛))\s*[：:]\s*\S")
_MENU_LIST = re.compile(r"(?:包括|包含|设有|分为|分设|开设|共设)\s*[：:]?\s*([^，,。；;]{3,500})")


def _independent_contests(lines, visible):
    """A list in prose alone has no safe line ranges. Require an explicit
    independence statement AND matching numbered rules for each choice.
    Never import adjacent awards, venues or organiser instructions.
    """
    public = [(n, s.strip()) for n, s in enumerate(lines, 1)
              if n in visible and not _PRIVATE.search(s) and not _STAFF.search(s)]
    if not any(_INDEPENDENT.search(row) for _, row in public):
        return []
    listed = set()
    items = []
    for n, row in public:
        num = _NUMBER.match(row) or _PAREN.match(row) or _SUB.match(row)
        if not num or not (m := _NAMED_CONTEST.match(num[2])):
            if "、" in row and (menu := _MENU_LIST.search(row)) and "、" in menu[1]:
                for item in menu[1].split("、"):
                    if m := re.match(r"^(.{1,32}?)(?:比赛|竞赛|大赛)(?=等|[一二三四五六七八九十\d]|\s|$)", item.strip()):
                        listed.add(m[1])
            continue
        title = _title(m[1])
        if not title or _ROUND.search(title) or _IGNORE.match(title) or title[:-2] not in listed:
            continue
        items.append(dict(title=title, line=n, end=n))
    return items if 2 <= len(items) <= 30 and len({x["title"] for x in items}) == len(items) else []


_EXPLICIT=re.compile(r"^(?:活动|子活动|分活动|分会场|项目)\s*([一二三四五六七八九十]{1,3}|\d{1,2})\s*([、:：])\s*(.{2,160})$")
_INNER=re.compile(r"^[（(]([1-9]\d?)[)）]\s*(.{2,105})$")


def numbered_series(lines):
    """Keep a dated sub-event within its own chapter, not the rest of a bulletin."""
    public={i:s.strip() for i,s in plan_sections.visible_rows(lines) if s.strip()}
    hits=[(n,m[1],m[2],m[3]) for n,s in public.items() if (m:=_EXPLICIT.match(s))]
    if (not 2<=len(hits)<=30 or len({h[1] for h in hits})!=len(hits)
            or not any(h[2]=="、" for h in hits)
            or single_session(lines,[(n,k,title) for n,k,_,title in hits])):
        return []
    def bounded(sequence,stop):
        return [(n,k,title,sequence[i+1][0]-1 if i+1<len(sequence) else stop)
                for i,(n,k,title) in enumerate(sequence)]
    def calendar(first,last):
        return any((_SESSION_FIELD.match(public[n]) and _DAY.search(public[n]))
                   for n in range(first+1,min(last,first+12)+1) if n in public)
    def row(n,k,title,last):
        return dict(line=n,end=last,title=title if not _PRIVATE.search(title) else "活动 "+k)
    spans=bounded([(n,k,t) for n,k,_,t in hits],len(lines))
    if sum(calendar(n,last) for n,_,_,last in spans)<2:
        return []
    result=[]
    for n,k,title,last in spans:
        inner=[(j,m[1],m[2]) for j in range(n+1,last+1) if j in public and (m:=_INNER.fullmatch(public[j]))]
        children=bounded(inner,last)
        # A numbered list of activities at the same demonstration remains a
        # single visit. Split only when each subheading has its own day.
        if (len(children)>=2 and len(set(k for _,k,_ in inner))==len(inner)
                and not calendar(n,inner[0][0]-1)
                and all(calendar(j,end) for j,_,_,end in children)):
            result.extend(row(*child) for child in children)
        else:
            result.append(row(n,k,title,last))
    return result if len(result)<=30 else []


_DESK_HEADING=re.compile(
    r"^(?:【([^【】]{3,53})】|(?:[一二三四五六七八九十]+|\d{1,2})[、.．]\s*([^、。；;]{3,53}))$")
_REQUEST_KIND=re.compile(r"征集|招募|招新|预约|申请|报名|招收|招集|募集|征稿")
_DESK_END=re.compile(r"^(?:版面|周报|会务|编务|排版|编辑|配图|内部|宣传组|后勤|采编|物料|筹备)(?:(?:排版|工作)?(?:提示|说明|安排|分工|备注|要求|注意事项))?\s*[：:]")
_DIFFERENT_STORY=re.compile(r"(?:两个|两家|不同|各)[家个]?(?:协会|社团|部门|组织|学院)|"
                            r"(?:多篇|两篇|分别|各).{0,8}(?:简讯|供稿|来稿|稿件|报道|通讯|推送|消息)|"
                            r"简讯汇总|活动汇编|稿件汇总|多社团")


def independent_briefs(lines):
    """Separate independent public calls or submissions embedded in prose.

    Require evidence in every heading's own range. A series of headings in a
    single report, or several stages for the same participants, stays together.
    """
    rows={n:raw.strip() for n,raw in plan_sections.visible_rows(lines) if raw.strip()}
    heads=[(n,m[1] or m[2],bool(m[1])) for n,s in rows.items()
           if (m:=_DESK_HEADING.fullmatch(s)) and not _PRIVATE.search(s)]
    if not (2<=len(heads)<=20 and len({x[1] for x in heads})==len(heads)
            and len({x[2] for x in heads})==1):
        return []
    summary="\n".join(s for n,s in rows.items() if n<heads[0][0])
    digest=bool(_DIFFERENT_STORY.search(summary))
    if not digest and not all(_REQUEST_KIND.search(title) for _,title,_ in heads):
        return []
    dates=set()
    result=[]
    for j,(start,title,_) in enumerate(heads):
        end=heads[j+1][0]-1 if j+1<len(heads) else len(lines)
        segments=[]
        for n in range(start+1,end+1):
            if n not in rows:
                continue
            if _DESK_END.search(rows[n]):
                break
            segments.append(n)
        if not segments or _STAGE.search(title):
            return []
        local="\n".join(rows[n] for n in segments)
        day=_DAY.search(local)
        if not day or len(local)<22:
            return []
        if not digest and not re.search(r"报名|截止|申请|预约|提交|登记|发至|投递|填写|扫码|入选|面向",local):
            return []
        result.append(dict(title=title,line=start,end=segments[-1]))
        dates.add(day[0])
    return result if len(dates)>1 else []


def event_groups(lines):
    return _without_blanks(lines, _event_groups)


def _event_groups(lines):
    text = "\n".join(lines)
    programme = bool(_PROGRAMME.search(text))
    if not programme and not _MENU.search(text) and not _INDEPENDENT.search(text) and not re.search(
            r"负责单位|承办单位|牵头单位|序号|编号|(?:活动|比赛|竞赛|赛事|项目)(?:时间|日期|地点|简介|介绍|概况)|"
            r"赛道|规程|一[、.．：:]", text):
        return []
    visible = {n for n, _ in plan_sections.visible_rows(lines)}
    outline = list(_outline(lines))
    if menu := _documents(lines, visible) or _chapter_forms(lines, outline, visible):
        return menu
    if menu := _assigned(outline, visible):
        return menu
    groups = _sections(lines, outline, visible, 1, len(lines), "", programme)
    if not groups:
        return (_table_events(lines, visible) or _capsules(lines, visible)
                or _bulletins(lines, visible) or _category_forms(lines, visible)
                or (_independent_contests(lines, visible) if "独立" in text else []))
    if len(groups) > 30:
        return []
    if _TOGETHER.search(text) and sum(bool(_fields(lines, item["line"], item["end"]) &
                                          {"时间", "地点", "日期", "场地"}) for item in groups) < 2:
        return []
    return groups


_WHEN = re.compile(r"\d{1,2}\s*月\s*\d{1,2}\s*[号日]?|待定|另行通知|待通知|另行公布")
_AT = re.compile(r"(?:时间|日期|地点|场地|比赛安排|具体安排|赛程|时间地点)\s*[：:]")
_ROLES = r"学生|教职工|教师|本科生|研究生|校友|高职组|本科组|研究生组|学生组|教工组|教职工组"
_GROUP_TIME = re.compile(rf"(?:[（(]({_ROLES})[）)]$|^(?:报名时间[：:]?\s*)?({_ROLES})[：:])")
_ENTRY_COLUMN = re.compile(_PREFIX + r"(?:比赛|活动|参赛)?(报名|投稿|提交|材料提交|报送)"
                           r"(?:截止)?(?:时间|日期|时段)\s*[：:]?$")
_STAGE_LINE = re.compile(_PREFIX + r"(?:具体安排[：:]?|比赛安排[：:]?|比赛时间[：:]?)?"
                         r"(?:线上|线下|网络|校级|院级)?(" + _ROUND_RANGE.pattern +
                         r"(?:[、和及](?:" + _ROUND.pattern + r")){0,3})"
                         r"(?=[：:\s（(]|时间|日期|地点|场地|阶段|\d|$)")
_ROUND_TITLE = re.compile(_PREFIX + rf"(?:(?:活动|项目)(?:{_CN}|\d{{1,2}})\s*[：:]\s*)?"
                          + r"(?:[^。；：:]{1,30}(?:比赛|大赛|联赛|竞赛))?("
                          + _ROUND_RANGE.pattern + r")(?:安排|细则|赛程)?[：:]?$")
_PHASE = re.compile(_PREFIX + rf"(第(?:{_CN}|\d{{1,2}})阶段).{{0,12}}(?:循环赛|淘汰|赛制|晋级|小组赛)")
_TIER = rf"(?:院赛|校赛|市赛|省赛|国赛|区域赛|全国赛|校级赛|省级赛|国家级赛|{_ROUND.pattern})"
_TIERS = re.compile(_PREFIX + r"(?:本次|本届)?(?:活动|比赛|竞赛|赛事|大赛)(?:分[为成]?|包括)"
                    rf"({_TIER}(?:[、及和与]{_TIER}){{1,4}})(?:[两一二三四五\d]个?)?阶段")
_RULE = re.compile(r"筛选|选拔|选手|抽签|晋级|入围|投票|参赛者|参赛队|评选|进入(?:" + _ROUND.pattern + ")")
_STAFF = re.compile(r"彩排|物料|工作人员|工作分工|排班|筹备|举例|往年|去年|原计划|值班|到岗|评委集合|评委名单")
_CLOCK = r"(?:[01]?\d|2[0-3])[:：][0-5]\d"
_WINDOW = re.compile(rf"(?<!\d){_CLOCK}\s*[-—–至到~～]{{1,2}}\s*{_CLOCK}(?!\d)")
_HOURS = re.compile(_PREFIX + r"(?:(?:活动|开放|比赛|服务)时间[：:]?\s*)?(?:每周|每日|每天|每星期)")
_GROUPS = re.compile(_PREFIX + r"(?:比赛|竞赛|赛事|参赛)组别[：:]\s*[^。；，]{1,10}组[、，,][^。；，]{1,10}组")
_HEAT = re.compile(_PREFIX + rf".{{0,32}}赛[（(]?第(?:{_CN}|\d{{1,2}})场[）)]?\s*[：:]")
_SCORING = re.compile(r"(?:[两二三四五六七八九十2-9]场(?:比赛)?|各场).{0,18}(?:累加|累计|累积|总分)")


def rounds(lines):
    """Point to separate stages or audience timetables without splitting a form.

    Never associate one column's date with another column's room, or share
    registration details across audiences. Keep provisional dates visible.
    """
    return _without_blanks(lines, _rounds)


def _dated_kind(row, column):
    if re.search(r"待定|另行|暂定|拟定|待通知", row):
        return "安排待核实"
    if entry := _ENTRY_ONLY.search(row) or _ENTRY_ONLY.search(column):
        return "报名安排" if entry[0] in ("报名", "预约") else "材料提交安排"
    return "时间"


def _rounds(lines):
    marks = {}
    groups, stages, phases = set(), set(), set()
    heat_info = set()
    column = ""
    previous = 0
    for n, raw in plan_sections.visible_rows(lines):
        row = raw.strip()
        # A flattened registration column applies only to adjacent stage rows.
        # It must not turn their cutoffs into competition times.
        if n != previous+1:
            column = ""
        previous = n
        if n in marks:  # date row already paired with a preceding stage label
            continue
        if m := _ENTRY_COLUMN.fullmatch(row):
            column = m[1]
            continue
        if column and not (_STAGE_LINE.match(row) or _ROUND_TITLE.fullmatch(row) or _GROUP_TIME.search(row)):
            column = ""
        if not 2 <= len(row) <= 200 or _PRIVATE.search(row) or _STAFF.search(row):
            continue
        # The first sentence may declare levels without giving a date. Keep
        # it distinct from deadlines and from administrative stages.
        if (m := _TIERS.match(row)) and len(set(re.findall(_TIER, m[1]))) >= 2:
            marks[n] = ("outline" if _ROUND.search(m[1]) else "public", m[1] + "阶段")
            continue
        if "宣传" in row:
            continue
        if (m := _PHASE.match(row)):
            phases.add(m[1])
            marks[n] = ("phase", m[1] + "赛制")
            continue
        if _GROUPS.match(row):
            heat_info.add("groups")
            marks[n] = ("heat", "参赛分组")
            continue
        if _HEAT.match(row) and _WHEN.search(row):
            heat_info.add("date")
            marks[n] = ("heat", "分场日期，请核对场次")
            continue
        if _SCORING.search(row) and re.search(r"比赛|选手|参赛|成绩|赛事", row):
            heat_info.add("score")
            marks[n] = ("heat", "各场成绩累计条件")
            continue
        if (len(_WINDOW.findall(row)) >= 2 and not re.search("报名|集合|布置|准备|签到|散场|收尾", row)
                and (_HOURS.match(row) or re.match(_PREFIX + r"(?:活动|开放|比赛|服务)时间[：:]", row)
                     or n > 1 and re.fullmatch(_PREFIX + r"(?:活动|开放|比赛|服务)时间[：:]?", lines[n-2].strip()))):
            marks[n] = ("public", "分时段安排，请核对开放时间")
            continue
        if (m := _ROUND_TITLE.fullmatch(row)) and n < len(lines):
            following = lines[n].strip()
            if (re.match(r"^(?:活动|比赛)?(?:时间|日期)[：:]", following)
                    and (_WHEN.search(following) or re.search(_CLOCK, following))
                    and not _PRIVATE.search(following) and not _STAFF.search(following) and "后台" not in following):
                stages.update(_ROUND.findall(m[1]))
                marks[n+1] = ("stage", m[1] + _dated_kind(following, column) + "，请核对原文")
            continue
        if (m := _GROUP_TIME.search(row)) and _WHEN.search(row):
            group = m[1] or m[2]
            groups.add(group)
            if "报名" in row or column == "报名":
                key = "报名时间"
            elif column:
                key = "材料提交时间"
            else:
                key = "时间" if group.endswith("组") else "分组时间"
            marks[n] = ("group", group + key)
            continue
        m = _STAGE_LINE.match(row)
        if not m and _WHEN.search(row) and re.match(r"^(?:20\d{2}\s*年)?\d{1,2}\s*月", row):
            m = _ROUND.search(row)
            if not m or not re.fullmatch(r"(?:进行|开始|举行|结束)?[。；]?", row[m.end():].strip()):
                continue
            stage = m[0]
        elif m:
            stage = m[1]
        else:
            continue
        rules = bool(_RULE.search(row))
        if "评委" in row and not rules:
            continue
        if not (_WHEN.search(row) or _AT.search(row) or re.search(_CLOCK, row) or rules):
            continue
        stages.update(_ROUND.findall(stage))
        if re.search(r"晋级|通过|入围|胜出", row):
            stages.update(_ROUND.findall(row))
        if _WHEN.search(row) or re.search(_CLOCK, row) or re.search(r"另行|暂定|拟定", row):
            kind = _dated_kind(row, column)
        elif re.search(r"地点|场地", row):
            kind = "地点"
        elif re.search(r"限时|分钟|秒钟|时长", row):
            kind = "时长与规则"
        else:
            kind = "规则" if rules else "安排"
        marks[n] = ("stage", stage + kind)
    show = {"stage": len(stages) >= 2, "outline": len(stages) < 2,
            "phase": len(phases) >= 2, "group": len(groups) >= 2,
            "heat": "groups" in heat_info and len(heat_info) >= 2, "public": True}
    return [dict(line=n, end=n, label=label) for n, (kind, label) in marks.items()
            if show[kind]][:16]


_SHARED = re.compile(_PREFIX + r"(?:总|统一|大赛|比赛|活动|全体|参赛)?"
                     r"(报名(?:时间|截止|对象|方法|方式|渠道|要求|须知|办法|材料|流程|地点)?|参赛要求|"
                     r"参加办法|参赛对象|参与对象|参与须知|参赛须知|参加须知|活动对象|"
                     r"作品要求|投稿要求|注意事项)\s*(?:[：:]|$)")
_TRACK = re.compile(r"(?:^|[（(])([\u4e00-\u9fffA-Za-z]{1,12}赛道)(?:$|[）)])")


def _intro_references(lines, sections, chosen):
    """Only point from an overview to a named timetable or an entrant rule.

    Eligibility for contestants cannot be assumed to include a second audience
    at the same event. Unqualified signups therefore need separate evidence.
    """
    match = _CAPSULE.fullmatch(lines[chosen["line"]-1].strip())
    if not match or chosen["line"] != chosen["end"]:
        return None
    kind = match[2]
    contest = re.compile(r"(?:比赛|竞赛)$")
    entrants = (contest.search(kind) and sum(bool(contest.search(x["title"])) for x in sections) == 1)
    matches = re.compile(_PREFIX + rf"(?:{re.escape(match[1])}|{kind})(时间|日期|地点|场地|报名)\s*[：:]")
    hints = []
    visible = dict(plan_sections.visible_rows(lines))
    for n, raw in visible.items():
        if n <= sections[-1]["end"]:
            continue
        text = raw.strip()
        if _END.match(text) or _INTRO.fullmatch(text):
            break
        if len(text) > 150 or _PRIVATE.search(text) or _STAFF.search(text):
            continue
        if m := matches.match(text):
            hints.append(dict(line=n, end=n, label="同名环节的" + m[1] + "，请核对原文"))
        elif entrants and re.fullmatch(_PREFIX + r"(?:活动|比赛|竞赛|参赛)?报名[：:]?", text):
            count = 0
            for j in range(n+1, min(n+60, len(lines))+1):
                row = visible.get(j, "").strip()
                if not row:
                    continue
                count += 1
                if count > 12 or _MAJOR.match(row) or _PAREN.match(row) or _NUMBER.match(row) or _END.match(row):
                    break
                if not _PRIVATE.search(row) and re.search("参赛|选手", row) and not _STAFF.search(row):
                    hints.append(dict(line=n, end=n, label="另列报名，请核对参赛条件"))
                    hints.append(dict(line=j, end=j, label="另列参赛条件，请核对适用范围"))
                    break
    return hints[:10]


def related(lines, chosen):
    """Indexes into the original plan only. Never append text to a selection."""
    if not chosen:
        return []
    from .plan_review import parts
    sections = parts(lines)
    if not sections or chosen not in sections:
        return []
    intro = _intro_references(lines, sections, chosen)
    if intro is not None:
        return intro
    start, stop = sections[0]["line"], sections[-1]["end"]
    # A missing first or last card may still have a public registration
    # field. Only an explicitly shared label can apply outside these forms.
    body = [s.strip() for s in lines[start:sections[0]["end"]] if s.strip()]
    category = next((s.strip() for s in reversed(lines[:start-1]) if s.strip()), "")
    standalone = (_GENRE.fullmatch(category) or
                  len(body) >= 4 and _HOST_ROW.match(body[1]) and _DATE_ROW.match(body[2]) and _PLACE_ROW.match(body[3]))
    track = _TRACK.search(chosen["title"])
    hints = []
    outside_menu = True
    registration = False
    for n, raw in plan_sections.visible_rows(lines):
        if start <= n <= stop:
            continue
        text = raw.strip()
        if not text:
            continue
        if _END.match(text) and n > stop:
            break
        m = _SHARED.match(text)
        if _COMMON.match(text):
            if not _PRIVATE.search(text):
                hints.append(dict(line=n, end=n, label="各项共用要求，请核对适用范围"))
            continue
        if standalone:
            continue
        if _MAJOR.match(text):
            outside_menu = True
            registration = bool(m and "报名" in m[1])
        elif (_PAREN.match(text) or _NUMBER.match(text)) and n > stop:
            # A following project not offered as a choice may still have
            # a private application. Do not call it a shared signup.
            outside_menu = bool(m and (outside_menu or registration or "统一" in text))
        if len(text) > 150 or _PRIVATE.search(text):
            continue
        if outside_menu and m and not re.search(r"志愿者|工作人员|裁判|评委|工作组", text):
            hints.append(dict(line=n, end=n, label="总方案 · " + m[1]))
        elif registration and track and re.match(_PREFIX + re.escape(track[1]) + r"(?:[（(：:]|$)", text):
            hints.append(dict(line=n, end=n, label="同名赛道，请核对报名条件"))
    return hints[:10]
