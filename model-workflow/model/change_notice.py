"""Check an explicit 'A 地点从 X 改为 Y' against the public rows and the fact sheet."""
from dataclasses import dataclass
from datetime import date
import re

from . import editorial

_DAY = r"[一二三四五六日天]"
_LOC = r"(?:地点|场地|集合点|教室|会场)"
_MOVE = r"(?:改为|改至|改到|移至|移到|调整为|调整至|更改为)"
_SCOPE = re.compile(_LOC + r"\s*[从由][^。；！？\n]{1,44}?" + _MOVE)
_SENTENCE = re.compile(
    r"(?:因[^，。]{2,20}，)?"
    r"(?P<day>(?:本|下|这)?(?:周|星期)" + _DAY + r")?"
    r"(?P<thing>[\u4e00-\u9fff]{0,10}?)"
    r"(?P<action>借用|借阅|归还|交还|领取|取回|集合|报到|签到|登记|热身|出发|活动|上课|开会|报名|参观|排练|比赛|面试)"
    r"(?P<kind>" + _LOC + r")\s*[从由]\s*"
    r"(?P<old>[^，。！？]{2,20}?)\s*" + _MOVE + r"\s*(?P<new>[^，。！？]{2,20})。"
)
_UNCERTAIN = re.compile(
    r"如遇|若|如果|假如|计划|拟|暂定|暂未|可能|待定|另行确定|待确认|待通知|另有|原定|"
    r"原通知|更正|前提|撤销|取消|曾经|原本|以往|仅限|仅对|部分|只对|视情况|另行通知|[“”「」]"
)


def _same_day(day, stamp):
    """Use the supplied weekday or an unambiguous full date. Check both if present."""
    if not day:
        return True
    expected = day[-1].replace("天", "日")
    days = {w.replace("天", "日") for w in re.findall(r"(?:周|星期)(" + _DAY + ")", stamp)}
    if re.search(r"(?:本|下|这)(?:周|星期)", stamp) and day[0] in "本下这":
        if ("下" in stamp) != day.startswith("下"):
            return False
    for y, m, d in re.findall(r"(?<!\d)(\d{4})\s*[年./-]\s*(\d{1,2})\s*[月./-]\s*(\d{1,2})(?!\d)", stamp):
        try:
            days.add("一二三四五六日"[date(int(y), int(m), int(d)).weekday()])
        except ValueError:
            return False
    return days == {expected}


@dataclass(frozen=True)
class Move:
    day: str
    subject: str
    old: str
    new: str
    original: str

    @property
    def caption(self):
        return self.day + self.subject + "改为" + self.new

    def supports(self, line):
        for subject in {self.subject, self.original}:
            prefix = self.day + subject
            if not line.startswith(prefix):
                continue
            rest = line[len(prefix):]
            old = r"(?:[从由]\s*" + re.escape(self.old) + r"\s*)?"
            if re.fullmatch(old + _MOVE + r"\s*" + re.escape(self.new), rest):
                return True
        return False


def relocation(f, rows):
    """Return (move, issue). An empty pair means no explicit old-to-new change.

    A mismatch is final. Never retry the same sentence with the looser
    one-location caption rule or a bag-of-words title check.
    """
    detail = f.get("detail", "")
    if f.get("mode") != "通知" or not _SCOPE.search(detail):
        return None, ""
    found = [s for s in editorial.sentences(detail) if _SCOPE.search(s)]
    if (len(found) != 1 or _UNCERTAIN.search(detail) or f.get("past_event")
            or found[0] not in editorial.sentences("\n".join(rows))
            or editorial.private_note(found[0], detail)):
        return None, "地点变更有条件、存在多项安排或未获确认，请保留完整原文"
    match = _SENTENCE.fullmatch(found[0])
    if not match:
        return None, "请核对变更事项、原地点和新地点"
    day = match["day"] or ""
    thing = match["thing"]
    old, new = match["old"].strip(), match["new"].strip()
    if (re.search(r"周[一二三四五六天日末]|星期|[一二三四五六七八九十]月|暂|原定|昨天|明天|今天|不|未|[或及与]|仅|另|其余|只|和$", thing)
            or re.search(r"[、/及或]|另|不再|暂[未时]|原定|改为|移至|仍在|待定", old + new)
            or _SCOPE.search(old) or _SCOPE.search(new)
            or old == new or new != f.get("place")):
        return None, "新地点和活动资料不一致，或变更范围不明确"
    if not _same_day(day, f.get("date") or ""):
        return None, "变更适用的星期与活动日期不一致或缺少依据"
    noun = thing[:-1] if thing.endswith("的") and len(thing) > 1 else thing
    action = match["action"] + match["kind"]
    return Move(day, noun + action, old, new, thing + action), ""
