"""Conservative literal checks, deliberately separate from human sign-off."""

import re
import unicodedata
from datetime import date

from .style import MODES, key
from . import editorial

COPY_FIELDS = ("title", "summary", "body", "poster")
PATTERNS = {
    "日期": r"(?<!\d)(?:20\d{2}[年./-])?\d{1,2}(?:月|[./-])\d{1,2}(?:日|号)?(?!\d)",
    "时刻": r"(?<!\d)\d{1,2}(?::\d{2}|点(?:\d{1,2}分?)?|时(?:\d{1,2}分?)?)(?!\d)",
    "数量": r"(?:\d+(?:\.\d+)?|[零一二三四五六七八九十百千万两]+)(?:余|多)?\s*(?:名同学|名学生|位同学|人|位嘉宾|组|席|元|份|场|%|件|支队伍|张作品|名额|名(?!称))",
    "房间": r"(?<![A-Za-z0-9])[A-Za-z]?\d{2,5}\s*(?:室|教室|厅|楼|号楼)",
    "年份": r"(?<!\d)20\d{2}年",
    "链接": r"https?://[^\s，。；）]+",
    "电话": r"(?<!\d)1[3-9]\d{9}(?!\d)",
}
SIGNUP = r"(?:欢迎|立即|赶快|扫码|现场|抓紧|点击|线上|现在|前往|请|快来)报名|报名(?:方式|入口|链接|通道)|限时报名"
TAIL = r"^(文案|编辑|审核|摄影|排版|责任编辑)[丨|：:]"


def normalized(text):
    return unicodedata.normalize("NFKC", text).replace("**", "").replace("\r", "")


def signup_invitation(text, evidence):
    """A verified attendance statistic in a recap is not a fresh invitation."""
    if not re.search(SIGNUP,text):
        return False
    recorded={s.strip() for s in re.split(r"[。！？\n；;]",normalized(evidence)) if s.strip()}
    for clause in re.split(r"[。！？\n；;]",text):
        clause=clause.removeprefix('> ').strip()
        if not re.search(SIGNUP,clause):
            continue
        if (clause.strip() not in recorded or
                re.search(r"欢迎|立即|抓紧|尽快|赶快|现在|快来|请|开放|名额|报名(?:入口|方式|通道|链接)|预计|计划|届时|可以|无需",clause)):
            return True
        for match in re.finditer(SIGNUP,clause):
            # In a verified report “现场报名参赛” can describe how people
            # participated. Require an observed event, not just past dates.
            if (match[0] in ("现场报名","线上报名")
                    and re.search(r"(?:该|此|这个|这一)(?:项目|环节|组别|赛项)(?:采用|采取|通过)?$",clause[:match.start()])
                    and re.match(r"(?:参赛|参与|参加)[，,].{0,25}(?:参与了|参与进来|参加了|完成了|报了名|参加比赛的|参赛的选手)",clause[match.end():])):
                continue
            if (match[0] not in ("现场报名","线上报名") or not re.search(
                    r"(?:\d{1,5}|[一二三四五六七八九十百千万两]{1,6})(?:余|多)?"
                    r"(?:人|[位名](?:师生|同学|新生|读者|选手|学生|参与者))"
                    r"(?:积极|踊跃|通过|完成了?)?$",clause[:match.start()])):
                return True
    return False


def date_parts(value):
    parts = tuple(map(int, re.findall(r"\d+", value)))
    return parts if len(parts) == 3 else (None, *parts)


def explicit_count(text, value):
    # Check each occurrence so a casual introduction cannot hide a later limit.
    for match in re.finditer(PATTERNS["数量"], text):
        if re.sub(r"\s+", "", match.group()) != value:
            continue
        before = text[max(0, match.start()-18):match.start()]
        after = text[match.end():match.end()+8]
        if re.search(
            r"(?:共计?|合计|总计|仅(?:有|限|此|举办)?|只(?:有|办|举办)?|限|最多|至少|每[天日周月人组]|"
            r"加开|另有|安排|场次|数量|限领|领取|发放|赠送|获赠|奖励|提交|上交|携带|自备|购买|售出|剩余|提供)"
            r"[：:\s]*(?:举办|安排|有|办|为|可领|限领|发放|领取|赠送|提交|需带|可获)?\s*$", before
        ) or re.match(r"\s*(?:为限|起售|起购|以内|以上|以下|/人|/组)", after):
            return True
    return False


def validate(facts):
    if not isinstance(facts, dict):
        raise ValueError("活动资料须为对象")
    keys = ["account", "name", "date", "place", "detail", "mode", "event_id"]
    if facts.get("mode") == "预告":
        keys += ["signup"]
    missing = [k for k in keys if not isinstance(facts.get(k), str) or not facts[k].strip()]
    if missing:
        raise ValueError("缺少字段 " + ", ".join(missing))
    if facts["mode"] not in MODES:
        raise ValueError("类型应为预告、回顾或通知")
    for k in keys:
        if k != "detail" and re.search(r"[\r\n]", facts[k]):
            raise ValueError("须为单行 " + k)
        if facts.get("review_mode") != "draft" and re.search("待确认|待核实|待补充|待定", facts[k]):
            raise ValueError("请先核实 " + k)
    if facts.get("confirmed") is not True:
        raise ValueError("请先确认本次事实，不能直接采用未核实的整理结果")
    if "display_title" in facts and (
        not isinstance(facts["display_title"], str)
        or not facts["display_title"].strip()
        or re.search(r"[\r\n<>*#\[\]]", facts["display_title"])
    ):
        raise ValueError("正文短标题应为已确认的单行纯文本")
    for k in ["required", "departments"]:
        values = facts.get(k, [])
        if not isinstance(values, list) or any(
            not isinstance(v, str) or not v.strip() or re.search(r"[\r\n]", v) for v in values
        ):
            raise ValueError("应为非空字符串列表 " + k)
    if not isinstance(facts.get("credits", {}), dict) or any(
        not isinstance(v, str) or re.search(r"[\r\n]", v) for v in facts.get("credits", {}).values()
    ):
        raise ValueError("署名应为角色对应单行文本")
    if any(
        re.search(r"[<>]|\[[^\]]*\]\(|^\s*(?:#|>|[-*]\s)|\*\*", s)
        for s in [
            facts["account"],
            *facts.get("departments", []),
            *facts.get("credits", {}).values(),
        ]
    ):
        raise ValueError("账号、部门和署名请用纯文本")
    if facts.get("review_mode") != "draft":
        validate_date(facts)


def validate_date(facts):
    for year, month, day in re.findall(r"(?:(20\d\d)年)?(\d{1,2})月(\d{1,2})日", facts["date"]):
        date(int(year or 2000), int(month), int(day))
    for h, m in re.findall(r"(\d{1,2})[:：](\d{2})", facts["date"]):
        if int(h) > 23 or int(m) > 59:
            raise ValueError("时间无效")


def site_note(f):
    """Flag a missing transition. Never invent the route between venues."""
    place=f.get("place","")
    details=f.get("detail","")
    if (f.get("mode")=="预告" and re.search(r"教室|会议室|研讨室|楼.{0,8}(?:\d+|室)|中心.{0,5}\d+\s*室",place)
            and not re.search("集合|出发|看台|球场|操场|码头|田径场",place)
            and re.search(r"看台(?:上|只|仅|开放|东侧|西侧)|在(?:球场|操场|田径场|码头)(?:边|内|旁|外|集合)|不进入球场",details)
            and not re.search("从.{0,14}出发|集合后|随后前往|转场|移步|再到|线上|放映|视频|录像|直播|模拟|照片|图片|地图|回放",details)):
        return "地点栏写了室内地址，正文还提到室外场地或看台。请核实集合点、活动地点和转场安排。"
    return ""


def check(facts, copy, examples=()):
    validate(facts)
    errors = []
    warnings = []
    site=site_note(facts)
    if site:
        warnings.append(site)
    if facts.get("past_event"):
        warnings.append(editorial.PAST)
    if facts.get("credit_check"):
        warnings.append(editorial.DUAL)
    if facts.get("review_mode") == "draft":
        try:
            validate_date(facts)
        except ValueError:
            warnings.append("日期或时间可能无效，请核实："+facts["date"])
    if not isinstance(copy, dict):
        return {"errors": ["模型返回须为对象"], "warnings": []}
    for k in COPY_FIELDS:
        if not isinstance(copy.get(k), str) or not copy[k].strip():
            errors.append(k + " 缺失或为空")
    options = copy.get("title_options", [])
    if not isinstance(options, list) or any(
        not isinstance(t, str) or not t.strip() or "\n" in t for t in options
    ):
        errors.append("候选标题格式有误")
    if errors:
        return {"errors": errors, "warnings": warnings}
    if re.search("[\r\n]", copy["title"]):
        errors.append("标题必须单行")
    if any(re.search(r"[<>]|\[[^\]]*\]\(|\*\*|^\s*#|[\r\n]", t) for t in [copy["title"], *options]):
        errors.append("标题及备选须为单行纯文本")
    if re.search(
        r"^\s*\|.*\|\s*$|^\s*:?-{2,}:?\s*\||^\s*~{3}|^\s*(?:#{4,}|#)\s|\[[^\]]*\]\(",
        copy["body"],
        re.M,
    ):
        errors.append("秀米文件请用自然段和小标题，不使用表格、复杂标题或链接标记")
    if any(s.count("**") % 2 for s in copy["body"].splitlines()):
        errors.append("请在同一段内配对加粗标记")
    lines = copy["poster"].splitlines()
    if (
        len(lines) != 5
        or any(not line.strip() for line in lines)
        or lines[0] != facts["name"]
        or lines[2:4] != [facts["date"], facts["place"]]
    ):
        errors.append("海报需按活动名、短句、时间、地点、参与方式或说明分五行")
    elif facts["mode"] == "预告" and lines[4] != facts["signup"]:
        errors.append("预告海报末行应为已确认的报名方式")
    if len(copy["summary"]) > 120:
        warnings.append("摘要较长，建议压缩到 120 字以内")
    if re.search(
        r"^```|<\s*/?[a-zA-Z][^>]*>|!\[.*?\]\(|\]\(\s*(?:javascript|data|file):",
        copy["body"],
        re.M | re.I,
    ):
        errors.append("正文含代码、HTML 或未审核的外链图片")
    if re.search(TAIL, copy["body"], re.M):
        errors.append("请将署名放入尾标字段，正文不要重复")
    if re.search(r"^(?:审核意见|内部备注|模型提示|系统提示)[：:]", copy["body"], re.M):
        errors.append("正文夹带审稿信息")
    if len(set([copy["title"], *options])) < 3 or len(options) != 2:
        warnings.append("可再准备不同角度的备选标题")
    evidence = "\n".join(
        str(facts.get(k, ""))
        for k in [
            "name",
            "account",
            "date",
            "place",
            "detail",
            "signup",
            "deadline",
            "guest",
            "people",
            "required",
        ]
        if k != "signup" or facts["mode"] == "预告"
    )
    norm = normalized(evidence)
    required = [k for k in ("name","date","place")]
    if facts["mode"]=="预告":
        required.append("signup")
    sections = {
        "正文": copy["body"],
        "海报": copy["poster"],
        "标题摘要及备选": "\n".join(
            [copy["title"], copy["summary"], facts.get("display_title", ""), *options]
        ),
    }
    for source, raw in sections.items():
        text = normalized(raw)
        if source != "标题摘要及备选":
            values=[facts[k] for k in required if source!="正文" or not editorial.filing_note(facts,k)]
            for val in values + (facts.get("required", []) if source == "正文" else []):
                if normalized(val) not in text:
                    errors.append(f"{source}漏写或改动了已确认内容「{val}」")
        for label, pat in PATTERNS.items():

            def matches(s):
                return {re.sub(r"\s+", "", x) for x in re.findall(pat, s)}

            evidence_values = matches(norm)
            found = matches(text) - evidence_values
            for value in sorted(found):
                if label == "数量" and value in {"一场", "一件", "一份", "一组", "一张作品"} and not explicit_count(text, value):
                    continue
                if label == "日期":
                    year, month, day = date_parts(value)
                    if any((month, day) == (m, d) and (year is None or year == y)
                           for y, m, d in map(date_parts, evidence_values)):
                        continue
                if (
                    label == "日期"
                    and re.fullmatch(r"\d{1,2}-\d{1,2}", value)
                    and (":" + value in text or value + ":" in text)
                ):
                    continue
                if facts.get("review_mode") == "draft":
                    warnings.append(f"请核对{source}中的{label}「{value}」，已确认资料中未找到相同表述")
                else:
                    errors.append(f"{source}出现资料外{label}「{value}」")
        if facts["mode"] == "回顾" and signup_invitation(text,facts.get("detail","")):
            (warnings if facts.get("review_mode")=="draft" else errors).append(source + "回顾中出现报名邀请")
        if re.search(r"(嘉宾|教授|老师|书记|院长|主席|主任|导师|主讲人)", text):
            warnings.append(source + "需人工核实姓名及职务")
        if re.search(r"待定|待核实|待确认|XXX|待填", text):
            warnings.append(source + "有待确认内容")
        for quote in re.findall("“([^”]{6,})”", text):
            if quote not in norm:
                warnings.append(source + "需核实引语「" + quote + "」")
    for row in examples:
        old = key(row.get("body", ""))
        if not old:
            continue
        now = key(copy["body"])
        if any(
            now[i : i + 20] in old and now[i : i + 20] not in key(evidence)
            for i in range(len(now) - 19)
        ):
            warnings.append("疑似照搬往期正文，请复核样例 " + row["id"])
    if any(
        not facts.get("credits", {}).get(k, "").strip()
        for k in ("文案", "排版", "摄影", "审核", "责任编辑")
    ):
        warnings.append("尾标署名未齐，请交接时补齐")
    return {
        "errors": list(dict.fromkeys(errors)),
        "warnings": list(dict.fromkeys(warnings)),
        "state": "退回核对" if errors else "待人工审核",
        "manual": [
            "时间与地点的对应关系、人物和职务",
            "图片授权和肖像许可、封面双比例",
            "按本号规范核对秀米正文、图注和尾标，发布前用手机预览",
        ],
    }
