"""Source-scoped intake. Preserve competing values. No external OCR or uploads."""

import re
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

from .collect import digest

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
        with ZipFile(path) as archive:
            if archive.getinfo("word/document.xml").file_size > 12_000_000:
                raise ValueError("文档正文过大")
            raw = archive.read("word/document.xml")
            if b"<!DOCTYPE" in raw:
                raise ValueError("不接受文档类型声明")
            root = ET.fromstring(raw)
            ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
            lines = []
            for block in root.iter(ns + "body"):
                for el in block:
                    if el.tag == ns + "p":
                        lines.append("".join(t.text or "" for t in el.iter(ns + "t")))
                    if el.tag == ns + "tbl":
                        for tr in el.iter(ns + "tr"):
                            cells = [
                                "".join(t.text or "" for t in cell.iter(ns + "t")).strip()
                                for cell in tr.iter(ns + "tc")
                            ]
                            if cells:
                                lines.append(cells[0].rstrip("：:") + "：" + " ".join(cells[1:]))
            yield "\n".join(lines)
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
        heading = SECTION.match(lines[i])
        if not heading or heading[1].strip(" ：:") not in ("活动内容", "活动流程"):
            continue
        j = i + 1
        while j < len(lines) and not SECTION.match(lines[j]) and not FIELDS.match(lines[j]):
            j += 1
        detail = "\n".join(line.strip() for line in lines[i+1:j] if line.strip())
        if detail:
            yield i, "detail", detail, j - 1


def intake(paths):
    candidates = {}
    evidence = []
    snippets = []
    warnings = []
    for path in map(Path, paths):
        for page, raw in enumerate(pages(path), 1):
            ref = f"{path.name} / {page}"
            if not raw.strip():
                warnings.append(f"{ref} 需要人工核对或另附图片说明，未识别图中事实")
                continue
            snippets.append({"source": ref, "text": raw, "checksum": digest(raw)})
            lines = raw.splitlines()
            for begin, field, value, end in sections(lines, page == 1):
                options = candidates.setdefault(field, {})
                options.setdefault(value, []).append(
                    {"source": ref, "line": begin + 1, "end_line": end + 1}
                )
            if "问卷星" in raw and "素拓网" in raw:
                warnings.append(f"{ref} 同时提到问卷星与素拓网，请分别核对活动报名和学分认定要求")
            for n, line in enumerate(lines, 1):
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
    facts = {k: next(iter(opts)) for k, opts in candidates.items() if len(opts) == 1}
    conflicts = {k: list(opts) for k, opts in candidates.items() if len(opts) > 1}
    required = ["account", "name", "date", "place", "mode", "detail"] + (
        ["signup"] if facts.get("mode") == "预告" else []
    )
    return {
        "facts": {**facts, "confirmed": False},
        "missing": [k for k in required if not facts.get(k)],
        "conflicts": conflicts,
        "evidence": candidates,
        "date_hints": evidence,
        "warnings": warnings,
        "sources": snippets,
        "instruction": "按来源核对事实，特别是日期冲突、人物和授权。只把已确认事实传给写稿步骤。",
    }
