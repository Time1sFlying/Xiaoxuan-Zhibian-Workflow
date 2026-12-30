"""Per-destination formatting. Only validated values can affect rendering.

Account (the author), destination (a set of publication rules), and layout
(the reading order) travel independently. A profile is portable plain JSON.
"""
import base64
import hashlib
import math
import re
from io import BytesIO

from .corpus import dump

EDITIONS = {
    "feature": ("图文专刊", "先用一张主图交代场景。导语两句以内，一句画面，一句点题。用短小标题切换话题，每节先写一个动作。"),
    "letter": ("社团来信", "先写一句能单独读懂的观察、问候或具体问题，图后顺着说。少用编号，最后停在一件具体的小事上。"),
    "guide": ("到场指南", "在读者决定出门前讲清何时、何地、是否报名和限制。放在完整的活动信息节，随后用一问一答解释现场。"),
    "album": ("现场图录", "按地点、时间或作品串起现场。每张照片紧跟对应动作，图注补充画面外的事实。没有实拍就标明示意，不杜撰细节。"),
}

XIUMI_STYLES = {
    "post": "晴空来信", "leaf": "植物手记", "press": "撞色海报",
    "film": "放映票根", "orbit": "夜航星图",
    "brew": "咖啡小馆", "joint": "木作图纸", "track": "操场跑道",
}

# key, label, default, limits or allowed choices, group. Also drives both editors.
FIELDS = [
    ("size", "正文 px", 15, [12, 22, 1], "正文"),
    ("leading", "行距（倍）", 1.85, [1.2, 2.8, .05], "正文"),
    ("tracking", "字距 px", 1, [0, 4, .5], "正文"),
    ("inset", "左右边距 px", 10, [0, 36, 1], "正文"),
    ("gap", "段间距 px", 12, [0, 40, 1], "正文"),
    ("indent", "首行缩进（字）", 0, [0, 2, 1], "正文"),
    ("alignment", "对齐", "justify", {"justify":"两端对齐","left":"左对齐","center":"居中"}, "正文"),
    ("font", "字体", "default", {"default":"秀米默认","serif":"宋体风格","sans":"黑体风格"}, "正文"),
    ("color", "文字颜色", "#373943", "color", "正文"),
    ("heading", "小标题 px", 19, [14, 26, 1], "标题与图片"),
    ("caption", "图注 px", 12, [10, 18, 1], "标题与图片"),
    ("before", "图前空行", .5, [0, 2, .5], "标题与图片"),
    ("after", "图后空行", .5, [0, 2, .5], "标题与图片"),
    ("figureInset", "图片边距 px", 0, [0, 36, 1], "标题与图片"),
    ("titles", "节标题形式", "auto", {"auto":"跟随版式","text":"只用文字","art":"插画题签"}, "标题与图片"),
    ("xiumiStyle", "秀米排版稿", "auto", {"auto":"根据活动推荐", **XIUMI_STYLES, "off":"只出原稿"}, "标题与图片"),
    ("xiumiFrame", "活动信息框", "edges", {"edges":"上下框线，文字可改","off":"不加框线"}, "标题与图片"),
    ("creditSize", "尾标 px", 12, [10, 18, 1], "文末署名"),
    ("creditAlign", "对齐", "left", {"left":"左对齐","right":"右对齐","center":"居中"}, "文末署名"),
    ("creditLeading", "行距（倍）", 1.65, [1, 2.8, .05], "文末署名"),
    ("creditTracking", "字距 px", 1, [0, 4, .5], "文末署名"),
    ("creditInset", "边距 px", 10, [0, 36, 1], "文末署名"),
    ("creditColor", "尾标颜色", "#878990", "color", "文末署名"),
    ("orgLabel", "单位前缀", "plain", {"plain":"直接署名","org":"组织名称丨","host":"主办单位丨"}, "文末署名"),
    ("photoLabel", "图片署名", "摄影", {"摄影":"摄影丨","图片":"图片丨","配图":"配图丨"}, "文末署名"),
    ("missing", "空白署名", "auto", {"auto":"沿用原稿","show":"列出待填项","omit":"隐藏待填项"}, "文末署名"),
    ("requireEnds", "固定头尾图", "no", {"no":"按需插入","yes":"缺图时提醒"}, "交稿核对"),
    ("teacher", "责任编辑", "no", {"no":"常规署名","yes":"核对指导老师"}, "交稿核对"),
    ("cover", "封面要求", "none", {"none":"按需制作","pair":"横图和方图","both":"横图、方图及双拼"}, "交稿核对"),
    ("punctuation", "中文标点", "no", {"no":"按原稿","yes":"检查半角标点"}, "交稿核对"),
]
PRESETS = {
    "club": dict(name="社团日常", source="项目建议值，可按社团惯例保存为新格式。",
                 note="图片空行以一行正文的高度计。图注与图片保持在一起，首图前不空行。", fixed={}),
    "lantian": dict(name="蓝田学园", source="本组《推文注意事项.md》",
        note="纯文字左右各 10 px。图文之间上下空行按各一行实现，图居中，开启西文打断。正文行距、字距可调。尾标用中文丨，责任编辑填指导老师。",
        defaults=dict(before=1, after=1),
        fixed=dict(size=15, inset=10, font="default", creditSize=12,
                   creditColor="#A0A0A0", creditAlign="left", creditTracking=1, creditInset=10,
                   photoLabel="摄影", teacher="yes", cover="both")),
    "yunfeng": dict(name="云峰帮推 2025–2026", source="浙大云峰微讯 · 2025–2026 学年帮推投稿指南",
        url="https://mp.weixin.qq.com/s/7dm89MRTqyQBXHDSvsM1-A",
        note="指南允许为美观调整正文格式。避免过多空行和模板嵌套。尾标规定灰色，具体灰度、图前后距离及尾标边距为建议。需用秀米定稿，按当期通知核对。",
        fixed=dict(size=14, leading=2, tracking=2, inset=20, creditSize=12, creditAlign="right",
                   creditLeading=1.5, orgLabel="org", photoLabel="图片", teacher="yes",
                   requireEnds="yes", cover="pair", punctuation="yes"),
        defaults=dict(creditInset=20, creditColor="#888888", before=.5, after=.5, gap=8)),
}
END_IMAGES = {"headerImage": ("brandTop", "固定头图"), "footerImage": ("brandBottom", "固定尾图")}


def catalog():
    return dict(fields=FIELDS, presets=PRESETS, editions=EDITIONS)


def resolve(value):
    if isinstance(value, str):
        value = {"preset": value}
    if not isinstance(value, dict):
        raise ValueError("投稿格式应为配置对象或预设编号")
    preset = value.get("preset", "club")
    if not isinstance(preset, str) or preset not in PRESETS:
        raise ValueError("请选择已有投稿规范作为基础")
    spec = PRESETS[preset]
    name = value.get("name", spec["name"])
    if not isinstance(name, str) or not re.fullmatch(r"[^<>\\/\x00-\x1f]{1,40}", name.strip()):
        raise ValueError("格式名称须为 1 至 40 字的单行文字，不能含尖括号或斜线")
    if set(value) - ({"preset", "name", "reminders"} | END_IMAGES.keys() | {k for k, *_ in FIELDS}):
        raise ValueError("有无法识别的投稿格式字段，请重新导出")
    result = dict(preset=preset, name=name.strip())
    for key, label, default, limit, _ in FIELDS:
        v = value.get(key, spec["fixed"].get(key, spec.get("defaults", {}).get(key, default)))
        if isinstance(limit, list):
            lo, hi, step = limit
            valid = (type(v) in (int, float) and lo <= v <= hi
                     and math.isclose(round(v / step) * step, v, abs_tol=1e-8))
        elif limit == "color":
            valid = isinstance(v, str) and re.fullmatch("#[a-fA-F0-9]{6}", v)
            v = v.upper() if valid else v
        else:
            valid = isinstance(v, str) and v in limit
        if not valid:
            raise ValueError(f"请检查投稿格式中的「{label}」")
        result[key] = v
    notes = value.get("reminders","")
    if not isinstance(notes,str) or len(notes)>600 or len(notes.splitlines())>12 or re.search(r"[\x00-\x09\x0b-\x1f]",notes):
        raise ValueError("其他核对要求限 12 行、600 字，请按行填写")
    if notes.strip():
        result["reminders"] = "\n".join(row.strip() for row in notes.splitlines() if row.strip())
    for key in END_IMAGES:
        raw = value.get(key)
        if raw is not None and raw != "":
            if not isinstance(raw, str) or len(raw) > 2_800_000:
                raise ValueError("固定头图、尾图请各选 2 MB 以内的 PNG 或 JPG")
            check_image(raw)
            result[key] = raw
    return result


def check_image(encoded):
    from PIL import Image
    try:
        data = base64.b64decode(encoded, validate=True)
        with Image.open(BytesIO(data), formats=["JPEG", "PNG"]) as src:
            if (len(data) > 2_000_000 or src.width * src.height > 12_000_000 or
                    getattr(src, "is_animated", False)):
                raise ValueError()
            mime = Image.MIME[src.format]
            src.verify()
        return data, mime
    except (ValueError, SyntaxError, OSError, Image.DecompressionBombError, KeyError) as exc:
        raise ValueError("固定头尾图需要有效的静态 PNG / JPEG，每张不超过 2 MB 和 1200 万像素") from exc


def stripped(profile):
    return {k:v for k,v in profile.items() if k not in END_IMAGES}


def edition(layout):
    if layout in EDITIONS:
        return layout
    return {"brief":"guide", "invite":"guide", "journal":"letter", "story":"letter",
            "club":"letter", "field":"album"}.get(layout, "feature")


def guidance(layout, profile):
    """Give the writer a bounded recipe. Never pass names, image bytes or arbitrary inputs."""
    if not profile and layout not in EDITIONS:
        return ""
    p = resolve(profile if profile is not None else "club")
    title, recipe = EDITIONS[edition(layout)]
    punct = "正文使用中文全角标点，保留原始时间、网址和英文。" if p["punctuation"] == "yes" else ""
    return (f"手机编排「{title}」{recipe}正文 {p['size']}px，行距 {p['leading']} 倍，"
            f"左右各 {p['inset']}px。每段讲一件事，短节题尽量不超过 12 字。"
            "标题、摘要分别填写，不在开头重复标题。每节只突出能影响判断的一点。"
            f"{punct}不输出排版说明、空行占位或署名，不补造信息。")


def typography(p):
    return dict(font=p["font"], size=p["size"], spacing=p["tracking"], line_height=p["leading"],
                margin=p["inset"], paragraph_gap=p["gap"], heading=p["heading"], color=p["color"],
                image_before=p["before"], image_after=p["after"], image_margin=p["figureInset"],
                footer=dict(size=p["creditSize"], color=p["creditColor"], align=p["creditAlign"],
                            spacing=p["creditTracking"], line_height=p["creditLeading"], margin=p["creditInset"]))


def plain(block):
    return "".join(run["text"] for run in block.get("runs", ()))


def hero_boundary(rows, at):
    """Keep a short, bold reader question with the next paragraph when moving cover art."""
    if not 0 < at < len(rows):
        return at
    prompt, answer = rows[at-1], rows[at]
    if (prompt["type"] != "paragraph" or not plain(prompt).rstrip().endswith(("？", "?"))
            or not all(r.get("bold") for r in prompt["runs"])
            or answer["type"] not in ("paragraph", "quote")):
        return at
    # Long replies stay with their question after the cover rather than filling the first screen.
    return at + 1 if len(plain(answer)) <= 80 else at - 1


def prepare(plan, facts, profile):
    """Use the outer title field once. Keep all warnings, facts and signed names editable."""
    p = resolve(profile)
    plan.update(reader=stripped(p), typography=typography(p), edition=edition(plan["layout"]))
    rows = plan["blocks"]
    headline = rows.pop(0)
    headline["reading"] = "metadata"
    plan["display_title"] = plain(headline)
    credits = [b for b in rows if b["type"] == "credit"]
    # Keep the underlying roles for changing destinations in the live proof.
    # A hidden blank is still available when the next editor selects "列出待填项".
    plan["omitBlankCredits"] = bool(facts.get("omit_blank_credits"))
    plan["creditSlots"] = []
    hide = p["missing"] == "omit" or (p["missing"] == "auto" and plan["omitBlankCredits"])
    lead = {"plain":"", "org":"组织名称丨", "host":"主办单位丨"}[p["orgLabel"]]
    for b in credits:
        s = plain(b)
        label, bar, name = s.partition("丨")
        if not bar or label not in ("摄影", "文案", "排版", "审核", "责任编辑"):
            s = lead + s
        else:
            plan["creditSlots"].append(dict(label=label, name=name))
            if name == "待填" and (hide or (p["preset"] == "yunfeng" and label == "审核" and p["missing"] == "auto")):
                rows.remove(b)
                continue
            if label == "摄影":
                s = p["photoLabel"] + "丨" + name
        b["runs"] = [dict(text=s, bold=False)]
    opening = True
    leads = 0
    for b in rows:
        t = b["type"]
        s = plain(b)
        if t in ("section", "fact", "quote", "subheading", "bullet"):
            opening = False
        if t == "paragraph" and len(s) < 55 and re.search(r"往期活动|虚构活动|试排|测试稿|请勿发布|已取消|已截止|请勿据此", s):
            b["reading"] = "notice"
        elif t == "paragraph" and opening and leads < 2 and len(s) <= 64 and s != facts["name"]:
            b["reading"] = "lead"
            leads += 1
        elif t == "paragraph" and s == facts["name"]:
            b["reading"] = "subject"
        elif t == "paragraph":
            opening = False
    if plan.get("mode")=="通知" and plan["edition"]=="guide":
        # In a short notice, read the change and its exceptions before the
        # decorative image. Fixed header/footer assets are attached later.
        notice_first(rows)
    if plan["layout"] == "letter":
        # Move one independent greeting or one intact Q&A ahead of the hero.
        idx = next((i for i,b in enumerate(rows) if b.get("asset") == "hero"), None)
        if idx == 0:
            at = 1
            while at < len(rows) and rows[at].get("reading") == "notice":
                at += 1
            if at < len(rows) and rows[at].get("reading") == "lead" and len(plain(rows[at])) <= 32:
                boundary = hero_boundary(rows, at + 1)
                rows.insert(boundary - 1, rows.pop(0))
    rows.insert(0,headline)
    for i,b in enumerate(rows, 1):
        b["id"] = f"b{i:02}"


def notice_first(rows):
    """Move only a standalone opening hero, never a map with its own caption."""
    if not rows or rows[0].get("asset")!="hero":
        return
    stop=next((i for i,b in enumerate(rows) if b["type"] in ("rule","credit")),len(rows))
    before=rows[1:stop]
    places={b.get("label") for b in before if b["type"]=="fact"}
    if (not {"时间","地点"}<=places or any(b["type"] not in ("fact","paragraph","section","quote") for b in before)
            or before[-1]["type"]=="section" or sum(len(plain(b)) for b in before)>300):
        return
    rows.insert(stop-1,rows.pop(0))


def add_ends(plan, pictures, profile):
    for field, (key, label) in END_IMAGES.items():
        if not profile.get(field):
            continue
        data, mime = check_image(profile[field])
        ext = "jpg" if mime == "image/jpeg" else "png"
        pictures[key] = f"data:{mime};base64," + profile[field]
        plan["assets"][key] = dict(path=f"素材/{label}.{ext}", bytes=len(data), mime=mime,
                                  sha256=hashlib.sha256(data).hexdigest())
        row = dict(type="image", asset=key, alt=label, reading="brand")
        plan["blocks"].insert(1 if field == "headerImage" else len(plan["blocks"]), row)
    for i,b in enumerate(plan["blocks"], 1):
        b["id"] = f"b{i:02}"


def recover_profile(folder, plan):
    """Rebuild a complete portable profile from the verified plan and its fixed images."""
    profile = dict(plan["reader"])
    for field, (key, label) in END_IMAGES.items():
        if key not in plan["assets"]:
            continue
        asset = plan["assets"][key]
        ext = "jpg" if asset["mime"] == "image/jpeg" else "png"
        path = folder / "素材" / f"{label}.{ext}"
        if not path.is_file() or not path.resolve().is_relative_to(folder.resolve()):
            raise ValueError("原稿固定头尾图缺失，请重新选择")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != asset["sha256"]:
            raise ValueError("原稿固定头尾图已改变，请重新选择")
        profile[field] = base64.b64encode(data).decode("ascii")
    return resolve(profile)


def advice(plan):
    """Give one verifiable, actionable note about the current draft."""
    items = [r for r in plan["blocks"] if r.get("reading") not in ("metadata","brand","notice")]
    heading = [r for r in items if r["type"] == "section"]
    prose = [r for r in items if r["type"] == "paragraph"]
    long = next((r for r in prose if len(plain(r))>105), None)
    if long:
        return f"「{plain(long)[:10]}…」这一段有 {len(plain(long))} 字。可在动作或时间变化处拆成两段，保留完整报名条件。"
    if plan["edition"] == "guide":
        first = [r.get("label") for r in items[:7] if r["type"]=="fact"]
        if "时间" not in first or "地点" not in first:
            return "前七个内容块没有同时出现时间与地点。把两项连同报名限制放在同一个「活动信息」小节，再查看能否前移。"
        if plan.get("mode")=="通知":
            return "开头已列出时间和地点。请核对原安排和新安排有没有写反，例外情况和所需凭证有没有写全。"
        return "开头已列出时间和地点。下一步检查资格、截止和天气限制是否离报名入口太远。"
    if plan["edition"] == "album":
        inserts = [r for r in items if r.get("asset","").startswith("inline")]
        if not inserts:
            return "正文尚无配图。建议把第一组现场图放在写到具体动作的段落后。只有主视觉时也可试「图文专刊」。"
        if not any(r["type"]=="caption" for r in items):
            return "正文已有配图。建议在图注补上画面之外的信息，如地点或作品名。使用插画时写清是示意。"
        return "正文已经有图注。核对每张图对应的作品或活动环节，补齐作者与授权信息。"
    if plan["edition"] == "letter":
        if items and items[0].get("reading")=="lead":
            return "开头已经有独立导语。读完主图下第一句，再回看开头，检查两句能不能自然接上。"
        return "可以试着把开场压到 32 字以内，用一件具体的小事带出主图。保留试稿和截止提示。"
    bands = sum(bool(b.get("band")) for b in heading)
    if bands:
        return f"本稿有 {bands} 个插画小标题。建议保留题签之间的留白，避免每节再叠加装饰分隔图。"
    if not heading:
        return "这篇没有二级标题。篇幅较长时可按画面和参与方式分节，用「## 」开头。"
    return "小标题仍为可编辑文字。若需插画题签，可将小标题写成短问句，并把具体时间和报名条件留在正文。"


def inspect(folder, plan, facts):
    """Inform, never fabricate an approval, and never block a draft for missing inputs."""
    from PIL import Image
    p = plan["reader"]
    spec = PRESETS[p["preset"]]
    todo, manual, ok = [], [], []
    def record(condition, message, issue):
        (ok if condition else todo).append(message if condition else issue)
    record(bool(plan["title"].strip() and plan["summary"].strip()), "标题、摘要均已填写", "补齐标题和摘要")
    for field,(key,label) in END_IMAGES.items():
        if p["requireEnds"] == "yes" or key in plan["assets"]:
            record(key in plan["assets"], label+"已插入，需核对版本", "补"+label+"或确认例外说明")
    if p["cover"] != "none":
        for label,ratio in [("方封面",100),("横封面",235),("双图封面",335)][:3 if p["cover"]=="both" else 2]:
            try:
                with Image.open(folder / "海报与封面" / f"{label}.png") as im:
                    valid = im.width * 100 == im.height * ratio
                    im.verify()
            except (OSError, ValueError, SyntaxError):
                valid = False
            record(valid, f"{label}比例 {ratio / 100:g}∶1", f"核对{label}（{ratio / 100:g}∶1，未找到符合比例的 PNG）")
        manual.append("确认横、方两版的文字与主体完整，比例检查不能判断裁切是否自然。")
    missing = [plain(b).split("丨")[0] for b in plan["blocks"] if b["type"] == "credit" and plain(b).endswith("丨待填")]
    if missing:
        todo.append("补齐或删除空白署名「" + "、".join(missing) + "」")
    elif any(slot["name"]=="待填" for slot in plan.get("creditSlots",[])):
        manual.append("试读已隐藏空白署名。正式投稿前请核对署名，可在投稿格式中选择列出待填项。")
    if p["teacher"] == "yes":
        signed = (facts.get("credits") or {}).get("责任编辑","").strip()
        if not signed or re.search("待填|待定|待确认", signed):
            todo.append("补责任编辑署名，须由指导老师担任")
        manual.append("确认责任编辑确为指导老师并已审核，系统不推断身份。")
    if p["punctuation"] == "yes":
        text = "\n".join([plan["title"], plan["summary"]] + [plain(b) for b in plan["blocks"] if b["type"] != "credit"])
        text = re.sub(r"https?://[^\s，。；]+|[A-Za-z0-9_.+-]+@[\w.-]+|\d[:.]\d{1,2}", "", text)
        if re.search(r"(?<=[一-龥])[,.?!;:()]|[,.?!;:()](?=[一-龥])", text):
            todo.append("正文可能含半角标点，核对中文语境，保留网址、时间和英文。")
    for note in p.get("reminders","").splitlines():
        manual.append("自定义核对　"+note)
    if p["preset"] == "yunfeng":
        rgb = [int(p["creditColor"][i:i+2],16) for i in (1,3,5)]
        if max(rgb)-min(rgb)>12 or max(rgb) in (0,255):
            todo.append("云峰指南要求尾标为灰色，请核对当前色号。")
        manual.append("按 2025–2026 指南核对官方头尾图，避免模板嵌套。预约至少提前 3 天，备好指导老师审核截图，先核实新学年要求。")
    if p["preset"] == "lantian":
        if not p["before"] or not p["after"]:
            todo.append("蓝田要求文字和图片之间上下留白，当前有一侧设为零行。")
        manual.append("确认署名单位、中文丨、秀米默认字体、首行缩进与西文打断。电脑核对后再用手机试读。")
    if any(b.get("band") for b in plan["blocks"]):
        manual.append("主稿的插画小标题为图片，可在轻量稿或 Markdown 中修改文字。")
    manual.append("秀米中另填标题、摘要及封面。导入后核对正文、图片间距、尾标与平台默认样式。")
    changes = []
    for k,label,_,options,group in FIELDS:
        if k not in spec["fixed"] or spec["fixed"][k] == p[k]:
            continue
        def display(v):
            return options[v] if isinstance(options,dict) else str(v)
        changes.append(f"{group} · {label}　{display(spec['fixed'][k])} → {display(p[k])}")
    result = dict(profile=p["name"], source=spec["source"], url=spec.get("url",""),
                  overrides=changes, checked=ok, pending=todo, manual=manual, advice=advice(plan))
    dump(folder / "投稿核对.json", result)
    return result
