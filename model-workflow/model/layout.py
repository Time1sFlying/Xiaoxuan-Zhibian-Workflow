"""One editable article plan, rendered without a browser, remote fonts, cookies or login."""

import base64
import hashlib
import re
from html import escape
from pathlib import Path

from . import club_prints, decoration, editorial, publication, section_art, scene_art
from .corpus import dump
from .poster import load_art
from .review import check


def tokens(text):
    if text.count("**") % 2:
        raise ValueError("加粗标记没有成对出现")
    return [{"text": t, "bold": bool(i % 2)} for i, t in enumerate(text.split("**")) if t]


def plain(block):
    return "".join(t["text"] for t in block.get("runs", []))


PROFILES = {
    "record": ("班级纪实", 14, 2, 2, 12, "right", "#BAB4B4"),
    "field": ("实践图记", 14, 1.8, 1, 11, "right", "#A0A0A0"),
    "club": ("社团招新", 16, 1.8, 1, 12, "left", "#A0A0A0"),
    "campus": ("校园简报", 15, 1.6, 2, 12, "left", "#A0A0A0"),
}
LAYOUTS = {"classic": "基础图文", "journal": "社团手记", "brief": "活动速览", "invite": "社团邀约",
           "story": "图文随笔",
           **{key: values[0] for key, values in {**PROFILES, **publication.EDITIONS}.items()}}
READER_CSS = Path(__file__).with_name("reader_styles.css").read_text(encoding="utf8")


def choose_layout(value, facts):
    if value == "mobile":
        if facts["mode"] == "回顾":
            return "album" if re.search("展|走访|实践|摄影|研学|采风", facts["name"]) else "feature"
        if facts["mode"] == "通知" or re.search("改期|变更|须知|安排|报名通知", facts["name"]):
            return "guide"
        return "letter" if re.search("沙龙|心理|读书会|分享会|团体辅导", facts["name"]) else "feature"
    if value == "auto":
        if re.search("班会|班级活动|班团", facts["name"]):
            return "record"
        if facts["mode"] == "回顾" and re.search("走访|参访|社会实践|调研|研学|采风", facts["name"]):
            return "field"
        if re.search("招新|纳新|招募新|社团开放日", facts["name"]):
            return "club"
        if facts["mode"] == "通知":
            return "brief"
        if editorial.paper_exchange(facts):
            return "story"
        if (facts["mode"] == "预告" and facts.get("signup") and
                not re.search("待确认|待定|待核实|待补充", facts["signup"]) and
                (re.search(r"观星|观月|赏月|夜游|读书会|画展|写生", facts["name"])
                 or editorial.workshop(facts))):
            return "invite"
        if facts["mode"] == "回顾" or re.search(
            r"手作|体验|漫步|夜游|音乐|心理|团辅|团体辅导|摄影|观星|读书|沙龙|放映|桌游|茶会", facts["name"]
        ):
            return "journal"
        return "brief" if facts["mode"] == "预告" else "classic"
    if not isinstance(value, str) or value not in LAYOUTS:
        raise ValueError("请选择已有的正文版式")
    return value


def arrange(plan, *, signup=False, event_name=None):
    """Move whole, recognizable sections only. Never summarize or slice user text."""
    blocks = plan["blocks"]
    style = "brief" if plan["layout"] == "guide" else plan["layout"]
    hero = blocks[1] if len(blocks) > 1 and blocks[1]["type"] == "image" else None
    if style not in ("journal", "brief", "club", "invite"):
        return
    start = 2 if hero else 1
    # A historical/closed status must remain visible above registration details.
    while (start < len(blocks) and blocks[start]["type"] == "paragraph"
           and re.search("往期|试稿|测试稿|报名已|已截止|已结束|已取消|活动延期", plain(blocks[start]))
           and len(plain(blocks[start])) <= 48):
        start += 1
    at = start
    if style in ("journal", "club", "invite") and hero:
        for row in blocks[start:start + 2]:
            if row["type"] not in ("paragraph", "quote") or len(plain(row)) > 70:
                break
            at += 1
    if style == "invite":
        # Keep the opening and the hero together, ahead of the first section.
        while start < len(blocks) and blocks[start]["type"] in ("paragraph", "quote"):
            start += 1
    elif style == "brief":
        while (start < len(blocks) and blocks[start]["type"] == "paragraph"
               and re.search("试排|请勿发布", plain(blocks[start]))):
            start += 1
        at = start
    if style == "brief" or (style == "invite" and plan["mode"] == "预告"):
        # Only a complete date/place group may jump ahead of the lead. Preserve
        # notes on eligibility / deadlines, and never detach a heading from its body.
        for i in range(start, len(blocks)):
            b = blocks[i]
            if style == "invite" and b["type"] in ("rule", "credit"):
                break
            if b["type"] != "section":
                continue
            title = plain(b).strip()
            if not (style == "invite" and title == event_name) and not re.fullmatch(
                r"(?:怎么参加|如何报名|时间与地点|关键信息|(?:活动|报名|参与|实用|基本)(?:信息|详情|须知|指南|方式|安排|时间地点|一览|速览))[：:]?",
                title
            ):
                continue
            end = i + 1
            while end < len(blocks) and blocks[end]["type"] not in ("section", "rule", "credit"):
                end += 1
            chunk = blocks[i:end]
            labels = [r["label"] for r in chunk if r["type"] == "fact"]
            required = {"时间", "地点"}
            if signup and style == "invite" and "参与" not in labels:
                required.add("报名")
            if not required.issubset(labels) or sum(len(plain(r)) for r in chunk) > 500:
                continue
            if style == "invite" and (len(set(labels)) != len(labels) or
                                      any(row["type"] == "fact" for row in blocks[start:i] + blocks[end:])):
                continue
            if style == "invite" and any(
                re.search("待确认|待定|待核实|待补充", plain(r)) for r in chunk if r["type"] == "fact"
            ):
                continue
            blocks[start:end] = chunk + blocks[start:i]
            if style == "brief":
                at += len(chunk)
            plan["frontloaded"] = True
            break
    if hero and style in ("journal", "club", "invite"):
        at = publication.hero_boundary(blocks, at)
    if hero and at > 2:
        blocks.insert(at - 1, blocks.pop(1))
    section = 0
    for i, b in enumerate(blocks, 1):
        if b["type"] == "section":
            section += 1
        if "section" in b:
            b["section"] = section
        b["id"] = f"b{i:02}"


def add_pictures(plan, art, insertions):
    """Place user-selected files after unique text anchors. Never take paths from model prose."""
    pictures = {"hero": art} if art else {}
    slots = {}
    for i, insertion in enumerate(insertions or (), start=1):
        anchor = insertion["after"].strip()
        alt = insertion["alt"].strip()
        if not anchor or not alt:
            raise ValueError("请给每张图指定相邻段落和图片说明")
        matches = [
            idx for idx, block in enumerate(plan["blocks"])
            if block["type"] in ("section", "subheading", "paragraph", "quote", "fact", "bullet")
            and plain(block).strip() == anchor
        ]
        if len(matches) != 1:
            raise ValueError("配图位置不存在或匹配多次，请重新选段落")
        key = f"inline{i:02}"
        pictures[key] = load_art(insertion["path"])
        caption = insertion.get("caption", "").strip()
        if caption and (re.search(r"[\r\n<>]|\*\*|\]\(", caption) or len(caption)>120):
            raise ValueError("请使用不超过 120 字的纯文本图注")
        slots.setdefault(matches[0], []).append((dict(type="image", asset=key, alt=alt), caption))
    if not slots:
        return pictures
    pieces = []
    for idx, block in enumerate(plan["blocks"]):
        pieces.append(block)
        for b, caption in slots.get(idx, []):
            url = pictures[b["asset"]]
            mime, encoded = url.split(",", 1)
            ext = "png" if mime.startswith("data:image/png") else "jpg"
            binary = base64.b64decode(encoded, validate=True)
            plan["assets"][b["asset"]] = dict(
                path=f"素材/正文图-{b['asset'][6:]}.{ext}",
                bytes=len(binary), mime=mime[5:].split(";")[0],
                sha256=hashlib.sha256(binary).hexdigest(),
            )
            pieces.append(b)
            if caption:
                pieces.append(dict(type="caption", runs=tokens(caption)))
    for i, block in enumerate(pieces, 1):
        block["id"] = f"b{i:02}"
    plan["blocks"] = pieces
    return pictures


def build(facts, copy, md, theme=None, art=None):
    result = check(facts, copy)
    if result["errors"]:
        raise ValueError("；".join(result["errors"]))
    if theme is not None and not isinstance(theme, dict):
        raise ValueError("主题须为对象")
    theme = theme or {}
    colors = {
        k: theme.get(k, v)
        for k, v in {"ink": "#004457", "accent": "#BD3516", "paper": "#FFF1D0"}.items()
    }
    if any(
        not isinstance(v, str) or not re.fullmatch(r"#[a-fA-F0-9]{6}", v) for v in colors.values()
    ):
        raise ValueError("请为版面设置六位十六进制颜色")
    divider = theme.get("divider", "line")
    if divider not in ("line", "ginkgo"):
        raise ValueError("分隔符应为 line 或 ginkgo")
    main, sep, tail = md.strip().rpartition("\n\n---\n\n")
    if not sep or not main.startswith("# "):
        raise ValueError("缺少标题或独立尾标")
    short = facts.get("display_title") or re.split("[丨|｜]", copy["title"], 1)[-1].strip()
    if not short:
        short = copy["title"]
    plan = dict(
        schema="sqtp.layout.v1",
        event_id=facts["event_id"],
        account=facts["account"],
        mode=facts["mode"],
        demo=bool(facts.get("demo")),
        title=copy["title"],
        summary=copy["summary"],
        layout=choose_layout(theme.get("layout", "classic"), facts),
        palette=colors,
        typography=dict(
            font="default",
            size=15,
            spacing=2,
            line_height=1.6,
            margin=10,
            paragraph_gap=8,
            footer=dict(size=12, spacing=1, line_height=1.6, color="#A0A0A0", align="left"),
        ),
        divider=divider,
        assets={},
        blocks=[],
    )

    if plan["layout"] in PROFILES:
        _, size, leading, tracking, credit, align, color = PROFILES[plan["layout"]]
        plan["typography"].update(size=size, line_height=leading, spacing=tracking)
        plan["typography"]["footer"].update(
            size=credit, align=align, color=color, line_height=leading, spacing=min(2, tracking)
        )

    def add(kind, s="", **kw):
        row = dict(id=f"b{len(plan['blocks']) + 1:02}", type=kind, **kw)
        if s:
            row["runs"] = tokens(s)
        plan["blocks"].append(row)

    add("title", short)
    if art:
        data = base64.b64decode(art.split(",")[1], validate=True)
        mime = art[5:].split(";")[0]
        plan["assets"]["hero"] = dict(
            sha256=hashlib.sha256(data).hexdigest(),
            mime=mime,
            bytes=len(data),
            path="素材/主视觉." + ("png" if mime == "image/png" else "jpg"),
        )
        original=scene_art.BY_HASH.get(plan["assets"]["hero"]["sha256"])
        graphic=club_prints.BY_HASH.get(plan["assets"]["hero"]["sha256"])
        alt=(scene_art.ART[original]["alt"] if original else club_prints.PRINTS[graphic]["alt"]
             if graphic else facts["name"] + "主题插画")
        add("image", asset="hero", alt=alt)
    entries = {
        facts[k]: label
        for k, label in [("date", "时间"), ("place", "地点"), ("signup", "报名"), *editorial.EXTRA.items()]
        if facts.get(k) and not editorial.filing_note(facts,k) and (k in ("date", "place") or
                             (facts["mode"] == "预告" and (k == "signup" or facts[k] in facts.get("required", []))))
    }
    count = 0
    for line in main.split("\n")[1:]:
        line = line.strip()
        if not line:
            continue
        if re.match(r"^(?:\|.*\||:?-{2,}:?\s*\||#{4,}\s|#\s|~~~)", line) or re.search(
            r"\[.+?\]\(", line
        ):
            raise ValueError(
                "请改用自然段、二三级标题、引用、加粗或列表，不要使用表格、嵌套主标题或链接标记"
            )
        if line == "---":
            add("rule")
        elif m := re.fullmatch(r"(##|###)\s+(.+)", line):
            if m[1] == "##":
                count += 1
            add("section" if m[1] == "##" else "subheading", m[2], section=count)
        elif line.startswith("> "):
            add("quote", line[2:])
        elif line.startswith(("- ", "* ")):
            add("bullet", line[2:])
        else:
            bare = line.replace("**", "")
            value = next(
                (
                    v
                    for v, label in entries.items()
                    if bare == v or re.sub(r"^" + label + r"[：:\s]+", "", bare) == v
                ),
                None,
            )
            if line=="**活动**　"+facts["name"]:
                add("fact",facts["name"],label="活动")
            elif facts.get("signup") and line=="**参与**　"+facts["signup"]:
                add("fact",facts["signup"],label="参与")
            elif value=="报名方式待确认" and facts.get("omit_blank_credits"):
                add("paragraph",value)
            elif value:
                add("fact", value, label=entries[value])
            else:
                add("paragraph", line)
    if plan["blocks"][-1]["type"] != "rule":
        add("rule")
    for row in tail.splitlines():
        if facts.get("omit_blank_credits") and not (theme.get("reader") or plan["layout"] in publication.EDITIONS) and re.fullmatch(r"(?:文案|排版|摄影|审核|责任编辑)丨待填", row.strip()):
            continue
        if row.strip():
            add("credit", row.strip())
    content = "\n".join(plain(b) for b in plan["blocks"] if b["type"] not in ("credit", "title"))
    for target in [facts["name"], *entries, *facts.get("required", [])]:
        if target not in content:
            raise ValueError("排版后未能逐字保留已确认内容「" + target + "」")
    if theme.get("emphasis"):
        # The supervised sequence is already validated. Avoid a second move of
        # the registration section when using the older invite/brief layouts.
        wanted = {"时地": "时间", "到场": "报名"}.get(theme["emphasis"])
        for b in plan["blocks"]:
            if b["type"] == "fact" and (b["label"] == wanted or (wanted=="报名" and b["label"]=="参与")):
                for run in b["runs"]:
                    run["bold"] = True
        plan["frontloaded"] = any(r["type"]=="fact" and r["label"]=="时间" for r in plan["blocks"][:9])
        first = plan["blocks"][0]
        if (first["type"] == "title" and len(first["runs"]) == 1
                and title_lines(plain(first)) != plain(first)):
            first["role"] = "split-title"
        if plan["layout"] in ("invite", "journal", "club", "campus"):
            for b in plan["blocks"]:
                if b["type"] == "paragraph" and len(b["runs"]) == 1 and 16 <= len(plain(b)) <= 36:
                    b["role"] = "balanced"
    else:
        arrange(plan, signup=bool(facts.get("signup")) and not editorial.filing_note(facts,"signup"),
                event_name=facts["name"])
    if plan["layout"] == "story":
        plan["typography"].update(line_height=1.95, paragraph_gap=15, spacing=1)
        plan["typography"]["footer"].update(align="center", color="#496279")
        # Semantic alignment survives inserting a photo or changing the ornament set.
        opening = 0
        main_text = True
        for block in plan["blocks"]:
            if block["type"] == "section":
                main_text = False
            if theme.get("emphasis") and block["type"] == "quote":
                block["role"] = "scene"
            if block["type"] != "paragraph":
                continue
            if theme.get("emphasis") and re.search("不点名|自愿发言|可以只听|不强制发言", plain(block)):
                block["role"] = "sharing"
            elif plain(block) in (editorial.ARCHIVE, facts["name"]):
                block["role"] = "notice"
            elif main_text and opening < 2:
                opening += 1
                block["role"] = "intro"
            elif main_text and all(r["bold"] for r in block["runs"]):
                block["role"] = "finale"
            elif main_text and len(block["runs"]) == 1:
                block["role"] = "scene"
            elif not main_text and re.search("可以不分享|自愿发言|自愿分享|不强制发言", plain(block)):
                block["role"] = "sharing"
    if plan["layout"] in publication.EDITIONS or theme.get("reader") is not None:
        publication.prepare(plan, facts, theme.get("reader", "club"))
    if art and (scene_art.VARIANTS.get(original,{}).get("medium")=="photo" or theme.get("generatedPhoto")):
        # Add only after positioning the hero, including letter-style lead-ins.
        blocks=plan["blocks"]
        at=next(i for i,b in enumerate(blocks) if b.get("asset")=="hero")
        blocks.insert(at+1,dict(type="caption",runs=tokens(scene_art.PHOTO_NOTE),reading="generated"))
        for i,b in enumerate(blocks,1):
            b["id"]=f"b{i:02}"
    return plan


def markdown(plan):
    out = []
    credits = []
    for b in plan["blocks"]:
        t = b["type"]
        text = "".join(
            ("**" + r["text"] + "**" if r["bold"] else r["text"]) for r in b.get("runs", [])
        )
        if t == "title" and b.get("reading") != "metadata":
            out.append("# **" + plain(b) + "**")
        if t == "section":
            out.append("## **" + plain(b) + "**")
        if t == "subheading":
            out.append("### **" + plain(b) + "**")
        if t == "paragraph":
            out.append(text)
        if t == "caption":
            out.append(plain(b))
        if t == "fact":
            out.append("**" + b["label"] + "**　" + text)
        if t == "quote":
            out.append("> " + text)
        if t == "bullet":
            out.append("- " + text)
        if t == "rule":
            out.append("---")
        if t == "credit":
            credits.append(text)
    out.append("  \n".join(credits))
    return "\n\n".join(out) + "\n"


def room_parts(text):
    """Keep a room number with its unit. Separate the institution before the building."""
    room=r"[A-Za-z]?[0-9]{2,4}[A-Za-z]?[ ]?(?:室|教室|报告厅|会议室|活动室|排练室|多功能厅)"
    numbered=re.fullmatch(
        r"([\u4e00-\u9fffA-Za-z· ]{2,8}?(?:大学|学院|学校|校区))"
        r"([\u4e00-\u9fffA-Za-z0-9· ]{1,7}(?:中心|楼|馆|厅|堂|院|区|坊|室)[ ]?"+room+r")",text)
    if numbered and len(numbered[2])<=15:
        return numbered.groups()
    numbered=re.fullmatch(r"([\u4e00-\u9fffA-Za-z0-9· ]{3,10}(?:中心|大学|楼|馆|厅|堂|院|区|坊)[ ]?)("+room+r")",text)
    if numbered:
        return numbered.groups()
    # A named room (e.g. 305 创作活动室) can follow a floor number.
    named = re.fullmatch(
        r"([\u4e00-\u9fffA-Za-z0-9· ]{2,10}?(?:中心|大楼|教学楼|校区|会堂|馆|楼|厅))"
        r"((?:地[下上])?[一二三四五六七八九十0-9]{1,3}[楼层] *[A-Za-z]?\d{2,4}[A-Za-z]? *"
        r"[\u4e00-\u9fff]{1,6}(?:厅|馆|室))",text)
    if named and len(named[2])<=15:
        return named.groups()
    match = re.fullmatch(
        r"([\u4e00-\u9fffA-Za-z0-9· ]{4,13}(?:中心|大楼|教学楼|校区|会堂|馆|楼|厅))"
        r"((?:地[下上])?[一二三四五六七八九十0-9]{1,3}[楼层][\u4e00-\u9fffA-Za-z0-9· ]{1,7})",text)
    return match.groups() if match else ()


def phrase_pause(text):
    """Two complete Chinese phrases, only when punctuation leaves no good boundary.

    Keep numbers with their units and a verb with its object. A short first
    line must not consist solely of a timestamp, a marker or a modal verb.
    """
    if not re.fullmatch(r"[\u4e00-\u9fff，]{15,24}[。！？]",text):
        return text
    if re.search("报名|公众号|微信号|二维码|电话|网址|老师说|片名|活动名称|图源|署名|联系人",text):
        return text
    # Anchor the break in syntax. A suffix like “中” is not itself enough.
    seams=(
        r"(?:同学们?|队员们?|学生|社员们?|老师|志愿者|参与者|观众|讲解员|演员|选手)(?=轮流|依次|分别|分组|各自|一同|共同|一起|把|将现场|在现场|可到|无需|需要|会在|演示|示范|带一|带来|介绍|选择|讲述|比较|展示|回到|参加|到场|进入|观看|可以)",
        r"在[\u4e00-\u9fff]{2,8}?(?:中央|中间|一侧|现场|两侧|旁边|面前|门口|台上|台下|馆内|教室里|背面|正面|中央区|上|中|里|边|旁|前|下|内|外)"
        r"(?=把|将|试飞|放飞|挑一|选一|选出|标出|完成|拍摄|拍下|辨认|记录|画出|写下|展示|演示|朗读|比较|观察|演奏|练习|交换|寻找|找了|找到|重现|动手|轮流|拼出|拼成|听到|看到|收集)",
        r"(?:拍下|录下|听|听完|看|看完|读|读完|播|播放|找出|选出|画下|写下|放映|标出)了(?=第[一二三四五六七八九十]|最后|最初|上半场|下半场|前两|上一次|上一场|当天|昨天|两位|两人)",
        r"(?:大家|我们|观众|同学们|志愿者们)(?=也没|没能|仍然|始终|只听|只看|先听|轮流|分成|第一次|决定|最后|只用|一起|重新)",
        r"(?=分别用|不接受|不得|不能|不可以|无需|可以只|也能|不要|不必|由(?:现场|队长|社长|老师|志愿者|工作人员)|都[能可有]|请勿|须经|将在|将通过|有机会|需要在|会在|只可以|自行决定|没来得及|因时间|如何用)",
        r"(?=贴在|贴到|盖在|盖到|放在|放到|写到|印到|寄到|移至|改为|调整为|转到|送到|交给|贴回|带回|画在|写在|做成|装进|决定要不要)",
        r"(?:演示|示范|讲解|教大家|介绍|展示|告诉你)(?=如何|怎样|怎么|哪一种|哪些|为什么)",
        r"(?:大家|现场|一起|分组)(?:讨论|决定|比较|投票|评选)(?=哪|谁|是否|如何|要不要|能否)",
        r"(?:组|小队|社团|同学|社员|老师|队员|社员们)(?:负责|将负责|会负责|将带来|会带来|将介绍|带来|会展示|将演示|先演示)(?=[\u4e00-\u9fff])",
        r"(?:课后|现场|事后|当日|当天|上午|下午|当晚|本周|活动后|活动前|结束后|到场后|之后|开始前|活动期间)(?=通过|将|会|由|再|可|在|发|通知|进行|到|为)",
        r"(?:途中|路上|期间|中途|过程中|沿途|回去时|时候)(?=听到|看到|遇到|拍到|拍下|录下|录到|写下|发现|经过|采集|留下)",
        r"(?=能放在|可以分辨|可以看到|可以听到|每位同学|一件能|两件能|一件可以)",
    )
    choices=[]
    for rank,pattern in enumerate(seams):
        for m in re.finditer(pattern,text):
            n=m.end()
            if any(a.start()<n<a.end() for a in re.finditer(
                    r"([能可愿想行来去要会该应敢看做给是])不\1|有没有|能否|需不需要|"
                    r"是否可以|不得不|未必|要是|不得已|不仅|可以不|可不可以|也不能|说不定|拿不准|差不多|不接受|无须|确认后",text)):
                continue
            # Certain role prefixes have only five characters. Reject a
            # dangling particle or a split inside a negation or quotation.
            if (5<=n<=14 and 6<=len(text)-n<=14 and text[n] not in "，。！？的"
                    and not re.search(r"(?:不|别|只|已|可|未|能|的|和|或|没|没有|也|更|禁止|无法|不可|不会|不要)$",text[:n])):
                choices.append((abs(2*n-len(text))+rank+(n==5)*3,n))
    if not choices:
        return text
    n=min(choices)[1]
    return text[:n]+"\n"+text[n:]


def join_steps(text):
    """Short signup line followed by an explicit, separate entry condition."""
    # With the three-character label, longer forms already fill two or
    # three natural lines. Don't force a third line on a balanced paragraph.
    if not (13<=len(text)<=35 and re.fullmatch(r"[\u4e00-\u9fff，；。]+",text)):
        return text
    if len(text)>22:
        menu=re.fullmatch(r"((?:在|到|通过)[\u4e00-\u9fff]{2,7}(?:栏目|菜单|页面|入口|报名页|收件页))"
                          r"((?:登记|填写|提交|递交|预约|上传)[\u4e00-\u9fff]{3,9}[，；。])"
                          r"((?:审核后|通过后|确认后|报名后|提交后|录取后|届时)[\u4e00-\u9fff]{3,9}。)",text)
        if menu and all(5<=len(t)<=13 for t in menu.groups()) and len(menu[1])<=11:
            return "\n".join(menu.groups())
        return text
    pair=re.fullmatch(
        r"((?:在|到|通过)[\u4e00-\u9fff]{2,7}(?:平台|网站|主页|系统|收件页|作品库|小程序|窗口))"
        r"((?:上传|发送|递交|预约|递送|登记|领取)[\u4e00-\u9fff]{4,11}。)",text)
    if pair and 15<=len(text) and len(pair[1])<=11:
        return "\n".join(pair.groups())
    pair=re.fullmatch(
        r"((?:在|到|通过)[\u4e00-\u9fff]{1,7}(?:主页|页面|网站|平台|小程序|公众号|群内|窗口|前台|服务台))"
        r"((?:填写|提交|递交|完成|发送|登记|预约)[\u4e00-\u9fff]{2,9}[，。；])"
        r"((?:凭|请凭|收到|入选后|确认后|等候|按预约|凭预约)[\u4e00-\u9fff]{3,11}。)",text)
    if pair:
        channel,step,condition=pair.groups()
        if len(channel+step)<=12:
            return channel+step+"\n"+condition
        if len(channel)>=5 and len(step)>=5:
            return "\n".join((channel,step,condition))
    # An archived announcement may name a method without including a live
    # link. Keep the recipient/channel and any qualification on one line.
    method=re.fullmatch(
        r"((?:按)?原(?:通知|方案|策划|公告)(?:由[\u4e00-\u9fff]{2,5}?|提供|附有|列有))"
        r"((?:向|从|到|通过|链接|二维码|报名表|公众号)[\u4e00-\u9fff]{4,12}。)",text)
    if method and len(method[1])<=11:
        return "\n".join(method.groups())
    # A single punctuation boundary may already balance the complete
    # clauses, with space reserved for the separate label on the first line.
    clauses=re.fullmatch(r"([^，。；]{4,11}[，。；])([^，。；]{4,13}。)",text)
    if clauses:
        return "\n".join(clauses.groups())
    return text


def narrow_lines(text):
    """For remaining short overhangs, use a natural phrase boundary.

    A small display fits about 15 ideographs. Restrict the fallback to
    unquoted Han text. Do not split an option, condition or link to make
    the scores look better. Longer passages wrap in the reader normally.
    """
    if not re.fullmatch(r"[\u4e00-\u9fff，。！？、；]{15,43}[。！？]",text):
        return text
    if re.search(r"联系人|报名方式|学号|公众号|电话|保密",text):
        return text
    # Only force breaks when a last letter could sit on its own at a preset.
    if not any(len(text)%n in (0,1,2) for n in (15,18,19,21,22)):
        return text
    ends={m.end() for m in re.finditer(r"[。，！？；]|、(?=参加|体验|观看|参观|听取|学习|尝试)",text)}
    if len(text)>33:
        # Leave a two-line span to flow on the device. Between 26 and 29
        # ideographs it fits two lines at all five presets with room to spare.
        # One pause is enough. Never break inside a name, list or predicate.
        options=[]
        for cut in ends:
            if text[cut-1] not in "。，；！？":
                continue
            short,long=sorted((cut,len(text)-cut))
            if 7<=short<=15 and 26<=long<=29:
                options.append((text[cut-1]=="，",-short,cut))
        if not options:
            return text
        cut=min(options)[2]
        return text[:cut]+"\n"+text[cut:]
    # A long compound sentence may need one extra boundary before the
    # predicate. Use the same boundary only if it forms a complete phrase.
    for m in re.finditer(r"(?:参与|参加|完成|到场|报名)[\u4e00-\u9fff]{1,6}?(?=有机会(?:获得|参与|赢得))|"
                         r"(?=可以(?:参加|拼装|体验|参观|选用|看到|尝试|带上))",text):
        if not text[:m.end()].endswith(("不","也","都","才","还","是否","未","也不","也许","可能")):
            ends.add(m.end())
    best={0:(0,0,[])}
    for j in sorted(ends):
        for i,(n,cost,path) in list(best.items()):
            size=j-i
            if not (5<=size<=15 or (size==4 and i==0 and text[j:].startswith("有机会"))):
                continue
            value=(n+1,cost+size*size+(text[j-1] not in "。，！？；、")*36,path+[text[i:j]])
            if j not in best or value[:2]<best[j][:2]:
                best[j]=value
    result=best.get(len(text))
    return "\n".join(result[2]) if result and result[0]<=3 else text


def credit_lines(text):
    """Keep complete organisation names together in a long credit."""
    if not re.fullmatch(r"[\u4e00-\u9fff]{2,6}[丨｜][\u4e00-\u9fffA-Za-z0-9·、 ]{12,42}",text):
        return text
    def width(part):
        return sum(0.68 if a.isascii() else 1 for a in part)
    options=[(abs(width(text[:m.end()])-width(text[m.end():])),m.end())
             for m in re.finditer("、",text)
             if all(6<=width(s)<=15 for s in (text[:m.end()],text[m.end():]))]
    if not options or width(text)<=15:
        return text
    cut=min(options)[1]
    return text[:cut]+"\n"+text[cut:]


def paragraph_pause(text):
    """A single soft break for a Chinese passage with one clause too long for scene_lines.

    The five default import widths use 52 px of combined insets, a 15 px
    font and 2 px tracking. Only cut at existing clause boundaries, and
    require spare room for a one-character variation in line capacity.
    """
    if not re.fullmatch(r"[\u4e00-\u9fff，。！？；]{29,45}[。！？]", text):
        return text
    cols = [(w-52)//17 for w in (320,360,390,415,430)]
    # Count the last ideograph, not the punctuation following it.
    if not any((len(text)-1)%width in (0,1) for width in cols):
        return text
    def fits(length):
        # The last mark can hang, but a solitary lexical character cannot.
        return (7<=length<=min(cols) or max(cols)+3<=length<=2*min(cols)-1)
    choices = []
    for mark in re.finditer("，|。|！|？|；",text):
        i = mark.end()
        if fits(i) and fits(len(text)-i):
            choices.append((mark[0]=="，",abs(len(text)-2*i),i))
    if not choices:
        # Leave complete permissions attached to their condition. A pause
        # before 才 keeps both halves of 只有…才… in the same paragraph.
        scope=re.search(r"(?:^|[。！？])只有[^，。！？]{6,12}(?=才(?:能|可|会|允许)[^，。！？]{5,11}。$)",text)
        if (scope and 7<=len(text)-scope.end()<min(cols)
                and all((scope.end()-1)%w+1>=3 for w in cols)):
            return text[:scope.end()]+"\n"+text[scope.end():]
        # An indirect question followed by 由 names the deciding actor, even when
        # there is no comma. Never add or remove the actor, or move the final sentence.
        actor=re.fullmatch(r"([^，。！？]{2,6}哪[一二两三]?[^，。！？]{2,5})"
                           r"(由[^，。！？]{2,9}(?:决定|安排|选择|确认|指定)。)([^。！？]{6,13}。)",text)
        if actor and all(6<=len(t)<=14 for t in actor.groups()):
            return "\n".join(actor.groups())
        return text
    cut=min(choices)[-1]
    return text[:cut]+"\n"+text[cut:]


def reading_lines(block, text):
    """Insert only soft breaks. The source, metadata and Markdown stay verbatim."""
    if block.get("role") == "split-title":
        return title_lines(text)
    if block.get("role") == "balanced":
        return balance_short(text)
    if block.get("role") in ("intro", "finale"):
        return pause(text)
    if block.get("role") == "scene":
        return scene_lines(text)
    if block.get("role") == "sharing":
        return re.sub(r"(?<=。)(?=[^。]{4,})", "\n", text)
    if block["type"] == "fact":
        if block.get("label") == "时间" and len(text) >= 20:
            # Keep both ends of a date range intact.
            span=re.fullmatch(r"((?:20\d\d *年 *)?\d{1,2} *月 *\d{1,2} *日)( *至 *\d{1,2} *月 *\d{1,2} *日)",text)
            if span:
                return "\n".join(span.groups())
            # A weekday and the time fit together even on the narrowest preset.
            if re.search(r"[（(](?:星期|周)[一二三四五六日天][）)]\s*\d{1,2}[:：]\d\d", text):
                return re.sub(r"(?=[（(](?:星期|周)[一二三四五六日天][）)]\s*\d{1,2}[:：]\d\d)", "\n", text, count=1)
            return re.sub(r"(?<=[日号)）])(?=\d{1,2}[:：]\d\d)", "\n", text, count=1)
        if block.get("label") == "地点" and len(text) >= 13:
            return re.sub(r"(?<=校区)(?=[\u4e00-\u9fff].{3,})", "\n", text, count=1)
        if block.get("label") == "报名" and len(text) >= 36:
            # Keep a quoted account name intact. Split only when the following two
            # clauses fit at full mobile width, without dropping a single character.
            account = re.search(r'(?<=公众号)(“[^”\n]{3,16}”发布的)(推文中，通过[^，。；]{2,10}[，。；])', text)
            if account and all(sum(0.64 if c.isascii() else 1 for c in x)<=15.4 for x in account.groups()):
                text = text[:account.start()] + "\n" + account[1] + "\n" + text[account.start(2):]
            else:
                text = re.sub(r"(?<=[，。；])(?=通过)", "\n", text)
            return re.sub(r"(?<=[，。；])(?=名额|限额|报名成功|报名结果|入选)", "\n", text)
    if block.get("role") == "notice" and len(text) >= 16 and text.count("——") == 1:
        return text.replace("——", "\n——")
    return text


def scene_lines(text):
    """Balance complete clauses for a 268 px reading area. Never split inside a quotation."""
    if len(text) <= 15 or len(text) > 72:
        return text
    widths = [0]
    ends = [0]
    depth = 0
    for i, ch in enumerate(text, 1):
        widths.append(widths[-1] + (0.35 if ch == " " else 0.64 if ch.isascii() else 1))
        if ch in "“‘「『（《":
            depth += 1
        elif ch in "”’」』）》":
            depth = max(depth - 1, 0)
        if not depth and ch in "，。！？；":
            ends.append(i)
    if ends[-1] != len(text):
        ends.append(len(text))
    if widths[-1] <= 15.4:
        return text
    # Minimize line count first, then favour similar lengths and complete sentences.
    best = {0: (0, 0, [])}
    for j in ends[1:]:
        for i in ends:
            length = widths[j] - widths[i]
            if i not in best or not 5 <= length <= 15.4:
                continue
            count, cost, lines = best[i]
            score = (count + 1, cost + length**2 + 8 * (text[j-1] == "，"), [*lines, text[i:j]])
            if j not in best or score[:2] < best[j][:2]:
                best[j] = score
    return "\n".join(best[len(text)][2]) if len(text) in best else text


def title_lines(text):
    """Balance a two-part CJK heading at its existing separator on a 268 px screen."""
    if len(text) > 9:
        match = re.fullmatch(r"([一-鿿]{4,8}[·｜丨：])([一-鿿]{4,9})", text)
        if match:
            return "\n".join(match.groups())
    return text


def balance_short(text):
    """For short, single-run paragraphs, try punctuation first, then phrase boundaries."""
    if text.count("——") == 1:
        head, sub = text.split("——")
        if 5 <= len(head) <= 15 and 5 <= len(sub) <= 13:
            return head + "\n——" + sub
        return text
    split = scene_lines(text)
    if split != text or not 16 <= len(text) <= 26 or not re.fullmatch(r"[\u4e00-\u9fff，。？！]+", text):
        return split
    stops = re.finditer(r"(?<=[看听见去做试读写走画用学说路]过)|(?<=同学)(?=在|可|请|记得|只需)|"
                        r"(?=的时候|是什么|怎么才能|能不能|"
                        r"[放带夹贴送留写画装收搬印][进到在回给上]|一起去|也可以|就可以|要不要|会不会)", text)
    points = [m.start() for m in stops if 5 <= min(m.start(),len(text)-m.start())
              and max(m.start(),len(text)-m.start()) <= 15 and text[m.start()] not in "，。？！"]
    if not points:
        return text
    i = min(points, key=lambda n: abs(2*n-len(text)))
    return text[:i] + "\n" + text[i:]


def pause(text):
    """Break a short opening at a natural pause only when both halves are readable."""
    if len(text) <= 16:
        return text
    stops = [m.end() for m in re.finditer(r"[，。！？；][”」]?", text)
             if 6 <= min(m.end(), len(text)-m.end()) and max(m.end(), len(text)-m.end()) <= 17]
    if stops:
        at = min(stops, key=lambda i: abs(2*i-len(text)))
        return text[:at] + "\n" + text[at:]
    return text


def html_page(plan, art, divider_image=None, *, skeleton=False):
    """Local, self-contained reference. No script, tracker or external resource dependency."""
    if "reader" in plan:
        from .mobile import render
        return render(plan, art, skeleton=skeleton)
    c = plan["palette"]
    ink, rust, paper = c["ink"], c["accent"], c["paper"]
    ty = plan["typography"]
    foot = ty["footer"]
    journal = plan.get("layout") in ("journal", "invite", "story")
    brief = plan.get("layout") == "brief"
    profile = plan.get("layout")
    reader_attr = f' data-reader="{profile}"' if profile in PROFILES else ""
    if profile == "story":
        reader_attr += f' data-story style="--ink:{ink};--rust:{rust};--page:{paper}"'
    if plan.get("decoration"):
        reader_attr += ' data-illustrated'
    heading_style = ("text-align:center;font-weight:650;letter-spacing:2px" if journal
                     else "text-align:left;font-weight:700;letter-spacing:1px")
    base = f"font-size:{ty['size']}px;line-height:{ty['line_height']};letter-spacing:{ty['spacing']}px;text-align:justify;color:#3E3E3E;overflow-wrap:anywhere;"
    parts = []
    mode = {"预告": "活动预告", "回顾": "活动回顾", "通知": "通知"}[plan["mode"]]
    badge = "测试稿，请勿发布" if plan["demo"] else "待审核"
    parts.append(
        f'<section data-masthead style="display:flex;align-items:center;gap:4px 10px;flex-wrap:wrap;justify-content:space-between;font-size:12px;letter-spacing:1px;color:{ink};padding:5px 0 9px;border-bottom:2px solid {ink}"><b>{escape(plan["account"])}　/　{mode}</b><span style="color:{rust};white-space:nowrap">{badge}</span></section>'
    )
    blocks = plan["blocks"]
    lead = True
    before_section = True
    for i, b in enumerate(blocks):
        kind = b["type"]
        def inline(run):
            value = run["text"]
            if b.get("role") in ("balanced", "split-title") or (
                    profile == "story" and b.get("role") in ("intro","finale","notice","scene","sharing")):
                value = reading_lines(b, value)
            return escape(value).replace("\n", "<br>")
        text = "".join(
            f'<strong style="color:{ink}">{inline(r)}</strong>'
            if r["bold"]
            else inline(r)
            for r in b.get("runs", [])
        )
        attr = f'id="{b["id"]}" data-kind="{kind}"'
        if kind == "image" and b.get("asset") == "hero":
            attr += " data-hero"
        if kind == "section":
            before_section = False
        if kind == "paragraph" and before_section:
            if len(plain(b)) <= 36:
                attr += " data-short"
            if lead and len(plain(b)) > 26:
                attr += " data-lead"
                lead = False
        if profile == "story" and kind == "paragraph":
            if b.get("role") in ("notice", "intro", "finale"):
                attr += " data-" + b["role"]
        elif (plan.get("decoration") and before_section and kind == "paragraph"
              and (len(plain(b)) <= 28 or b.get("role") == "balanced")):
            attr += ' data-opening'
        if kind == "title":
            title_style = ("text-align:center;font-family:Songti SC,STSong,serif;font-weight:700"
                           if journal else "text-align:left")
            parts.append(
                f'<h1 {attr} style="margin:18px 0 14px;color:{ink};font-size:25px;{title_style};line-height:1.42;letter-spacing:1px;text-wrap:balance">{text}</h1>'
            )
        elif kind in ("image", "ornament"):
            src = "" if skeleton else (art[b["asset"]] if isinstance(art, dict) else art)
            margin = "20px 0 4px" if kind == "ornament" else "14px 0 20px"
            parts.append(
                f'<p {attr} style="margin:{margin};text-align:center"><img alt="{escape(b["alt"])}" src="{src}" style="max-width:100%;width:100%;height:auto;display:block;margin:0 auto"></p>'
            )
        elif kind == "caption":
            parts.append(f'<p {attr} style="text-align:center;margin:-7px 10px 18px;color:#888;font-size:12px;letter-spacing:1px">{text}</p>')
        elif kind == "section":
            n = b["section"]
            space = 4 if blocks[i - 1]["type"] == "ornament" else 23
            number = f'<span style="display:inline-block;border-bottom:2px solid {rust};color:{rust};font-size:15px;letter-spacing:1px;margin-right:12px;vertical-align:2px">{n:02}</span>'
            if journal:
                number = f'<span style="color:{rust};font:italic 18px Georgia,serif;margin-right:10px">{n:02}.</span>'
            if brief:
                number = f'<span style="display:inline-block;background:{ink};color:white;font:600 14px/24px Arial;padding:0 6px;margin-right:10px;vertical-align:2px">{n:02}</span>'
            if plan.get("decoration"):
                number = ""
                heading_style = "text-align:center;font-weight:600;letter-spacing:1px"
            parts.append(
                f'<h2 {attr} style="margin:{space}px 0 14px;line-height:1.5;color:{ink};font-size:19px;{heading_style}">{number}{text}</h2>'
            )
        elif kind == "subheading":
            parts.append(
                f'<h3 {attr} style="margin:14px 0 8px;font-size:16px;line-height:1.6;color:{ink}">{text}</h3>'
            )
        elif kind == "quote":
            quote_style = (f"text-align:center;font-family:Songti SC,STSong,serif;font-size:17px;line-height:1.85;border-block:1px solid {ink}55"
                           if journal else f"border-left:3px solid {rust};text-align:left")
            parts.append(
                f'<blockquote {attr} style="margin:14px 0;padding:12px 14px;{quote_style};background:{paper};color:{ink}">{text}</blockquote>'
            )
        elif kind == "fact":
            if blocks[i - 1]["type"] != "fact":
                parts.append(
                    f'<section data-info style="background:{paper};border-top:2px solid {ink};padding:8px 12px;margin:0 0 15px">'
                )
            line = f"border-bottom:1px solid {ink}30;" if blocks[i + 1]["type"] == "fact" else ""
            parts.append(
                f'<p {attr} style="margin:0;padding:8px 0;line-height:1.6;text-align:left;letter-spacing:1px;{line}"><b style="color:{rust};margin-right:12px">{b["label"]}</b>{text}</p>'
            )
            if blocks[i + 1]["type"] != "fact":
                parts.append("</section>")
        elif kind == "rule" and divider_image:
            data = "" if skeleton else base64.b64encode(divider_image).decode("ascii")
            parts.append(
                f'<section {attr} aria-hidden="true" style="margin:20px 0 12px"><img src="data:image/png;base64,{data}" alt="" style="width:100%;display:block;height:auto"></section>'
            )
        elif kind == "rule":
            parts.append(
                f'<section {attr} aria-hidden="true" style="margin:24px 0 15px;display:flex;align-items:center;height:5px"><span style="height:2px;background:{ink};flex:auto"></span><span style="height:5px;background:{rust};width:8%;margin:0 0 0 5px"></span></section>'
            )
        elif kind == "credit":
            parts.append(
                f'<p {attr} style="font-size:{foot["size"]}px;color:{foot["color"]};text-align:{foot["align"]};line-height:{foot["line_height"]};letter-spacing:{foot["spacing"]}px;margin:0 0 3px">{text}</p>'
            )
        else:
            bullet = "•　" if kind == "bullet" else ""
            intro = journal and i <= 3 and len(plain(b)) <= 70 and kind == "paragraph"
            intro_style = "text-align:center;line-height:1.9;letter-spacing:1px;" if intro else ""
            parts.append(
                f'<p {attr} style="{base}{intro_style}margin:0 0 {ty["paragraph_gap"]}px">{bullet}{text}</p>'
            )
    if skeleton:
        # Only the renderer builds this template. No HTML from Word or a saved project
        # is inserted. Images are bound in order to the DOCX blobs in the offline viewer.
        body = "\n".join(parts).replace(' src=""', '').replace(' src="data:image/png;base64,"', '')
        return f'<article{reader_attr} style="{base}">{body}</article>'
    return (
        '<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'; img-src data:\">"
        f"<title>{escape(plan['title'])}</title>"
        '<style>*{box-sizing:border-box}body{margin:0;background:#F2F1EE;font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}'
        "article{background:white;max-width:410px;margin:20px auto;padding:18px 10px 24px}@media(max-width:460px){article{max-width:none;margin:0 auto}}"
        "@media print{article{max-width:100%;margin:0}body{background:white}p,section{break-inside:avoid}h1,h2,h3{break-after:avoid}}</style>"
        f'<style>{READER_CSS}</style></head><body><article{reader_attr} style="{base}">' + "\n".join(parts) + "</article></body></html>\n"
    )


def export(folder, facts, copy, source, theme=None, art_path=None, *, insertions=(), notices=None):
    from .word import alternate_document, document, light_document, ornament

    art = load_art(art_path) if art_path else None
    plan = build(facts, copy, source, theme, art)
    pictures = add_pictures(plan, art, insertions)
    if "reader" in plan:
        profile = publication.resolve((theme or {}).get("reader", "club"))
        publication.add_ends(plan, pictures, profile)
        dump(folder / "投稿格式.json", profile)
        marks = section_art.bands(plan, facts, notices)
    else:
        marks = decoration.apply((theme or {}).get("decoration", "original"), facts, plan, ornament, notices)
    images = decoration.with_marks(pictures, marks)
    divider_image = marks.get("divider")
    for name, asset in plan["assets"].items():
        dest = folder / asset["path"]
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(marks[name] if name in marks else
                         base64.b64decode(images[name].split(",")[1], validate=True))
    dump(folder / "版式.json", plan)
    (folder / "秀米正文.md").write_text(markdown(plan), encoding="utf8")
    from .motion import enhance
    page = enhance(html_page(plan, images, divider_image), plan, images, (theme or {}).get("motion"))
    if (theme or {}).get('extras'):
        from .components import compose
        page = compose(page, plan, images, theme['extras'], theme)
    (folder / "图文预览.html").write_text(page, encoding="utf8")
    word = folder / ("秀米带图稿.docx" if pictures else "秀米文字稿.docx")
    document(plan, images, word, divider_image)
    if plan.get("decoration"):
        try:
            issue = alternate_document(plan, pictures, word)
        except Exception as exc:
            issue = f"分节对照稿生成失败，已保留原稿（{type(exc).__name__}）"
        if issue and notices is not None:
            notices.append(issue)
    try:
        light_document(plan, images, folder)
    except Exception as exc:
        # An optional image conversion must never discard a complete primary export.
        if notices is None:
            import warnings
            warnings.warn(f"轻量 Word 生成失败，已保留原稿（{type(exc).__name__}）", stacklevel=2)
        else:
            notices.append(f"轻量 Word 生成失败，已保留原稿（{type(exc).__name__}）")
    return plan
