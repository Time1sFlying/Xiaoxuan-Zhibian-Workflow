"""Source-based selections for bulletins, repeated forms and single outings."""
from unittest import TestCase
from unittest.mock import patch

from model import center, plan_review, program_sections


def parts(text):
    return plan_review.parts(text.splitlines())


def slice_utf16(text, ref):
    source = "\n".join(text.splitlines()[ref["line"]-1:ref["end"]])
    return source.encode("utf-16-le")[2*ref["left"]:2*ref["right"]].decode("utf-16-le")


def bulletin(title, when, where, signup):
    return (f"{title}\n同学们在老师的指导下体验⭐木刻印花。\n1.主办单位：美术社\n"
            f"2.活动时间：{when}\n3.活动地点：{where}\n4.报名方式：{signup}")


class LocalForms(TestCase):
    def test_unlabelled_headings_keep_exact_offsets_after_blank_lines(self):
        first = bulletin("  🍂相约！看秋叶  ", "8月21日", "西厅", "填写观叶申请表")
        last = bulletin("小院🍃听风", "8月23日", "东厅", "填写听风申请表")
        original = f"上半月\n{first}\n下半月\n{last}\n各场次报名方式：在大厅统一登记"
        for separator in ("\n", "\r\n", "\r\n　\r\n\r\n"):
            with self.subTest(separator=repr(separator)), patch.object(
                    center, "ask", side_effect=AssertionError("stay local")):
                text = separator.join(original.splitlines())
                lines = text.splitlines()
                choices = center.extract(text, True, with_proof=True)
                self.assertFalse(any(choices[k] for k in center.FIELDS))
                rows = choices["proof"]["parts"]
                self.assertEqual([r["title"] for r in rows], ["🍂相约！看秋叶", "小院🍃听风"])
                for row, date, place, signup in zip(rows, ("8月21日", "8月23日"), ("西厅", "东厅"),
                                                     ("填写观叶申请表", "填写听风申请表")):
                    self.assertEqual(lines[row["line"]-1].strip(), row["title"])
                    self.assertTrue(lines[row["end"]-1].endswith(signup))
                    got = center.extract(text, True, with_proof=True, part=row["line"])
                    self.assertEqual((got["name"], got["date"], got["place"], got["signup"]),
                                     (row["title"], date, place, signup))
                    for ref in got["proof"]["locations"]:
                        self.assertTrue(row["line"] <= ref["line"] <= ref["end"] <= row["end"])
                        if ref["used"]:
                            self.assertEqual(slice_utf16(text, ref), got[ref["field"]])

    def test_missing_sibling_and_contacts_are_never_absorbed(self):
        text = "\n".join((bulletin("看云朵", "待定", "方圆楼", "咨询联系人，电话已省略"),
                          bulletin("[姓名已隐去]讲座", "2月8日", "礼堂", "填写别的表"),
                          bulletin("听雨声", "2月9日", "东厅", "扫码填写申请表")))
        self.assertEqual([(p["line"], p["end"]) for p in parts(text)], [(1, 5), (13, 18)])
        first = center.extract(text, False, with_proof=True, part=1)
        self.assertFalse(first["date"] or first["signup"])
        self.assertFalse(first["proof"].get("rounds"))
        self.assertNotIn("礼堂", str(first))
        self.assertFalse(parts(text.replace("活动时间", "报名时间")))
        self.assertFalse(parts(text.replace("听雨声", "看云朵")))

    def test_unlabelled_rounds_do_not_become_different_contests(self):
        text = bulletin("木版画大赛初赛", "9月1日", "北楼", "报名") + "\n" + bulletin(
            "木版画大赛决赛", "9月2日", "南楼", "登记")
        self.assertFalse(parts(text))

    def test_absent_edge_card_cannot_supply_global_registration(self):
        hidden = bulletin("[姓名已省略]讲座", "3月4日", "北厅", "填写另一场报名表")
        visible = [bulletin("春雨声", "3月6日", "西厅", "填写申请表"),
                   bulletin("苔花开", "3月7日", "东厅", "领取门票")]
        for rows in ([hidden, *visible], [*visible, hidden]):
            lines = "\n".join(rows + ["各场次报名方式：统一登记。"]).splitlines()
            for option in plan_review.parts(lines):
                refs = program_sections.related(lines, option)
                self.assertEqual([ref["line"] for ref in refs], [len(lines)])

    def test_restarted_numbering_and_category_stops(self):
        def section(kind, name):
            return (f"{kind}\n{name}\n一起学习构图与用色，在创作中彼此交流。\n"
                    "01活动时间\n8月11日\n02活动对象\n全体同学\n03活动内容\n现场交流色彩。")
        text = "\n".join((section("线上类", "油画创作活动"), section("线下类（一）", "[姓名已隐去]活动"),
                          section("线下类（二）", "水彩写生活动"), "参与者请加入活动群", "报名方式：填写全员登记表"))
        self.assertEqual([(p["line"], p["end"]) for p in parts(text)], [(2, 9), (20, 27)])
        self.assertFalse(center.extract(text, False, part=20)["signup"])
        self.assertFalse(parts(text.replace("01活动时间", "01报名时间")))
        self.assertFalse(parts(text.replace("03活动内容", "03领奖方式")))

    def test_numbering_can_restart_in_parallel_chapters(self):
        text = ("秋季系列活动\n一、阅读类活动\n（一）童书展览\n活动时间：8月1日\n（二）诗词讲座\n活动时间：8月2日\n"
                "二、户外类活动\n（一）搭帐篷活动\n活动时间：8月3日\n（二）山林摄影比赛\n活动时间：8月5日\n"
                "三、工作安排\n报名方式：另交申请表")
        self.assertEqual([(p["line"], p["end"]) for p in parts(text)], [(3, 4), (5, 6), (8, 9), (10, 11)])

    def test_contest_rows_require_explicit_independence_and_an_earlier_list(self):
        text = ("一、活动内容\n项目包括剪纸比赛、壁画大赛、定格动画比赛三种。\n二、奖励措施\n"
                "1．剪纸大赛：分为手工、激光两类。\n2．壁画比赛：分为甲、乙两组。\n"
                "3．定格动画比赛：请联系负责人。\n4．另设摄影大赛：发放奖品。\n"
                "三、注意事项\n各项比赛相互独立，可自行选择。\n报名方式：填写公共登记表。")
        self.assertEqual(parts(text), [dict(title="剪纸大赛", line=4, end=4), dict(title="壁画比赛", line=5, end=5)])
        selected = center.extract(text, False, with_proof=True, part=4)
        self.assertEqual(selected["name"], "剪纸大赛")
        self.assertFalse(selected["signup"] or selected["detail"] or selected["date"])
        self.assertFalse(parts(text.replace("相互独立", "累计总分")))
        self.assertFalse(parts(text.replace("壁画大赛", "音乐大赛")))
        self.assertFalse(parts(text.replace("各项比赛相互独立", "各项比赛并不独立")))
        self.assertFalse(parts(text.replace("相互独立", "独立计分")))
        self.assertFalse(parts(text.replace("各项比赛相互独立", "并非各项比赛相互独立")))


class OneOuting(TestCase):
    def test_numbered_steps_do_not_split_or_publish_the_application(self):
        text = ("活动名称：校园寻宝\n活动时间：9月6日\n活动地点：西门\n三、活动流程：\n"
                "活动一：领取地图\n请填写姓名、学号和联系方式后入场。\n活动二：寻找宝藏\n"
                "活动规则：参与者与搭档完成🏆挑战后，领取下一张地图；凭地图找工作人员登记。\n"
                "活动三：交换贴纸\n报名方式：填写寻宝报名表")
        got = center.extract(text, False, with_proof=True)
        self.assertFalse(got["proof"].get("parts"))
        self.assertEqual((got["date"], got["place"], got["signup"]), ("9月6日", "西门", "填写寻宝报名表"))
        self.assertEqual(got["detail"], "参与者与搭档完成🏆挑战后，领取下一张地图")
        loc = next(r for r in got["proof"]["locations"] if r["field"] == "detail")
        self.assertEqual(slice_utf16(text, loc), got["detail"])
        self.assertFalse(center.extract(text.replace("活动规则：", "活动规则：报名填写姓名后，"), False)["detail"])

    def test_independently_scheduled_sessions_still_selectable(self):
        text = ("活动时间：十月\n活动地点：东园\n活动流程\n活动一：果实观察\n时间：10月3日\n"
                "活动二：落叶写生\n时间：10月6日")
        self.assertEqual([p["line"] for p in parts(text)], [4, 6])
        self.assertFalse(parts(text.replace("时间：10月", "报名时间：10月")))
        self.assertFalse(parts(text.replace("10月3日", "14:00").replace("10月6日", "14:40")))
        self.assertFalse(parts(text.replace("10月6日", "10月3日")))
        self.assertFalse(parts(text.replace("时间：10月3日", "报名方式：现场登记").replace("时间：10月6日", "报名方式：现场登记")))
        self.assertFalse(parts("活动一：初赛\n时间：10月3日\n活动二：决赛\n时间：10月4日"))

    def test_knockout_range_is_navigation_only(self):
        for stage in ("四强到决赛", "16强赛—半决赛", "八强 - 总决赛", "8强至决赛"):
            text = (f"比赛时间地点：\r\n初赛 10月2日（西区）\r\n \r\n{stage} 10月3日（东区）\r\n"
                    "报名时间：9月1日至9月3日\r\n决赛：10月4日 联系负责人")
            got = center.extract(text, False, with_proof=True)
            self.assertFalse(got["date"] or got["place"] or got["proof"].get("parts"))
            self.assertEqual(got["proof"]["rounds"], [
                dict(line=2, end=2, label="初赛时间"), dict(line=4, end=4, label=stage+"时间")])
        for suffix in ("电话已省略", "工作人员集合", "去年安排", "发短信给老师"):
            self.assertFalse(program_sections.rounds(["初赛 6月3日", "八强至决赛 6月5日 " + suffix]))

    def test_entry_and_submission_columns_do_not_label_competition_times(self):
        lines = ["报名时间", "初赛 9月1日", "八强至决赛 9月10日", "材料提交时间：",
                 "初赛", "时间：9月2日", "决赛", "时间：9月12日", "比赛安排", "决赛 9月15日"]
        refs = program_sections.rounds(lines)
        self.assertEqual([r["line"] for r in refs], [2, 3, 6, 8, 10])
        self.assertEqual([r["label"] for r in refs], [
            "初赛报名安排", "八强至决赛报名安排", "初赛材料提交安排，请核对原文",
            "决赛材料提交安排，请核对原文", "决赛时间"])
        refs = program_sections.rounds(["初赛：9:00前报名", "四强至决赛：11:00前提交作品"])
        self.assertEqual([r["label"] for r in refs], ["初赛报名安排", "四强至决赛材料提交安排"])
        refs = program_sections.rounds(["报名时间：", "学生：4月12日", "教职工：4月13日"])
        self.assertEqual([r["label"] for r in refs], ["学生报名时间", "教职工报名时间"])

    def test_separate_stage_title_and_time_rows_preserve_offsets(self):
        lines = ["活动一：初赛", "活动时间：4月6日", "", "活动二：八强至决赛", "时间：4月10日"]
        self.assertFalse(plan_review.parts(lines))
        refs = program_sections.rounds(lines)
        self.assertEqual([r["line"] for r in refs], [2, 5])
        self.assertEqual(refs[1]["label"], "八强至决赛时间，请核对原文")
