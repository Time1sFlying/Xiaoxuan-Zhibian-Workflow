"""The same relocation must survive a title, poster and short local draft."""
from unittest import TestCase

from model import change_notice, guided_draft, line_edit, reader_caption
from training.writing.run import requests_for


class Relocations(TestCase):
    def setUp(self):
        self.f = dict(requests_for("reader")["p15"]["facts"], name="展柜钥匙借还安排",
                      date="2027年5月15日（周六）", place="美术馆",
                      detail="本周六展柜钥匙的归还地点由工坊改到美术馆。周日借用地点不变。")
        self.title = "本周六展柜钥匙归还地点移至美术馆"

    def apply(self, title, facts=None, field="title"):
        f = facts or self.f
        sheet = line_edit.prepare(f, guided_draft.public_lines(f["detail"]), "")
        _, _, decisions = line_edit.apply(sheet, f, {field: title, "body": []})
        return field in decisions["candidates"]

    def test_direction_role_scope_and_weekday(self):
        self.assertTrue(self.apply(self.title))
        self.assertTrue(self.apply("本周六展柜钥匙的归还地点由工坊改为美术馆"))
        for stale in ("本周六展柜钥匙归还地点移至工坊", "本周六展柜钥匙归还地点由美术馆改为工坊",
                      "展柜钥匙归还地点改到美术馆", "本周六展柜钥匙借用地点移至美术馆",
                      "周日展柜钥匙归还地点移至美术馆", "本周六展柜钥匙归还地点移至美术馆西侧",
                      "本周六展柜钥匙归还地点不变", "本周六展柜钥匙借用和归还地点移至美术馆"):
            self.assertFalse(self.apply(stale), stale)
        self.assertFalse(self.apply(self.title, field="poster"))  # too long
        self.assertEqual(reader_caption.source(self.f, [self.f["detail"]], "", False), ("", ""))

    def test_conflict_never_falls_through_to_a_less_specific_rule(self):
        source = "周六归还地点从工坊改为美术馆。"
        line = "周六归还地点改为美术馆"
        for missing in (dict(date=""), dict(date="下周三"), dict(date="2027-05-16 周六"),
                        dict(date="2027-02-30"), dict(place="工坊"),
                        dict(detail="若遇雨，"+source), dict(detail=source+"本次调整已撤销。"),
                        dict(detail=source+"周六借用地点从礼堂改为食堂。"), dict(past_event=True)):
            f = dict(self.f, detail=source)
            f.update(missing)
            self.assertFalse(self.apply(line, f), missing)
            self.assertFalse(self.apply(line, f, "poster"), missing)
            self.assertEqual(reader_caption.source(f, [f["detail"]], "", False), ("", ""), missing)
        for stamp in ("2027 年 5 月 15 日", "星期六", "周六 16:30"):
            f = dict(self.f, detail=source, date=stamp)
            self.assertTrue(self.apply(line, f, "poster"))
            self.assertEqual(reader_caption.source(f, [source], "", False)[0], line)
            self.assertFalse(reader_caption.dated_notice(f, ["借用时间不变。"]))

    def test_full_room_and_subject_without_weekday(self):
        source = "因日常检修，投影仪借用地点从东楼 201 改为北楼 105。"
        f = dict(self.f, detail=source, place="北楼 105", date="")
        move, why = change_notice.relocation(f, [source])
        self.assertFalse(why)
        self.assertEqual(move.caption, "投影仪借用地点改为北楼 105")
        self.assertFalse(move.supports("投影仪借用地点改为北楼 1051"))
        self.assertFalse(move.supports("投影仪借用地点改为北楼"))
        self.assertTrue(move.supports("投影仪借用地点从东楼 201 移至北楼 105"))

    def test_avoid_relative_week_reversal_and_unverified_source(self):
        source = "下周天集合地点从码头改至广场。"
        f = dict(self.f, detail=source, date="下周日", place="广场")
        self.assertEqual(reader_caption.dated_notice(f, [source]), "下周天集合地点改为广场")
        self.assertFalse(reader_caption.dated_notice(dict(f, date="本周日"), [source]))
        self.assertFalse(reader_caption.dated_notice(f, ["下周天集合地点从操场改至广场。"]))
        self.assertEqual(change_notice.relocation(dict(f, mode="回顾"), [source]), (None, ""))

    def test_unrelated_pause_still_available(self):
        source = "周六暂停接收捐书。"
        f = dict(self.f, detail=source)
        self.assertEqual(reader_caption.dated_notice(f, [source]), "周六暂停接收捐书")
