"""Learn a reusable writing profile from examples selected by the local editor.

Only a small, validated table of counts crosses the drafting boundary. In
particular a saved profile is data, never prewritten instructions for a model.
"""
import re
from statistics import median

from . import style

SCHEMA = "sqtp.voice.v1"
MIN, MAX, MAX_CHARS = 3, 25, 60_000
_FEATURES = ("以短段为主", "使用第二人称", "含问句", "数字分节", "开头提问", "开头出现时间",
             "开头直接称呼读者", "正文列出时间地点", "结尾引导参与", "结尾致意", "首句提问", "首句点明时间")
_KEYS = {"schema", "mode", "count", "typical", "titles", "column", "exclamation", "hits"}
_NO_CARD = "写法文件无效，请使用本工具导出的统计文件。"
_HEADER = re.compile(r"^.{1,12}[丨|｜].{2,74}$")
_TITLE = re.compile(r"^(?:#\s+|(?:推文)?标题[：:]\s*)(.+)$")
_CREDIT = re.compile(r"^(?:供稿|文案|撰稿|文字|排版|编辑|图片|摄影|图文|审核|审校|责编|责任编辑|校对|来源|出品|初审|复审|终审|指导老师|作者|美编|策划|封面|文|图|校审)\s*[：:丨|｜/]\s*")
_DECOR = re.compile(r"^(?:[-_~#*·•—.…\s◇◆▷]+|图片(?:\s*\d+)?|点击上方.*关注.*|阅读原文|扫码关注.*|END|完)$", re.I)
_MODE_PREFIX = re.compile(r"^(?:活动)?(回顾|预告|通知)\s*[丨|｜:：]")
_TIME = re.compile(r"近日|昨天|昨日|今天|日前|[0-9一二三四五六七八九十]{1,2}\s*月|[0-9]{1,2}\s*(?:时|[:：]\s*[0-5][0-9])|星期[一二三四五六日天]|(?:本|下|这|上)?周[一二三四五六日天末]|今晚|明晚|明天")
_LEAD_PREF = re.compile(r"开头|开篇|起笔|起头|导语|第一段|首段|第一句|首句|开场|写起|从.{0,5}切入|先写|先说|先讲|放前面|时地在前|开门见山|不要.{0,5}问|不.{0,3}提问|陈述句|正式|公文|叙事|原样|照录|原句|原文|不改|不要调")
_LENGTH_PREF = re.compile(r"段落|每段|一段|分段|连写|段长|每句|短句|短段|长段|独立成段|字数|原样|照录|原句|原文|不改|不要调")


def _parse(text):
    """Separate an explicit title from prose, skipping bylines and image-only lines."""
    title, rows = "", []
    for row in text.splitlines():
        row = row.strip("\ufeff \t　")
        if not row:
            continue
        row = re.sub(r"!\[[^]\n]*\]\([^)\n]*\)", "", row)
        row = re.sub(r"\[([^]\n]*)\]\(https?://[^)\n]*\)", r"\1", row)
        row = re.sub(r"https?://\S+|<[^>\n]{1,512}>|\*\*|__", "", row).strip(" >\t")
        if not row or _DECOR.fullmatch(row) or _CREDIT.match(row) or (not rows and row in ("目录","返回目录","正文","跳至正文")):
            continue
        if not title and not rows:
            explicit = _TITLE.match(row)
            if explicit or _HEADER.fullmatch(row):
                title = (explicit[1] if explicit else row).strip()
                continue
        row = re.sub(r"^#{1,6}\s+", "", row)
        if style.key(row):
            rows.append(row)
    return title, rows


def _number(v, lo, hi):
    return type(v) is int and lo <= v <= hi


def validate(card, mode):
    if (type(card) is not dict or set(card) != _KEYS or card["schema"] != SCHEMA
            or card["mode"] not in style.MODES):
        raise ValueError(_NO_CARD)
    if card["mode"] != mode:
        raise ValueError("旧稿的稿件类型与当前稿件不一致，请重新选择。")
    n, titles, hits = card["count"], card["titles"], card["hits"]
    if (not _number(n, MIN, MAX) or not _number(titles, 0, n)
            or not _number(card["typical"], 1, MAX_CHARS)
            or not _number(card["column"], 0, titles) or not _number(card["exclamation"], 0, titles)
            or type(hits) is not dict or set(hits) != set(_FEATURES)
            or not all(_number(v, 0, n) for v in hits.values())
            or hits["首句提问"] + hits["首句点明时间"] > n
            or hits["首句提问"] > hits["含问句"]):
        raise ValueError(_NO_CARD)
    return card


def first_sentence(rows):
    """Chinese first sentences often span two lines on the phone.

    Join only explicit continuation marks. Never assume that a stand-alone
    slogan, heading or label belongs to the next (possibly unrelated) line.
    """
    first = rows[0]
    for tail in rows[1:4]:
        if (len(first)>88 or not first.endswith(("，",",","、")) or
                re.search(r"[。？！!?]",first) or
                re.match(r"^(?:时间|地点|对象|流程|活动安排|报名|注意事项|[0-9]+[.、])",tail)):
            break
        first+=tail
    return re.match(r"[^。！？?!\n]{0,90}[。！？?!]?", first)[0]


def learn(texts, mode, event=""):
    if mode not in style.MODES or not isinstance(event, str) or len(event)>500:
        raise ValueError("请先选择稿件类型，核对本次活动名称。")
    if type(texts) is not list or not MIN <= len(texts) <= MAX:
        raise ValueError(f"请选取同一公众号的 {MIN} 至 {MAX} 篇同类旧稿，每个文件一篇。")
    event = style.key(event.partition("——")[0])
    docs, titles, known = [], [], []
    skipped = dict(重复=0, 本次活动=0, 稿型不同=0, 正文过短=0)
    start_q, start_time = 0, 0
    for raw in texts:
        if type(raw) is not str or len(raw) > MAX_CHARS:
            raise ValueError("每篇旧稿请控制在 6 万字以内，每个文件只放一篇。")
        title, rows = _parse(raw)
        body = "\n".join(rows)
        flat = style.key(body)
        sign = _MODE_PREFIX.match(title)
        if sign and sign[1] != mode:
            skipped["稿型不同"] += 1
            continue
        if event and (event in style.key(title) or (len(event)>=5 and event in flat)):
            skipped["本次活动"] += 1
            continue
        if len(rows) < 3 or len(flat) < 40:
            skipped["正文过短"] += 1
            continue
        # Ignore changes in punctuation, line wraps and very small footer edits.
        grams = {flat[i:i+5] for i in range(len(flat)-4)}
        if any(len(grams & old) >= .86 * len(grams | old) for old in known):
            skipped["重复"] += 1
            continue
        known.append(grams)
        if title:
            titles.append(style.norm(title))
        docs.append(dict(category=mode, body=body, outline=style.outline(body)))
        first = first_sentence(rows)
        if first.endswith(("？","?")):
            start_q += 1
        elif _TIME.search(style.norm(first)):
            start_time += 1
    if len(docs) < MIN:
        raise ValueError(f"可用旧稿只有 {len(docs)} 篇，至少需要 {MIN} 篇。每篇请保留 3 段、40 字以上的正文。"
                         + "".join(f"{k} {v} 篇。" for k,v in skipped.items() if v))
    metrics = style.body_style(docs)[mode]
    hits = {k:metrics[k]["hits"] for k in _FEATURES[:-2]}
    hits.update(首句提问=start_q,首句点明时间=start_time)
    card = dict(schema=SCHEMA, mode=mode, count=len(docs), titles=len(titles),
                typical=round(median(d["outline"]["median"] for d in docs)),
                column=sum("|" in t for t in titles), exclamation=sum("!" in t for t in titles), hits=hits)
    return validate(card,mode), {k:v for k,v in skipped.items() if v}


def reference(card, mode, preference="", *, past=False):
    validate(card,mode)
    n, hits = card["count"], card["hits"]
    rates = {k:dict(n=n,hits=v,p=round((v+1)/(n+2),3)) for k,v in hits.items()}
    def strong(k):
        return hits[k]>=3 and rates[k]["p"]>=.6
    stats = dict(n_titles=card["titles"], column_prefix=card["column"], exclamation=card["exclamation"])
    # A question and a date can occur in the same 90-character window.
    # Infer priority only from the first sentence; don't issue conflicting advice.
    for tag in ("开头提问","开头出现时间"):
        rates.pop(tag)
    if past:
        rates.pop("结尾引导参与")
    if _LENGTH_PREF.search(preference):
        rates.pop("以短段为主")
    if re.search(r"人称|不用你|不要用你|避免.{0,4}你|原文|原句|正式|公文",preference):
        rates.pop("使用第二人称")
    tips = style.advice(stats, {mode:rates}, mode)
    first = ""
    if mode!="通知" and not _LEAD_PREF.search(preference):
        if strong("首句点明时间"):
            first = "时间"
            tips.insert(0, "让时间地点先出现，正文不重复固定字段。")
        elif mode=="预告" and not past and strong("首句提问"):
            first = "疑问"
            tips.insert(0, "有真实选择或示范时，可先问一个文中能回答的问题。")
    return dict(source="selected", eligible=n,matches=n,median=card["typical"],tips=tips,
                opening=first,short=("以短段为主" in rates and strong("以短段为主")))


def inspect(data):
    """HTTP analysis returns counts and trusted advice only, even for a saved file."""
    if not isinstance(data,dict) or set(data) not in (
            {"texts","mode"}, {"texts","mode","event"}, {"card","mode"}):
        raise ValueError("请选择旧稿或本工具导出的写法文件。")
    mode = data["mode"]
    if "card" in data:
        card = validate(data["card"],mode)
        skipped = {}
    else:
        card, skipped = learn(data["texts"],mode,data.get("event",""))
    return dict(card=card,ref=reference(card,mode),skipped=skipped)
