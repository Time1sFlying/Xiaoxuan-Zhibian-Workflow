"""Source-scoped intake. Preserve competing values. No external OCR or uploads."""

import re
from pathlib import Path

from .collect import digest
from . import editorial, notice, plan_sections, plan_word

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
    if len(rows)<4 or not re.fullmatch(r"(?:#{1,3}\s*)?一、\s*活动(?:信息|概况|基本信息)[：:]?",rows[1]):
        return ""
    title = re.sub(r"^#{1,3}\s+","",rows[0]).strip()
    if (not 3 <= len(title) <= 48 or FIELDS.match(title) or SECTION.match(title)
            or DATE.search(title) or not re.search(r"[\u4e00-\u9fffA-Za-z]",title)
            or re.search(r"[：:；;。<>\[\]【】#/@]|\d{6}|内部|保密|联系|手机|策划[书案]|活动方案|活动计划|申请表|附件|待定|待审|草[稿案]|^(?:主办|承办|负责人)|(?:协会|学园|学院|大学|团委|学生会|俱乐部|工作室|社团|项目组)$",title)):
        return ""
    labelled = {ALIASES[m[1]] for line in rows[2:] if (m:=FIELDS.match(line)) and m[2].strip()}
    return title if "name" not in labelled and {"date","place"}<=labelled else ""


_DETAIL = re.compile(r"^\s*(?:#{1,4}\s+|[一二三四五六七八九十]+、\s*)?"
                     r"(?:活动内容|活动流程|主要安排|现场流程|活动安排|(?:内容|要求)(?=\s*[：:]\s*$))\s*"
                     r"(?:(?:[：:]\s*)(?P<first>.*))?$")
_ADJACENT = re.compile(r"^(?:[一二三四五六七八九十]+、\s*)?(?:参与须知|入场须知|参加须知|"
                       r"注意事项|其他说明|其他事项|温馨提示|参与要求)\s*[：:]?$")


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
    while j < len(lines):
        row = lines[j].strip()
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
            table=notice.scan(lines,FIELDS)
            held.update(table.blocked)
            warnings.extend(table.notes)
            open_signup=bool(open_signup or table.signup_heading)
            for key,value,first,last in table.fields:
                options=candidates.setdefault(key,{})
                options.setdefault(value,[]).append(dict(source=ref,line=first+1,end_line=last+1,heading=True))
            multi_detail = set()
            for begin, field, value, end in sections(lines, page == 1):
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
