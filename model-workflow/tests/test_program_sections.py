"""Original plans composed for source-boundary and timetable regressions."""
from unittest import TestCase
from unittest.mock import patch

from model import center, plan_review, program_sections


def options(text):
    return plan_review.parts(text.splitlines())


class ProgrammeBoundaries(TestCase):
    def test_untitled_schedule_fields_corroborate_short_titles(self):
        text = ("一、活动内容\n（一）海边看星\n活动时间：3月4日\n活动地点：东门广场\n报名方式：填写观星表\n"
                "（二）手作花环\n活动时间：3月5日\n活动地点：春晖礼堂\n报名方式：领取花环票\n"
                "二、活动总结\n活动地点：学生会办公室")
        self.assertEqual(options(text), [
            {"line": 2, "end": 5, "title": "海边看星"},
            {"line": 6, "end": 9, "title": "手作花环"}])
        with patch.object(center, "ask", side_effect=AssertionError("must stay local")):
            all_fields = center.extract(text, True, with_proof=True)
            first = center.extract(text, True, part=2, with_proof=True)
            second = center.extract(text, True, part=6, with_proof=True)
        self.assertFalse(any(all_fields[k] for k in center.FIELDS))
        self.assertEqual((first["date"], first["place"], first["signup"]), ("3月4日", "东门广场", "填写观星表"))
        self.assertEqual((second["date"], second["place"], second["signup"]), ("3月5日", "春晖礼堂", "领取花环票"))
        self.assertEqual({r["line"] for r in second["proof"]["locations"]}, {6, 7, 8, 9})

    def test_blocked_sibling_still_ends_previous_section(self):
        text = ("春季系列活动\n（一）露营讲座\n活动时间：5月8日\n（二）[姓名已省略]讲座\n"
                "报名方式：不要串入其他场次\n（三）搭帐篷体验活动\n活动地点：大草坪\n"
                "附件一：其他报名方式\n报名方式：其他活动")
        self.assertEqual([(x["line"], x["end"]) for x in options(text)], [(2, 3), (6, 7)])
        for item in options(text):
            self.assertFalse(center.extract(text, False, part=item["line"])["signup"])

    def test_numbered_registration_stays_with_its_event(self):
        text = ("学院读书月系列活动\n三、活动内容\n１．二手书交换活动\n1.报名时间：4月2日至4月8日\n"
                "2.报名方式：按班级登记\n3.每人限带两本书。\n活动地点：体育馆\n"
                "２．写作讲座\n1.报名时间：4月9日至4月12日\n活动地点：教学楼\n四、其他安排")
        self.assertEqual([(x["line"], x["end"]) for x in options(text)], [(3, 7), (8, 10)])

    def test_nested_menu_prefers_individual_sessions_with_fields(self):
        text = ("校园文化节活动方案\n三、主要内容\n（一）舞台展演\n1.小剧场音乐会\n活动时间：4月5日\n"
                "2.礼堂音乐会\n活动时间：4月6日\n（二）操场体验活动\n活动时间：4月8日\n"
                "1.纸船比赛\n2.橡皮筋比赛\n三、工作分工\n活动时间：4月9日")
        self.assertEqual([(x["line"], x["end"]) for x in options(text)], [(4, 5), (6, 7), (8, 11)])

    def test_selected_session_does_not_split_again_at_game_rules(self):
        text = ("校园体验周活动方案\n三、活动内容\n（一）绘本展览\n活动时间：6月3日\n"
                "（二）游园活动\n活动时间：6月4日\n报名方式：现场领取印章卡\n请阅读活动项目说明。\n"
                "1.拼图活动\n游戏规则：拼好一只小船。\n2.积木活动\n游戏规则：搭出一座小桥。")
        self.assertEqual([x["line"] for x in options(text)], [3, 5])
        chosen = center.extract(text, False, with_proof=True, part=5)
        self.assertEqual((chosen["name"], chosen["date"], chosen["signup"]),
                         ("游园活动", "6月4日", "现场领取印章卡"))

    def test_tracks_repeated_in_eligibility_rules_and_awards(self):
        text = ("一、参赛对象\n（一）个人讲解大赛\n（二）小组辩论赛\n二、赛道设置\n"
                "（一）个人讲解大赛\n（二）小组辩论赛\n三、比赛安排\n（一）大赛报名\n"
                "（二）个人讲解大赛\n1.预赛\n比赛时间：3月1日\n2.决赛\n比赛时间：3月2日\n"
                "（三）小组辩论赛\n比赛时间：4月12日\n四、奖项设置\n（一）个人讲解大赛\n（二）小组辩论赛")
        self.assertEqual([(x["line"], x["end"]) for x in options(text)], [(9, 13), (14, 15)])
        notes = program_sections.related(text.splitlines(), options(text)[1])
        self.assertEqual([r["line"] for r in notes], [1, 8])

    def test_only_matching_track_and_global_registration_are_referenced(self):
        text = ("一、赛道设置\n（一）生活随笔（青年赛道）\n请围绕童年写一则随笔。\n"
                "（二）故乡风物（校友赛道）\n请围绕故乡写一篇短文。\n"
                "二、报名方法\n（一）报名时间\n8月1日至8月31日\n1.青年赛道（生活随笔）\n"
                "2.校友赛道（故乡风物）\n（三）报名须知\n每人限选一条赛道。\n"
                "附件：其他活动\n报名方式：请扫码参加。")
        rows = options(text)
        self.assertEqual([(x["line"], x["end"]) for x in rows], [(2, 3), (4, 5)])
        for i, expected in enumerate(([6, 7, 9, 11], [6, 7, 10, 11])):
            refs = program_sections.related(text.splitlines(), rows[i])
            self.assertEqual([r["line"] for r in refs], expected)
            self.assertTrue(all(set(r) == {"line", "end", "label"} for r in refs))
        self.assertFalse(program_sections.related(text.splitlines(), dict(rows[0], end=4)))

    def test_flat_table_requires_complete_records(self):
        text = ("一、活动安排\n序号\n活动名称\n举办\n时间\n活动简介\n1\n街角小剧场\n"
                "5月\n搭建纸偶剧场。\n2\n故事漂流\n6月\n交换手写故事。\n二、注意事项")
        self.assertEqual([(x["line"], x["end"]) for x in options(text)], [(8, 10), (12, 14)])
        self.assertFalse(options(text.replace("\n2\n", "\n3\n")))
        self.assertFalse(options(text.replace("\n6月\n", "\n负责人\n")))

    def test_trailing_shared_registration_is_navigation_only(self):
        text = ("系列活动\n（一）春风摄影展\n活动地点：北馆\n（二）自然创作工作坊\n活动地点：南楼\n"
                "各项目报名方式：统一在服务台领取申请表。")
        self.assertEqual(options(text)[-1]["end"], 5)
        for item in options(text):
            selected = center.extract(text, False, part=item["line"], with_proof=True)
            self.assertFalse(selected["signup"])
            self.assertEqual([r["line"] for r in selected["proof"]["rounds"]], [6])
        hidden = text.split("各项目")[0] + "（三）[联系方式已隐去]\n报名方式：本人登记。"
        self.assertFalse(program_sections.related(hidden.splitlines(), options(hidden)[-1]))

    def test_no_splitting_a_single_application(self):
        for source in (
            "活动方案\n一、活动概况\n（一）活动宗旨\n（二）活动基本信息\n活动时间：8月\n活动地点：操场",
            "春季活动方案\n一、活动流程\n（一）比赛开场\n（二）颁奖活动\n（三）收尾活动",
            "艺术节活动方案\n同学可任选一项或两项参与。\n（一）名著抄写活动\n（二）名著朗诵活动",
            "歌唱比赛活动方案\n（一）歌唱比赛初赛\n活动时间：3月1日\n（二）歌唱比赛决赛\n活动时间：3月4日",
            "一、赛制安排\n（一）预赛\n（二）决赛\n报名方式：交一份申请表",
            "数学比赛\n一、比赛安排\n（一）分组抽签\n时间：8:00\n（二）讲解题目\n时间：9:00",
            "校庆系列活动\n（一）摄影比赛……8\n（二）插画大赛……9\n三、目录",
        ):
            with self.subTest(source=source):
                self.assertFalse(options(source))


class TimetableNotes(TestCase):
    def test_dates_and_rooms_never_combined_across_columns(self):
        text = ("活动名称：讲演比赛\n报名方式：提交纸质申请表\n一、赛程\n1.初赛时间：3月2日\n"
                "2.复赛时间：暂定3月8日\n3.决赛时间：3月19日\n二、会场\n1.初赛地点：西厅\n"
                "2.复赛地点：北厅\n3.决赛地点：大剧院")
        lines = text.splitlines()
        self.assertFalse(options(text))
        refs = program_sections.rounds(lines)
        self.assertEqual([r["line"] for r in refs], [4, 5, 6, 8, 9, 10])
        self.assertTrue(all(r["line"] == r["end"] for r in refs))
        self.assertIn("待核实", refs[1]["label"])
        self.assertEqual(center.extract(text, False)["signup"], "提交纸质申请表")

    def test_role_dates_and_staff_call(self):
        lines = ["3月1日（学生）", "3月2日（教职工）", "内部安排", "3月3日（教师）", "报名时间：学生：4月1日"]
        refs = program_sections.rounds(lines)
        self.assertEqual([r["line"] for r in refs], [1, 2, 5])
        self.assertFalse(program_sections.rounds(["初赛时间：5月5日", "决赛地点：联系老师"]))
        self.assertFalse(program_sections.rounds(["初赛时间：5月5日", "决赛时间：5月10日（工作人员集合）"]))
        self.assertFalse(program_sections.rounds(["初赛时间：5月5日", "初赛地点：南门大厅"]))

    def test_full_title_and_round_label_stay_linked(self):
        text = "校园唱歌比赛活动方案\n（一）唱歌比赛初赛\n活动时间：3月8日\n（二）唱歌比赛决赛\n活动时间：3月15日"
        self.assertFalse(options(text))
        self.assertEqual([r["line"] for r in program_sections.rounds(text.splitlines())], [3, 5])
        self.assertEqual([r["line"] for r in program_sections.rounds(["初赛", "时间：8月9日", "决赛", "时间：8月12日"])], [2, 4])

    def test_unpublished_dates_and_timetable_order(self):
        refs = program_sections.rounds(["5月1日晚 初赛", "5月3日晚 决赛进行"])
        self.assertEqual([r["label"] for r in refs], ["初赛时间", "决赛时间"])
        refs = program_sections.rounds(["复赛：初赛通过的选手继续比赛，地点另行通知。"])
        self.assertEqual(refs, [dict(line=1, end=1, label="复赛安排待核实")])


class ProgrammeForms(TestCase):
    def test_empty_paragraphs_do_not_change_original_line_numbers(self):
        text = ("\n\n团扇创作比赛\n\n一、比赛时间：4月3日\n\n二、比赛地点：西厅\n\n"
                "灯笼设计比赛\n\n一、比赛时间：4月5日\n\n二、比赛地点：东厅")
        self.assertEqual([(x["line"], x["end"]) for x in options(text)], [(3, 7), (9, 13)])
        outcome = center.extract(text, False, with_proof=True, part=9)
        self.assertEqual(outcome["name"], "灯笼设计比赛")
        self.assertTrue(all(9 <= r["line"] <= r["end"] <= 13 for r in outcome["proof"]["locations"]))
        positions = program_sections.rounds(["", "初赛", "", "比赛时间：9:30", "", "决赛：16:00"])
        self.assertEqual([r["line"] for r in positions], [4, 6])

    def test_attachment_index_is_not_a_second_copy_of_the_event_list(self):
        text = ("公告\n附件1：云端配音比赛\n附件2：鸟类摄影竞赛\n附件1：云端配音比赛规程\n"
                "一、比赛时间：5月8日\n二、比赛地点：会堂\n三、比赛规则\n报名方式：填写配音表\n"
                "附件2：\n鸟类摄影竞赛规程\n一、活动主题\n二、活动时间：6月9日\n三、活动地点：画室\n"
                "报名方式：填写摄影表\n附件：工作人员安排\n报名方式：其他")
        self.assertEqual(options(text), [
            {"title": "云端配音比赛", "line": 4, "end": 8},
            {"title": "鸟类摄影竞赛", "line": 10, "end": 14}])
        for first, last, signup in ((4, 8, "填写配音表"), (10, 14, "填写摄影表")):
            selection = center.extract(text, False, part=first, with_proof=True)
            self.assertEqual(selection["signup"], signup)
            for k in ("locations", "supplements"):
                self.assertTrue(all(first <= r["line"] <= r["end"] <= last
                                    for r in selection["proof"].get(k, ())))
        self.assertFalse(options("\n".join(text.splitlines()[:3])))

    def test_private_subplan_is_a_hard_stop_even_without_an_attachment_label(self):
        text = ("夜间观星讲座\n一、活动主题\n二、时间：4月3日\n三、地点：西楼\n"
                "[姓名已隐去]工作坊\n一、活动时间：4月4日\n二、活动地点：画廊\n报名方式：不要带入前一场\n"
                "手绘地图分享会\n一、活动目的\n二、活动时间：4月6日\n三、活动地点：东楼")
        self.assertEqual([(x["line"], x["end"]) for x in options(text)], [(1, 4), (9, 12)])
        self.assertFalse(center.extract(text, False, part=1)["signup"])

    def test_repeated_top_level_forms_need_more_than_registration_dates(self):
        text = ("一、观风云\n1.活动时间：3月6日\n2.活动地点：大厅\n3.活动内容：一起观察天气。\n"
                "4.报名方式：到门口扫码\n二、赏春花\n1.活动时间：3月7日\n2.活动地点：北园\n"
                "3.活动内容：采集标本。\n4.报名方式：到北园扫码\n三、工作安排")
        self.assertEqual([(x["line"], x["end"]) for x in options(text)], [(1, 5), (6, 10)])
        self.assertFalse(options(text.replace("活动时间", "报名时间")))
        for first, last in (("小组赛", "淘汰赛"), ("小提琴比赛初选", "小提琴比赛决赛")):
            self.assertFalse(options(text.replace("观风云", first).replace("赏春花", last)))

    def test_prose_siblings_require_repeated_descriptions(self):
        text = ("一、活动内容\n（一）编程讲堂\n面向各专业同学征集算法问题，并邀请同学现场讨论。\n"
                "（二）收获时光\n带大家一起参与互动，亲手制作一张卡片，交流想法\n"
                "（三）版画工坊\n由同学们自主设计图案，现场体验手工版画印制流程。\n二、任务分工")
        self.assertEqual([(x["line"], x["end"]) for x in options(text)], [(2, 3), (4, 5), (6, 7)])
        self.assertFalse(options(text.replace("活动内容", "人员安排")))
        self.assertFalse(options("春季活动方案\n一、活动安排\n（一）开幕式\n（二）红歌演出\n（三）闭幕式"))
        self.assertFalse(options("一、主要内容\n（一）编程讲堂\n（二）收获时光\n（三）版画工坊"))

    def test_inline_introductions_keep_only_their_own_line(self):
        text = ("活动简介\n花艺比赛：参赛者既可组成团队创作花束，也可独自编织花篮。\n"
                "绘本市集：同学们可带来自己喜爱的绘本，在现场交换阅读心得。\n"
                "一、活动安排\n1.活动报名：\n（1）报名对象：全校同学\n（2）报名须知：参赛选手须自备花篮。\n"
                "（二）市集安排：\n1.市集时间：5月4日\n2.市集地点：北广场\n3.市集报名：联系老师。")
        self.assertEqual(options(text), [
            {"title": "花艺比赛", "line": 2, "end": 2}, {"title": "绘本市集", "line": 3, "end": 3}])
        with patch.object(center, "ask", side_effect=AssertionError("local only")):
            for line, expected in ((2, [5, 7]), (3, [9, 10])):
                selection = center.extract(text, True, part=line, with_proof=True)
                self.assertFalse(any(selection[k] for k in ("date", "place", "signup")))
                self.assertEqual([r["line"] for r in selection["proof"]["rounds"]], expected)
        no_schedule = "\n".join(text.splitlines()[:7])
        self.assertFalse(options(no_schedule))
        self.assertFalse(options(text.replace("绘本市集", "绘本比赛")))
        self.assertFalse(options(no_schedule + "\n附件：其他安排\n市集时间：6月9日"))


class ReadOnlyProgrammes(TestCase):
    def notes(self, lines):
        self.assertFalse(plan_review.parts(lines))
        refs = program_sections.rounds(lines)
        self.assertTrue(all(r["line"] == r["end"] and set(r) == {"line", "end", "label"} for r in refs))
        return [r["label"] for r in refs]

    def test_competition_levels_without_public_dates(self):
        self.assertEqual(self.notes(["大赛分为院赛和校赛两个阶段。", "报名时间：3月8日", "投稿时间：4月9日"]),
                         ["院赛和校赛阶段"])
        self.assertEqual(self.notes(["（一）第一阶段采取循环赛制。", "（二）第二阶段采用单场淘汰制。"]),
                         ["第一阶段赛制", "第二阶段赛制"])
        self.assertFalse(self.notes(["第一阶段组织报名。", "第二阶段分组布置会场。"]))
        self.assertFalse(self.notes(["比赛分为校赛和校赛两个阶段。"]))
        self.assertEqual(self.notes(["竞赛包括初赛和决赛两个阶段。"]), ["初赛和决赛阶段"])

    def test_signup_and_submission_dates_are_not_venue_times(self):
        labels = self.notes(["比赛分初赛和决赛两阶段。", "初赛：4月5日前报名。", "决赛：5月10日前提交作品。"])
        self.assertEqual(labels, ["初赛报名安排", "决赛材料提交安排"])

    def test_performance_duration_is_not_a_start_time(self):
        labels = self.notes(["初赛、复赛地点：画室", "决赛地点：礼堂",
                             "初赛：选手即兴作画，时间5分钟。", "复赛：选手限时3分钟介绍作品。"])
        self.assertEqual(labels, ["初赛、复赛地点", "决赛地点", "初赛时长与规则", "复赛时长与规则"])
        self.assertEqual(self.notes(["初选：评委筛选入围作品。", "决赛：观众通过投票选出作品。"]),
                         ["初选规则", "决赛规则"])
        self.assertFalse(self.notes(["初选：评委筛选入围作品。", "决赛：评委名单见附件。"]))

    def test_group_scoring_needs_a_group_and_a_second_signal(self):
        groups = "比赛组别：本科生组、研究生组"
        date = "接力赛第二场：4月9日"
        score = "参赛队按两场比赛成绩累计排名。"
        self.assertEqual(self.notes([date, groups, score]), ["分场日期，请核对场次", "参赛分组", "各场成绩累计条件"])
        self.assertFalse(self.notes([date, score]))
        self.assertFalse(self.notes([groups]))
        self.assertEqual(self.notes(["高职组：3月1日", "本科组：3月3日"]), ["高职组时间", "本科组时间"])

    def test_public_hours_do_not_include_registration_or_staff_time(self):
        hours = "每星期三上午9:30至11:00，下午14:00—16:00。"
        self.assertEqual(self.notes(["活动时间：", hours]), ["分时段安排，请核对开放时间"])
        self.assertFalse(self.notes(["活动报名时间：9:30至11:00，14:00至16:00。"]))
        self.assertFalse(self.notes(["值班安排", hours]))
        self.assertFalse(self.notes([hours + "仅供值班人员使用。"]))
        self.assertFalse(self.notes(["活动时间：9:30至11:00，下午再开放。"]))

    def test_no_staff_or_contact_labels(self):
        self.assertFalse(self.notes(["初选：评委电话见附件，作品筛选后入围。", "决赛：参赛者现场表演。"]))
        self.assertFalse(self.notes(["去年大赛分为校赛、省赛两个阶段。"]))
        self.assertFalse(self.notes(["第一阶段采取循环赛制。", "第二阶段工作人员按淘汰赛要求布置场馆。"]))
