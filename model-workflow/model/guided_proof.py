"""Read local exports back. A plan passing its checks does not approve publication."""
import hashlib
import json
import re
from PIL import Image
from xml.etree import ElementTree as ET
from zipfile import ZipFile, BadZipFile
from . import editorial, guidance, poster


def image_checks(doc, plan):
    """Check actual embedded bytes and their reading order against the studio's asset manifest."""
    expected = [plan["assets"][b["asset"]]["sha256"] for b in plan["blocks"] if b.get("asset")]
    if not expected:
        return []
    with ZipFile(doc) as archive:
        relations = ET.fromstring(archive.read("word/_rels/document.xml.rels"))
        media = {n.get("Id"): n.get("Target") for n in relations
                 if n.get("Type", "").endswith("/image") and n.get("TargetMode") != "External"}
        tree = ET.fromstring(archive.read("word/document.xml"))
        selected = []
        for node in tree.findall(".//{*}blip"):
            key = node.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed")
            path = media.get(key, "")
            if not re.fullmatch(r"media/[^/]+", path):
                return ["Word 有无法核对的图片引用"]
            selected.append(hashlib.sha256(archive.read("word/"+path)).hexdigest())
    return [] if selected == expected else ["Word 嵌入的图片或先后顺序与版式记录不符"]


def cover_checks(folder):
    problems = []
    for title, ratio in (("方封面",100), ("横封面",235), ("双图封面",335)):
        try:
            with Image.open(folder/(title+".png")) as cover:
                if cover.format != "PNG" or cover.width*100 != cover.height*ratio:
                    problems.append(title+"宽高比或格式不符")
                cover.verify()
        except (OSError, SyntaxError, ValueError):
            problems.append(title+"缺失或无法读取")
    return problems


def centered_cover_check(folder):
    """Inspect the actual SVG view box and the smaller, centred crop, not just PNG ratios."""
    name = "秀米居中裁切封面"
    try:
        with Image.open(folder/(name+".png")) as im:
            if im.format != "PNG" or im.size != (2350, 1000):
                return ["居中封面应导出为 2350 × 1000 的 PNG"]
            im.verify()
        root = ET.parse(folder/(name+".svg")).getroot()
        if root.get("viewBox") != "0 0 2350 1000":
            return ["居中封面画布与预期不符"]
        frame = root.find(".//{*}svg")
        img = frame.find("./{*}image") if frame is not None else None
        if img is None:
            return ["居中封面缺少主图"]
        rect = tuple(int(frame.get(k)) for k in ("x", "y", "width", "height"))
        w, h = rect[2:]
        if (int(img.get("width")), int(img.get("height"))) != (w, h):
            return ["封面主图边界不一致，请检查方图裁切"]
        panorama = poster.LIBRARY / "folio-wide.png"
        wide = (rect in ((0, 0, 2350, 656), (0, 0, 2350, 667))
                and panorama.is_file() and img.get("preserveAspectRatio") == "xMidYMid slice"
                and img.get("{http://www.w3.org/1999/xlink}href") == poster.load_art(panorama))
        contained = (img.get("preserveAspectRatio") == "xMidYMid meet"
                     and 675 <= rect[0] < rect[0]+w <= 1675 and 0 <= rect[1] < rect[1]+h <= 1000)
        if not (wide or contained):
            return ["封面主图未落在居中方图范围内，请检查人物与主体"]
        fields = set()
        for node in root.findall(".//{*}text"):
            key = node.get("id", "").split("-")[0]
            if key not in ("event", "organization", "mark"):
                continue
            fields.add(key)
            text = node.text or ""
            width = float(node.get("font-size")) * poster.width(text)
            width += float(node.get("letter-spacing", "0")) * (len(text)-1)
            offset = {"start": 0, "middle": 0.5, "end": 1}[node.get("text-anchor", "start")]
            x = float(node.get("x")) - width * offset
            if x < 675 or x+width > 1675 or text.endswith("…"):
                return ["居中方图可能裁到标题或署名，或文字已缩写"]
        if len(fields) != 3:
            return ["居中封面缺少标题、署名或试稿提示"]
    except (KeyError, OSError, ET.ParseError, TypeError, ValueError):
        return ["居中封面文件不完整或无法核对"]
    return []


def word_checks(doc, f, trace, anchor, *, continuation=()):
    with ZipFile(doc) as archive:
        tree = ET.fromstring(archive.read("word/document.xml"))
    rows = tree.findall(".//{*}p")
    paragraphs = ["".join(n.text or "" for n in p.findall(".//{*}t")) for p in rows]
    # Rejoin only exact, adjacent text pairs recorded by the Word exporter.
    # A picture, blank line or unrelated paragraph must never be crossed.
    if continuation:
        joins=set(continuation)
        if (len(joins)!=len(continuation) or any(
                type(i) is not int or not 0<i<len(rows) or i-1 in joins
                or not all(paragraphs[j] and rows[j].find(".//{*}drawing") is None for j in (i-1,i))
                for i in joins)):
            return ["排版续段位置与导出记录不一致"]
        for i in sorted(joins,reverse=True):
            paragraphs[i-1]+=paragraphs.pop(i)
    content = "\n".join(paragraphs)
    fields = [f[k] for k in ("name", "date", "place", "signup", "deadline", "audience")
              if f.get(k) and not editorial.filing_note(f,k)]
    fields += list(f.get("required", []))
    issues = []
    if any(not word in content for word in fields):
        issues.append("导出后 Word 缺少已核对的活动信息")
    if f.get("past_event") and ("往期活动" not in content or
            (not editorial.filing_note(f,"signup") and content.index("往期活动") > content.find(f["signup"]))):
        issues.append("往期说明缺失或位置过晚")
    if trace.get("pictures") and anchor:
        matched = any(t == anchor and p.find(".//{*}drawing") is not None
                      for t, p in zip(paragraphs, rows[1:]))
        if not matched:
            issues.append("导出后未找到紧接传阅动作的说明图")
    qa=trace.get("reader_question",{})
    if qa.get("adopted"):
        q=qa["question"]
        pairs=list(zip(paragraphs,paragraphs[1:]))
        if paragraphs.count(q)!=1 or (q,qa["answer"]) not in pairs:
            issues.append("导出后提问与原答复没有相邻，需核对")
    if "示范" in trace.get("order", []) and "示范" not in content:
        issues.append("导出后未找到示范说明")
    return issues


def poster_checks(path, f):
    tree = ET.parse(path)
    nodes = list(tree.findall(".//{*}text"))
    def text(key):
        return "".join(n.text or "" for n in nodes
                       if re.fullmatch(key+r"(?:-\d+)?", n.get("id", "")))
    wanted = {"event": "name", "date": "date", "location": "place", "organization": "account"}
    if f.get("signup") and not f.get("past_event"):
        wanted["access"] = "signup"
    if poster.cutoff(f,f.get("signup","")):
        wanted["deadline"]="deadline"
    issues = []
    expected=poster.print_fields(f)
    if any(text(key) != expected[src] for key, src in wanted.items()):
        issues.append("海报上有信息缩写或缺失，请核对海报文案")
    if f.get("past_event") and "往期" not in text("mark"):
        issues.append("海报未标明往期活动")
    if f.get("past_event") and f.get("signup") and f["signup"] in text("access"):
        issues.append("往期海报仍然展示原报名入口")
    if f.get("past_event") and text("deadline"):
        issues.append("往期海报仍然展示原报名截止时间")
    actual = next((k for k in guidance.COMPOSITIONS if tree.find(
        f".//{{*}}g[@id='composition-{k}']") is not None), "original")
    scale = 320 / float(tree.getroot().get("width"))
    small = min((float(n.get("font-size")) * scale for n in nodes
                 if re.fullmatch(r"(?:date|location|access|deadline)(?:-\d+)?", n.get("id", ""))), default=0)
    if small < 9.99 and any(expected.get(src) for key,src in wanted.items() if key in
                            ("date","location","access","deadline")):
        issues.append("海报缩至 320 像素时存在小于 10 像素的关键信息")
    return issues, actual, round(small, 1)


def finish(folder, f, trace, anchor="", *, continuation=()):
    """Summaries are safe for the UI. Neither prompts nor raw model replies are logged."""
    problems, labels = [], []
    doc = folder/"秀米带图稿.docx"
    if not doc.is_file():
        doc = folder/"秀米文字稿.docx"
    try:
        errors = word_checks(doc, f, trace, anchor)
        problems.extend(errors)
        if not errors:
            labels.append("已回读 Word，逐字核对活动信息")
        styled=folder/"秀米排版稿.docx"
        if styled.is_file():
            # A decorative heading can carry a question as artwork. Check
            # event details as actual text independently of its appearance.
            styled_errors=word_checks(styled,f,{},"",continuation=continuation)
            if styled_errors:
                problems.extend("秀米排版稿 · "+msg for msg in styled_errors)
            else:
                labels.append("排版稿中的活动信息仍为可编辑文字")
        manifest = folder/"版式.json"
        if manifest.is_file():
            plan = json.loads(manifest.read_text(encoding="utf8"))
            pics = image_checks(doc, plan)
            problems.extend(pics)
            if not pics and plan.get("assets"):
                labels.append("已核对 Word 中的图片与顺序")
                if not errors and anchor and trace.get("pictures"):
                    labels.append("递纸插画紧跟传阅段落")
    except (OSError, BadZipFile, KeyError, TypeError, AttributeError, ET.ParseError, ValueError):
        problems.append("Word 尚未完成回读检查")
    if not trace.get("article_only"):
        try:
            errors, layout, size = poster_checks(folder/"海报与封面"/"海报.svg", f)
            problems.extend(errors)
            trace.update(actual_layout=layout, min_px_at_320=size)
            kind = guidance.COMPOSITIONS.get(layout, "原版式")
            labels.append(f"海报采用{kind}，320 像素预览的最小信息字号约 {size:g} 像素")
            if not errors and f.get("past_event"):
                labels.append("海报已标往期，完整报名说明保留在推文和海报文案中")
            if not (folder/"海报与封面"/"海报.png").is_file():
                problems.append("未取得海报 PNG，请检查矢量稿")
            covers = cover_checks(folder/"海报与封面")
            problems.extend(covers)
            if not covers:
                labels.append("方封面、横封面和双图封面尺寸比例均符合要求")
            crop = centered_cover_check(folder/"海报与封面")
            problems.extend(crop)
            if not crop:
                labels.append("已核对居中方图的主图范围和文字宽度，请再看实际主体位置")
        except (OSError, ET.ParseError, TypeError, ValueError):
            problems.append("海报尚未完成回读检查")
    trace.update(checked=labels, issues=problems)
    return trace
