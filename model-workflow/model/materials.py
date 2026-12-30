"""Source-scoped intake. Preserve competing values. No external OCR or uploads."""

import re
from pathlib import Path

from .collect import digest
from . import editorial, notice, plan_review, plan_sections, plan_word, plan_pages

ALIASES = {
    "活动名称": "name",
    "主题": "name",
    "活动主题": "name",
    "名称": "name",
    "活动时间": "date",
    "时间": "date",
    "日期": "date",
    "领取时间": "date",
    "活动地点": "place",
    "地点": "place",
    "领取地点": "place",
    "内容": "detail",
    "活动内容": "detail",
    "活动流程": "detail",
    "要求": "detail",
    "组织": "account",
    "组织名称": "account",
    "主办方": "account",
    "校内主办方": "account",
    "主办单位": "account",
    "校内主办单位": "account",
    "校内承办方": "organizer",
    "承办方": "organizer",
    "活动人数": "people",
    "活动对象": "audience",
    "招募对象": "audience",
    "参与对象": "audience",
    "报名对象": "audience",
    "稿件类型": "mode",
    "类型": "mode",
    "报名方式": "signup",
    "报名": "signup",
    "人数": "people",
    "嘉宾": "guest",
    "报名截止": "deadline",
    "报名截止时间": "deadline",
}
FIELDS = re.compile(r"^\s*(?:[-*#]+\s*)?(" + "|".join(ALIASES) + r")\s*[：:]\s*(.*)$")
DATE = re.compile(
    r"(?:(?:20\d\d)[./年-])?\d{1,2}(?:月|[./-])\d{1,2}(?:日|号)?(?:\s*\d{1,2}[:：]\d\d(?:[—~至-]\d{1,2}[:：]\d\d)?)?"
)


def pages(path):
    suffix = path.suffix.lower()
    if path.stat().st_size > 25_000_000:
        raise ValueError("素材超过 25 MB，请拆分")
    if suffix in (".txt", ".md"):
        yield path.read_text(encoding="utf-8-sig")
    elif suffix == ".docx":
        yield plan_word.read(path, ALIASES)
    elif suffix == ".pdf":
        from pypdf import PdfReader

        doc = PdfReader(str(path))
        if doc.is_encrypted or len(doc.pages) > 80:
            raise ValueError("请提供非加密、80 页以内的 PDF")
        for page in doc.pages:
            yield page.extract_text() or ""
    elif suffix in (".png", ".jpg", ".jpeg", ".webp"):
        yield ""
    else:
        raise ValueError("暂不支持 " + suffix)


SECTION = re.compile(r"^\s*[一二三四五六七八九十]+、\s*(.*)$")


def cover_title(text):
    """Offer a title for confirmation in a single-document form only.
    An unlabelled cover never resolves a conflict in the evidence table.
    """
    rows = [s.strip() for s in text.splitlines() if s.strip()]
    if len(rows)<4:
        return ""
    title=re.sub(r"^#{1,3}\s+","",rows[0]).strip()
    form=re.fullmatch(r"(?:#{1,3}\s*)?一、\s*活动(?:信息|概况|基本信息)[：:]?",rows[1])
    if not form:
        # Word title pages often put 策 / 划 / 书 in three separate paragraphs.
        # Only accept an explicit cover, not a web page title or an institution.
        marker=r"策\s*划\s*[书案]"
        if re.search(marker+r"$",title):
            title=re.sub(marker+r"$","",title).strip()
        else:
            count=next((i for i in (1,2) if any(re.fullmatch(r"(?:活动)?"+marker,"".join(rows[i:i+j]))
                                               for j in range(1,5))),None)
            if count is None or (count==2 and not re.fullmatch(r"“[^”]+”|《[^》]+》",title)):
                return ""
            title="".join([title]+rows[1:count])
        # Some forms prefix the quoted event with school, academic year and
        # organizing club. Recognise only this complete pattern; don't strip
        # years or numbers from the actual name.
        named=re.fullmatch(r"[^：:。！？@#]{2,32}(?:大学|学院|学校)\s*20\d\d\s*[-—至]\s*20\d\d\s*学年"
                           r"[^：:。！？“”]{1,36}(?:社团|协会|俱乐部|社|学会|团队|中心|学生会)\s*(“[^”]{2,35}”.{0,20})",title)
        if named:
            title=named[1]
        # Require corroborating structured metadata, keeping the title a
        # suggestion only. The original source still needs confirmation.
        headings={h[0] for line in rows[1:] if len(line)<=230 and (h:=notice.heading(line))}
        if "name" in headings or "date" not in headings or not ({"place","account"} & headings):
            return ""
    if (not 3 <= len(title) <= 48 or FIELDS.match(title) or SECTION.match(title)
            or DATE.search(title) or not re.search(r"[\u4e00-\u9fffA-Za-z]",title)
            or re.search(r"[：:；;。<>\[\]【】#/@]|\d{6}|内部|保密|联系|手机|策划[书案]|活动方案|活动计划|申请表|附件|待定|待审|草[稿案]|^(?:主办|承办|负责人)|(?:协会|学园|学院|大学|团委|学生会|俱乐部|工作室|社团|项目组)$",title)):
        return ""
    if not form:
        return title
    labelled = {ALIASES[m[1]] for line in rows[2:] if (m:=FIELDS.match(line)) and m[2].strip()}
    return title if "name" not in labelled and {"date","place"}<=labelled else ""


_DETAIL = re.compile(r"^\s*(?:#{1,4}\s+|[一二三四五六七八九十]+、\s*|[（(]?\d{1,2}[）).．、]\s*)?"
                     r"(?:活动内容|活动流程|主要安排|现场流程|现场做什么|活动安排|(?:内容|要求)(?=\s*[：:]\s*$))\s*"
                     r"(?:(?:[：:]\s*)(?P<first>.*))?$")
_ADJACENT = re.compile(r"^(?:[一二三四五六七八九十]+、\s*)?(?:参与须知|入场须知|参加须知|"
                       r"注意事项|其他说明|其他事项|温馨提示|参与要求)\s*[：:]?$")


_PHASE=r"^\s*(?:[（(]?[一二三四五六七八九十\d]{1,3}[、.．)）]\s*)?"
_BACKSTAGE=re.compile(_PHASE+r"(?:前期(?:准备(?:和宣传工作|工作)?|宣传|工作)|活动前期(?:准备)?|活动后期(?:总结)?|"
                       r"后期(?:工作|总结|活动总结|整理|安排)|筹备(?:阶段|工作)|赛前准备|宣传工作|宣传及报名工作|举办社团会议|"
                       r"各组任务分配(?:及指导)?|应急预案|人员配置|人员安排|活动总结|物资准备)\s*[：:]?\s*$")
_PROGRAMME=re.compile(_PHASE+r"(?:现场流程|活动当天|当天流程|活动进行(?:中|时)?|活动中期|中期活动开展|现场活动|"
                        r"活动流程(?:时间安排)?|竞赛形式|比赛环节|比赛流程|比赛过程|体验环节|现场安排)\s*[：:]?\s*$")


# A clock time next to a crew call must not become the public opening time.
_SETUP_TASK=re.compile(_PHASE+r"(?:.*?(?:布置场地|搬运(?:设备|物资)|搬至预定|分配的任务|调试设备|摆放桌椅)|"
                       r"(?:当天)?(?:\d{1,2}[:：]\d{2}\s*)?(?:演出成员|演职人员|工作人员|志愿者)(?:提前|全部|统一)?(?:到场|集合|签到)|"
                       r"联系(?:新闻中心|宣传部|摄影组|后勤))")
_GUEST=re.compile(r"观众|参加者|参赛者|参与者|凭票|凭证|入场须知|请同学|对外开放")
# Only affirmative venue declarations. These can challenge a labelled venue,
# never fill the form by themselves or infer a location from the introduction.
_VENUE=re.compile(r"(?:^|[。；！]\s*)(?:本次|本场|此次)?活动(?:场地|地点)(?:选取在|设在|确定为|定在|为)"
                  r"([\u4e00-\u9fffA-Za-z0-9· ]{0,32}?(?:操场|运动场|体育场|球场|报告厅|图书馆|会议室|教室|活动室|广场|礼堂|馆|楼|室))(?=[。，；！\s]|$)")


_VENUE_INTRO=re.compile(
    r"(?:本次|此次|本场|活动|比赛|讲座|演出|晚会|沙龙|展览)(?:活动)?(?:将于|定于|将)?"
    r"(?:(?:20\d{2}年)?\d{1,2}月\d{1,2}日(?:上午|下午|晚上|晚|中午|早)?(?:\s*\d{1,2}[:：]\d{2})?)?"
    r"在([\u4e00-\u9fffA-Za-z0-9· ]{2,32}?(?:操场|运动场|体育场|球场|报告厅|图书馆|会议室|教室|活动室|"
    r"广场|礼堂|馆|楼|室|厅|楼[A-Za-z]?\d{2,4})(?:[A-Za-z]?\d{2,4})?)"
    r"(?:正式|火热|如期|隆重)?(?:举行|举办|开展|开幕|开启|开讲|上演|拉开帷幕|举办|进行|开赛)")


def _venue_conflicts(sources, options):
    if not options:
        return
    labels=tuple(options)
    for source in sources:
        for n,line in enumerate(source["text"].splitlines(),1):
            for match in (*_VENUE.finditer(line),*_VENUE_INTRO.finditer(line)):
                if match.re is _VENUE_INTRO and re.search(r"原定|往年|上(?:一届|次|回|学期)|去年|假如|如果|曾经|原计划|例如|备选|拟于|建议|暂定",line[:match.start()]):
                    continue
                value=match[1].strip()
                if (not value or re.search(r"原定|若|暂定|可能|原为|暂未|备选|待定|还是|或者|不在|原计划|例如|原来|备用|除非|其他|请勿",value)
                        or any(value in item or item in value for item in labels)):
                    continue
                # Collapse descriptive repetitions like 校区操场 and 操场.
                if not any(known.endswith(value) or value.endswith(known) for known in options):
                    options.setdefault(value,[]).append(dict(source=source["source"],line=n))


def _programme_start(lines,start):
    """Choose a labelled public phase only in a block starting with staff tasks.
    A standalone preparation section is not a public programme. Do not scan
    across a different event or concatenate disjoint chunks of the plan.
    """
    for i in range(start,len(lines)):
        row=lines[i].strip()
        if SECTION.match(row) or FIELDS.match(row) or notice.heading(row):
            return None
        if _PROGRAMME.fullmatch(row):
            return i+1
    return None


def _continuation(lines, i, match):
    """Keep adjacent instructions in the same source range as a plan.

    Stop before another event, field or back-office section. A labelled
    one-liner may also have numbered steps on the following lines.
    """
    start = (match["first"] or "").strip()
    rows = [start] if start else []
    j = i + 1
    end = i
    in_notes = False
    skipped_setup = False
    if not start:
        while j<len(lines) and not lines[j].strip():
            j+=1
        if j<len(lines) and _BACKSTAGE.fullmatch(lines[j]):
            j=_programme_start(lines,j+1)
            if j is None:
                return "",i
    while j < len(lines):
        row = lines[j].strip()
        if row and (_SETUP_TASK.match(row) or plan_sections.CHORES.match(row)) and not _GUEST.search(row):
            if rows:
                break
            skipped_setup = True
            j += 1
            continue
        if skipped_setup and row and not rows and not (_GUEST.search(row) or _PROGRAMME.fullmatch(row)
                                                       or re.search(r"演出开始|比赛开始|开幕式|活动开始",row)):
            break
        if _BACKSTAGE.fullmatch(row) or (not rows and notice.is_column(row)):
            break
        if _ADJACENT.fullmatch(row):
            # Vague “other” sections can contain credits or internal tasks.
            # Read them only when they start with a participant condition.
            if "其他" in row:
                following = next((x for x in lines[j+1:] if x.strip()), "")
                if not (plan_sections.REMINDER.search(following) or editorial.LIMIT.search(following)):
                    break
            in_notes = True
            j += 1
            continue
        numbered = editorial.STEP.match(row)
        if (SECTION.match(row) or FIELDS.match(row) or notice.heading(row) or _DETAIL.match(row)
                or (plan_sections.PRIVATE.match(row) and not numbered)
                or re.match(r"^(?:附件[一二三\d]*|附录|落款|主办|承办|联系人|联系电话)[：:\s]", row)):
            break
        if row:
            if start and len(rows) == 1 and not (numbered or in_notes):
                break
            rows.append(row)
            end = j
        j += 1
    return "\n".join(rows), end


def sections(lines, first_page):
    """Collect only explicit plan structures. Never infer approval or publication mode."""
    indices = [i for i, line in enumerate(lines) if line.strip()]
    if first_page and len(indices) >= 2:
        i, j = indices[:2]
        title, subtitle = lines[i].strip(), lines[j].strip()
        if (subtitle.startswith("——") and not FIELDS.match(title)
                and not SECTION.match(title) and len(title + subtitle) < 150):
            yield i, "name", title + subtitle, j
    for i in indices:
        people = FIELDS.match(lines[i])
        if people and ALIASES[people[1]] == "people":
            # The staffing headcount in a plan is not part of the invitation.
            group = re.search(r"面向([^，。；（）;()\n]{1,45})", people[2])
            if group:
                audience = re.sub(r"(?:跨院系)?招募$", "", group[1]).strip()
                if audience and not re.search(r"工作人员|联系人|负责人|志愿者人数|电话|\d{7}", audience):
                    yield i, "audience", audience, i
        heading = _DETAIL.fullmatch(lines[i])
        if not heading:
            continue
        detail, end = _continuation(lines,i,heading)
        if detail:
            yield i, "detail", detail, end


def intake(paths):
    candidates = {}
    evidence = []
    snippets = []
    warnings = []
    held=set()
    open_signup=False
    for path in map(Path, paths):
        for page, raw in enumerate(pages(path), 1):
            ref = f"{path.name} / {page}"
            if not raw.strip():
                warnings.append(f"{ref} 需要人工核对或另附图片说明，未识别图中事实")
                continue
            snippets.append({"source": ref, "text": raw, "checksum": digest(raw)})
            lines = raw.splitlines()
            if plan_review.translated_conflict(lines):
                held.add("date")
                warnings.append(plan_review.CROSS_DATE)
            table=notice.scan(lines,FIELDS)
            open_signup=bool(open_signup or table.signup_heading)
            for key,value,first,last in table.fields:
                options=candidates.setdefault(key,{})
                options.setdefault(value,[]).append(dict(source=ref,line=first+1,end_line=last+1,heading=True))
            multi_detail = set()
            rows=list(sections(lines, page==1))
            details=[row for row in rows if row[1]=="detail"]
            if not (table.blocked & {"name","detail"}) and (
                    intro:=plan_review.public_intro(lines,details) or plan_pages.passage(lines,details)):
                multi_detail.update(row[0] for row in details)
                rows=[row for row in rows if row[1]!="detail"]
                if intro[0] is not None:
                    rows.append(intro[0])
                warnings.append(intro[1])
            if not table.blocked & {"name","detail"}:
                rows=plan_pages.separate(lines,rows,table)
            held.update(table.blocked)
            warnings.extend(table.notes)
            for begin, field, value, end in rows:
                if field == "detail":
                    multi_detail.add(begin)
                options = candidates.setdefault(field, {})
                options.setdefault(value, []).append(
                    {"source": ref, "line": begin + 1, "end_line": end + 1}
                )
            if "问卷星" in raw and "素拓网" in raw:
                warnings.append(f"{ref} 同时提到问卷星与素拓网，请分别核对活动报名和学分认定要求")
            for n, line in enumerate(lines, 1):
                if n-1 in table.skip or n-1 in multi_detail:
                    continue
                match = FIELDS.match(line)
                if not match:
                    for m in DATE.finditer(line):
                        evidence.append(
                            {
                                "source": ref,
                                "line": n,
                                "possible_date": m.group(),
                                "context": line[:180],
                            }
                        )
                    continue
                field = ALIASES[match[1]]
                value = match[2].strip()
                if not value:
                    continue
                options = candidates.setdefault(field, {})
                options.setdefault(value, []).append({"source": ref, "line": n})
    # Ordinary labels and section headings may bypass the table scanner.
    # Keep their evidence visible but do not use a reference as a date.
    for key in ("date","place","deadline"):
        if key not in held and any(notice.indirect(v) for v in candidates.get(key,{})):
            held.add(key)
            warnings.append(notice.NAMES[key]+"有待定或调整的说法，请对照原文核对。")
    # A reference to an absent appendix isn't an event description. Keep
    # the page in the proof view so a reviewer can locate the missing source.
    for field in ("date", "place", "detail", "signup"):
        options=candidates.get(field)
        if not options:
            continue
        absent=[v for v in options if re.fullmatch(
            r"(?:[（(]?\s*)?(?:具体|详情|内容)?(?:详见|见|参见|请见|另见|见下)(?:下|后)?(?:附[表件录图]|列表|表格|链接|[下上]图|图表|表)"
            r"[\d一二三四五六七八九十]*[\s）)。；,，]*",v.strip())]
        for v in absent:
            del options[v]
        if absent:
            warnings.append(plan_pages.ATTACH)
            if not options:
                del candidates[field]
    # City-wide coverage is not a meeting point. A stacked host list must
    # not be truncated to its first school or department.
    venues=candidates.get("place",{})
    if len(venues)==1:
        venue=next(iter(venues))
        if re.fullmatch(r"[\u4e00-\u9fff]{2,12}(?:市区|全市|全境|城区|全区|全校范围)",venue) or (
                re.search(r"及|、|和",venue) and "市区" in venue and not re.search(
                    r"集合|签到|街|号|路|门|楼|室|广场|操场|体育馆",venue)):
            held.add("place")
            warnings.append(plan_pages.AREA)
    _venue_conflicts(snippets,candidates.get("place"))
    dates=candidates.get("date",{})
    if len(snippets)==len(dates)==1 and "date" not in held:
        origin=snippets[0]
        conflict=plan_review.closing_conflict(origin["text"].splitlines(),next(iter(dates)))
        if conflict:
            n,clock=conflict
            # An end time alone cannot serve as an alternative whole date.
            held.add("date")
            warnings.append(plan_review.END_MISMATCH)
            dates.setdefault(clock,[]).append(dict(source=origin["source"],line=n,partial=True))
    facts = {k: next(iter(opts)) for k, opts in candidates.items() if len(opts) == 1 and k not in held}
    if open_signup and not facts.get("signup"):
        warnings.append(notice.BLANK_SIGNUP)
    conflicts = {k: list(opts) for k, opts in candidates.items() if len(opts) > 1}
    required = ["account", "name", "date", "place", "mode", "detail"] + (
        ["signup"] if facts.get("mode") == "预告" else []
    )
    return {
        "facts": {**facts, "confirmed": False},
        "missing": [k for k in required if not facts.get(k)],
        "conflicts": conflicts,
        "held": sorted(held),
        "signup_heading": open_signup,
        "evidence": candidates,
        "date_hints": evidence,
        "warnings": list(dict.fromkeys(warnings)),
        "sources": snippets,
        "instruction": "按来源核对事实，特别是日期冲突、人物和授权。只把已确认事实传给写稿步骤。",
    }
