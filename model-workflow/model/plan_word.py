"""Read visible Word plan paragraphs, breaks, simple numbered lists and tables."""
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_NUM = re.compile(r"^\s*(?:(?:[（(]?\d{1,2})[.．、)）](?!\d)|[①-⑳]|[一二三四五六七八九十]+、)")


def _part(doc, name, limit):
    key = "word/" + name + ".xml"
    if name != "document" and key not in doc.namelist():
        return ET.Element("empty")
    if doc.getinfo(key).file_size > limit:
        raise ValueError("文档正文过大" if name == "document" else "文档列表或样式过大")
    raw = doc.read(key)
    if b"<!DOCTYPE" in raw:
        raise ValueError("不接受文档类型声明")
    return ET.fromstring(raw)


def _val(parent, *path):
    el = parent.find("/".join(_W + tag for tag in path))
    return el.get(_W + "val", "") if el is not None else ""


def _text(element):
    """No run boundary spaces. Explicit line breaks must survive."""
    local = element.tag.removeprefix(_W)
    if local == "t":
        return element.text or ""
    if local in ("br", "cr"):
        return "\n"
    if local == "tab":
        return "\t"
    if local in ("del", "moveFrom", "instrText", "pPr", "rPr", "drawing", "pict"):
        return ""
    if local == "r":
        hidden = element.find(_W+"rPr/"+_W+"vanish")
        if hidden is not None and hidden.get(_W+"val","1") not in ("0", "false", "off"):
            return ""
    return "".join(map(_text, element))


def _paragraph_reader(numbering, styles):
    """Number only simple decimal sequences defined in the document itself.

    Nested outlines, bullets and unsupported formats remain plain text.
    Never infer an activity count from rendered document numbers.
    """
    definitions = {}
    for spec in numbering.findall(_W+"abstractNum"):
        level = spec.find(_W+'lvl[@'+_W+'ilvl="0"]')
        if level is None or _val(level,"numFmt") != "decimal":
            continue
        if _val(level,"lvlText") not in ("%1.", "%1．", "%1、", "%1)", "%1）", "(%1)", "（%1）"):
            continue
        definitions[spec.get(_W+"abstractNumId")] = _val(level,"start") or "1"
    next_number = {}
    for item in numbering.findall(_W+"num"):
        abstract = _val(item,"abstractNumId")
        if abstract not in definitions:
            continue
        override = item.find(_W+'lvlOverride[@'+_W+'ilvl="0"]')
        if override is not None and override.find(_W+"lvl") is not None:
            continue
        first = (_val(override,"startOverride") if override is not None else "") or definitions[abstract]
        if re.fullmatch(r"\d{1,2}",first):
            next_number[item.get(_W+"numId")] = int(first)
    by_style = {s.get(_W+"styleId"):s for s in styles.findall(_W+"style")}

    def read(p):
        text = _text(p)
        num = _val(p,"pPr","numPr","numId")
        level = _val(p,"pPr","numPr","ilvl")
        style = _val(p,"pPr","pStyle")
        seen = set()
        while not num and style in by_style and style not in seen:
            seen.add(style)
            base = by_style[style]
            num = _val(base,"pPr","numPr","numId")
            level = level or _val(base,"pPr","numPr","ilvl")
            style = _val(base,"basedOn")
        if level in ("","0") and num in next_number and num != "0":
            i = next_number[num]
            next_number[num] += 1
            if i <= 99 and text.strip() and not _NUM.match(text):
                return f"{i}. " + text
        return text
    return read


def read(path, aliases):
    with ZipFile(path) as doc:
        body = _part(doc,"document",12_000_000).find(_W+"body")
        paragraph = _paragraph_reader(_part(doc,"numbering",3_000_000), _part(doc,"styles",4_000_000))
    if body is None:
        raise ValueError("未找到 Word 正文")
    lines = []
    for node in body:
        if node.tag == _W+"p":
            lines.append(paragraph(node))
        elif node.tag == _W+"tbl":
            for tr in node.findall(_W+"tr"):
                cells = ["\n".join(paragraph(p) for p in cell.findall(_W+"p")).strip()
                         for cell in tr.findall(_W+"tc")]
                if not cells:
                    continue
                pairs = (len(cells)>=4 and len(cells)%2==0 and
                         all(c.rstrip("：:") in aliases for c in cells[::2]))
                for name, value in (zip(cells[::2],cells[1::2]) if pairs else [(cells[0]," ".join(cells[1:]))]):
                    key = name.rstrip("：:")
                    if aliases.get(key) == "detail" and "\n" in value:
                        # Keep all steps rather than flattening the cell to one label.
                        lines.extend((key+"：",value))
                    else:
                        lines.append(key+"："+" ".join(value.splitlines()))
    return "\n".join(lines)
