"""A reader's question and its answer, made from one complete public sentence.

Keep the named action, its performer and the next clause together. Only a few
unambiguous sentence shapes qualify. Unknown shapes are left to the article.
"""
import re
from . import editorial

# The actor and any instrument in front of 示范 must survive as a single unit.
_SHOW = re.compile(
    r"(?P<who>[\u4e00-\u9fff]{0,12}(?:学长|学姐|老师|导师|师傅|同学|讲解员|教练|队长|指导员|"
    r"志愿者|工作人员|社员|主持人|监督|助教|队员|摄影师|设计师|引导员))"
    r"(?P<how>(?:在现场|现场)?(?:会|将)?(?:用[\u4e00-\u9fff]{1,7})?)"
    r"(?P<verb>示范|演示)(?P<subject>[\u4e00-\u9fff]{0,5}?)(?P<question>如何|怎么|怎样)(?P<what>[\u4e00-\u9fff]{3,24})。")
_UNIT = r"一[本张种片件枚首句段条折部幅页朵款]"
_FLOW = re.compile(
    rf"(?P<who>每人|每组|自己|大家|你来)?从(?P<pool>[\u4e00-\u9fff]{{2,17}}(?:里|中))"
    rf"(?P<verb>挑|选)(?:出)?(?P<unit>{_UNIT})，(?P<after>[\u4e00-\u9fff]{{5,34}}。)")
_OWN = re.compile(
    rf"(?P<who>每人|每组|自己|大家|你来)?(?P<verb>挑|选)(?P<unit>{_UNIT})"
    rf"(?P<object>[\u4e00-\u9fff]{{2,10}})，(?P<after>[\u4e00-\u9fff]{{5,32}}。)")
_FOR = re.compile(
    rf"给自己的(?P<item>[\u4e00-\u9fff]{{1,7}})(?P<verb>挑|选)(?P<unit>{_UNIT})"
    rf"(?P<object>[\u4e00-\u9fff]{{1,7}})，(?P<after>[\u4e00-\u9fff]{{5,32}}。)")
_EXCLUDE = re.compile(
    r"条件|资格|只有|仅|只限|选手|参加资格|如果|若|不许|不必|不可|不参加|不允许|无须|必须|可选|"
    r"自愿|保密|禁止|可以不|或者|或是|否则|分别|同时|自备|提供者|中奖|收费|申请|登记|报名|"
    r"还没|不会|尚未|尚无|没能|不能|不做|不再|并非|无需|另需|未定|可能|计划|拟邀|预计|暂定|待定|取消|"
    r"届时|今日|本周|本月|明天|今晚|稍后|稍晚|以上|以下|连续|至多|至少|最多|最少|限量|仅剩|"
    r"班级|委托|岗位|主办|裁判|投票|上报|作业|考核|名单|推选|竞选|联系方式|工资|转发|私信|同意|一人一票")
_STYLE = re.compile(
    r"正式|公文|原句|原文|原样|不改写|第二人称|第三人称|不用你|避免.{0,4}你|[不无别勿禁].{0,7}问|"
    r"陈述句|少用问|不要用你|不要用「你」|保留.{0,4}表述|开头用|先写时间|先写地点|不要调整|不要改")


def statements_only(style):
    """A request for a statement in the title alone leaves the body free."""
    return any(re.search(r"(?:不用|不要|避免|禁止|别|不|勿|少用|无)(?:再|用|使用|出现|加|加入|写|连续|以|任何|设|反|疑|拿){0,4}"
                         r"(?:问句|问号|提问|发问|设问|反问)|(?:只用|全用|全是|改用|请用|只写|仅用|都用|使用|采用)?陈述句|只用陈述",clause)
               for clause in re.split(r"[，。；\n]",style)
               if not re.search(r"^(?:请|希望)?(?:主|副)?标题",clause.strip()) and
               not re.search(r"(?:别|不用|不要|不必)(?:只|再)?(?:写|用|写成|使用)?陈述句",clause))


def fixed_wording(style):
    return bool(re.search(r"保留原文|原句|原样|不改写|不改动|不要改|照录|不要调整", style))


def fixed_lead(style):
    # 「开头用原句」reserves the text, while the form's own placeholder
    # 「开头用一个问题引入」asks us to find a suitable, answerable question.
    request = re.sub(r"(^|[，。；！\n])\s*(?:请|希望|可以)?开头用(?:一个|一句|简短的|具体的|简短|具体){0,3}"
                     r"(?:问题|疑问句|问句|提问)(?:引入|开场|开头|起笔)?(?=[，。；！\s]|$)", r"\1", style)
    return fixed_wording(style) or bool(_STYLE.search(request))


def demonstration(line):
    """Return an intact demonstrator and the demonstrated action, never a hands-on invitation."""
    match = _SHOW.fullmatch(line)
    if not match or _EXCLUDE.search(line) or re.search(r'不|未|请|拟|暂无|撤销|改由|需|须|将由|希望|拒绝|禁止|仅|只|能否|没有|能不能|转述|告诉|不妨', match['who']):
        return None
    question = match["subject"] + match["question"] + match["what"] + "？"
    answer = match["who"] + match["how"] + match["verb"] + "。"
    if not (8 <= len(question) <= 30 and 6 <= len(answer) <= 24):
        return None
    return question,answer


def protected_demo(source):
    """Keep explicit roles as evidence when another writing provider generates a whole body."""
    for sentence in re.split(r"(?<=[。！？])|\n",source):
        row = sentence.strip()
        if (row and not editorial.INTERNAL.search(row) and not editorial.LIMIT.search(row)
                and demonstration(row)):
            yield row


def select_one(line):
    """Turn the object the reader may actually choose into a question."""
    if _EXCLUDE.search(line):
        return None
    match = _FLOW.fullmatch(line) or _OWN.fullmatch(line) or _FOR.fullmatch(line)
    if not match:
        return None
    parts = match.groupdict()
    obj = parts.get("object","")
    # A verb phrase after the quantifier or a named person is not a selectable object.
    if (re.search(r"来|去|要|并|再|给|接着|作为|送|带到|制作|设计|介绍|录制|来做|拍照|拍下|取回|"
                  r"写下|提交|参加|作出|准备|画出|换取|分享|选出|^(?:名|位)|人选|同学|志愿者|朋友|[着了过的]$",obj)
            or re.search(r"前往|归还|退回|收取|更换|按时|完成后才",parts["after"])):
        return None
    actor = parts.get("who")
    subject = "你们组" if actor=="每组" else "你"
    pool = parts.get("pool")
    if pool:
        if pool.endswith(("活动中","过程里","流程中","进行中","直播中","时间里")):
            return None
        question = pool+"，"+subject+"想"+parts["verb"]+"哪"+parts["unit"]+"？"
    elif "里的" in obj and len(obj.split("里的",1)[-1]) >= 2:
        question = obj+"，"+subject+"想"+parts["verb"]+"哪"+parts["unit"]+"？"
    elif parts.get("item"):
        question = "你的"+parts["item"]+"，想"+parts["verb"]+"哪"+parts["unit"][1]+obj+"？"
    else:
        question = subject+"想"+parts["verb"]+"哪"+parts["unit"]+obj+"？"
    answer = ({"每组":"每组","每人":"每人"}.get(actor,"")+parts["unit"]+"，"
              if actor in ("每组","每人") else "")+parts["after"]
    if len(question) > 26 or len(question+answer) > 64:
        return None
    return question,answer


def opening(f, rows, *, style="", layout=""):
    """Confine the move to an unqualified invitation. Never rewrite protected text or notices."""
    if (not rows or layout not in ("feature","letter") or f["mode"]!="预告" or fixed_lead(style)
            or f.get("past_event") or f.get("deadline") or f.get("credit_check")
            or any(key and key != f.get("audience") for key in f.get("required",()))
            or re.search(r"招新|纳新|招募|迎新|须知|调整|变更|延期|通知|取消|回顾",f["name"])
            or editorial.LIMIT.search(f["detail"]) or editorial.INTERNAL.search(f["detail"])):
        return None
    line=rows[0]
    if (any(x and x in line for x in f.get("required",())) or not f["detail"].lstrip().startswith(line) or f["detail"].count(line)!=1
            or not 14<=len(line)<=56 or not line.endswith("。")
            or any(x.endswith("？") for x in rows[:2]) or _EXCLUDE.search(line)
            or re.search(r"不(?!同)|未|无|请勿|不得|两者|其一|二选一|任选|多选|另选|仅可|各自|他人|别人|前提|需|须",line)):
        return None
    for key,edit in (("示范",demonstration),("自选",select_one)):
        pair=edit(line)
        if pair:
            return dict(kind=key,source=line,parts=pair)
    return None
