"""Conservative literal checks, deliberately separate from human sign-off."""

import re
import unicodedata
from datetime import date

from .style import MODES, key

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
        if re.search("待确认|待核实|待补充|待定", facts[k]):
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
    for year, month, day in re.findall(r"(?:(20\d\d)年)?(\d{1,2})月(\d{1,2})日", facts["date"]):
        date(int(year or 2000), int(month), int(day))
    for h, m in re.findall(r"(\d{1,2})[:：](\d{2})", facts["date"]):
        if int(h) > 23 or int(m) > 59:
            raise ValueError("时间无效")


def check(facts, copy, examples=()):
    validate(facts)
    errors = []
    warnings = []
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
    required = [facts[k] for k in ["name", "date", "place"]]
    if facts["mode"] == "预告":
        required += [facts["signup"]]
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
            for val in required + (facts.get("required", []) if source == "正文" else []):
                if normalized(val) not in text:
                    errors.append(f"{source}漏写或改动了已确认内容「{val}」")
        for label, pat in PATTERNS.items():

            def matches(s):
                return {re.sub(r"\s+", "", x) for x in re.findall(pat, s)}

            found = matches(text) - matches(norm)
            for value in sorted(found):
                if (
                    label == "日期"
                    and re.fullmatch(r"\d{1,2}-\d{1,2}", value)
                    and (":" + value in text or value + ":" in text)
                ):
                    continue
                errors.append(f"{source}出现资料外{label}「{value}」")
        if facts["mode"] == "回顾" and re.search(SIGNUP, text):
            errors.append(source + "回顾中出现报名邀请")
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
            "秀米正文 15、尾标 12、手机实机预览",
        ],
    }
