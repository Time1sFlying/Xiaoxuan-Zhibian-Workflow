"""Review-only source spans in synthetic campus plans."""
from copy import deepcopy
from unittest import TestCase

from model import center, plan_review, plan_suggestions


class Suggestions(TestCase):
    def options(self, text, **fields):
        lines = text.splitlines()
        original = deepcopy(fields)
        found = plan_suggestions.suggest(lines, fields)
        self.assertEqual(fields, original)
        self.assertEqual(lines, text.splitlines())
        values = {}
        for item in found:
            key = item["field"]
            self.assertIn(key, ("name", "account", "date", "place", "detail", "signup"))
            self.assertNotIn(key, values)
            self.assertFalse((fields.get(key) or "").strip())
            self.assertTrue(item["why"])
            self.assertEqual(item["end"], item["line"])
            self.assertGreaterEqual(item["line"], 1)
            row = lines[item["line"]-1].encode("utf-16-le")
            source = row[2*item["left"]:2*item["right"]].decode("utf-16-le")
            self.assertEqual(item["value"], source)
            self.assertTrue(source.strip())
            values[key] = source
        return values

    def test_single_line_offsets_and_empty_fields(self):
        text = ("\n\n  🌿欢迎参加，天文协会将举办“星图，夜航”观测活动。\n"
                "本次活动将于2032年7月6日19:30-21:00在东校区广场举行。\n"
                "活动形式：每组可以使用望远镜观察夜空。\n观众无需报名，直接到场。")
        result = self.options(text, name="  ")
        self.assertEqual(result, dict(name="“星图，夜航”观测活动", account="天文协会",
                                      date="2032年7月6日19:30-21:00", place="东校区广场",
                                      detail="每组可以使用望远镜观察夜空。", signup="观众无需报名，直接到场。"))
        self.assertFalse(self.options(text, **result))
        self.assertEqual(set(self.options(text, date="已核实", account="另一个主办单位")),
                         {"name", "place", "detail", "signup"})

    def test_title_and_theme_priority(self):
        text = "一、活动背景\n经商议，决定举办首届桥梁模型挑战赛，欢迎参加。\n二、活动主题\n一起造桥"
        self.assertEqual(self.options(text), {"name": "首届桥梁模型挑战赛"})
        self.assertFalse(self.options("活动主题：勇敢向前\n口号：做自己的英雄"))
        self.assertEqual(self.options("一、活动主题\n春季读书会"), {"name": "春季读书会"})
        self.assertEqual(self.options("关于开展航海模型体验营的通知\n主题：扬帆"), {"name": "航海模型体验营"})
        self.assertEqual(self.options("活动全称：青年机器人挑战赛\n活动主题：校园实验活动"),
                         {"name": "青年机器人挑战赛"})

    def test_documentary_references_do_not_form_a_new_name(self):
        self.assertEqual(self.options("在校历（2031-2035年）的安排下，将组织开展第四届实验剧展演。"),
                         {"name": "第四届实验剧展演"})
        self.assertEqual(self.options("为保证秩序，成立第四届机器人挑战赛组委会。"),
                         {"name": "第四届机器人挑战赛"})
        self.assertEqual(self.options("第三届山野音乐节以“与自然合奏”为主题，欢迎大家。"),
                         {"name": "第三届山野音乐节"})
        label = "附件2：湖滨书院第九届创意写作大赛参赛须知"
        self.assertFalse(self.options(label))
        self.assertFalse(self.options("本届模型大赛以“帆”为主题。\n" + label))
        self.assertEqual(self.options("本届创意写作大赛以“书信”为主题。\n" + label),
                         {"name": "湖滨书院第九届创意写作大赛"})

    def test_multiple_events_keep_only_shared_headers(self):
        text = ("第四届海洋文化节活动方案\n主办单位\n蓝湾书院、校团委\n活动时间：8月3日\n"
                "活动一：海鸟观察讲座\n主办方：飞鸟社\n活动时间：8月3日\n请扫码报名。\n"
                "活动二：远洋航海展览\n主办方：航海社\n活动时间：8月4日\n观众无需报名。")
        self.assertEqual(len(plan_review.parts(text.splitlines())), 2)
        self.assertEqual(self.options(text), {"name": "第四届海洋文化节", "account": "蓝湾书院、校团委"})
        self.assertFalse(self.options(text, proof={"selected": 5}))
        self.assertFalse(self.options(text[text.index("活动一："):]))
        self.assertFalse(self.options("比赛将于6月4日在音乐厅举行。\n比赛将于6月4日在报告厅举行。"))
        self.assertFalse(self.options("初赛：星光剧场\n比赛时间：6月2日\n决赛：工学礼堂"))

    def test_conflicting_or_uncertain_evidence(self):
        for text in ("活动名称：野外训练营\n活动名称：登山训练营",
                     "决定举办纸雕工作坊。将举行版画工作坊。",
                     "决定开展机器人比赛和风车比赛。",
                     "主办单位：星海协会\n主办单位：白沙书院",
                     "主办单位：白沙书院\n蓝湾书院",
                     "活动时间：2031年2月29日", "活动时间：9月8日至9月5日",
                     "活动时间：2030年10月\n（暂定，后续另行通知）",
                     "活动时间：4月2日\n4月3日", "报名时间：4月5日—5月2日",
                     "工作人员集合\n活动时间：5月5日",
                     "原定将举办校友诗歌节。", "去年将举办登山体验活动。", "演出将于4月1日在体育馆举行，现已取消。"):
            with self.subTest(text=text):
                self.assertFalse(self.options(text))
        text = "活动时间\n2030年3月—5月"
        self.assertEqual(self.options(text), {"date": "2030年3月—5月"})
        self.assertFalse(self.options(text, proof={"locations": [{"field": "date", "conflict": True}]}))
        self.assertFalse(self.options(text, checks=[plan_review.END_MISMATCH]))

    def test_blanks_are_not_the_next_section(self):
        for text in ("活动名称\n六、活动背景", "活动全称：山湖摄影协会",
                     "活动名称：待定\n活动主题：山湖音乐节",
                     "如果今年将举办摄影讲座，大家想听什么？",
                     "讲座将于6月3日15:00-13:00在会议室举行。",
                     "报名活动将于6月7日在报告厅举行。",
                     "活动将于5月1日在广场举行。\n活动时间：5月3日"):
            with self.subTest(text=text):
                self.assertFalse(self.options(text))

    def test_no_host_from_executor_or_personnel(self):
        self.assertEqual(self.options("本次活动由彩虹艺术学院主办，学生会承办。"),
                         {"account": "彩虹艺术学院"})
        for text in ("承办单位：青年艺术协会\n协办单位：校园摄影协会", "执行部门：青年服务中心",
                     "人员分工\n主办单位：海风协会", "负责人：李同学", "主办单位：会务工作组",
                     "活动时间：4月2日\n工作人员报名\n请扫码报名。", "主办方：请咨询社团负责人"):
            with self.subTest(text=text):
                self.assertFalse(set(self.options(text)) & {"account", "signup"})

    def test_no_personal_or_redacted_channels(self):
        for suffix in ("联系人小李", "请加 QQ 群", "邮箱 student@example.org", "微信号略",
                       "［联系方式已隐去］", "请查阅 [链接已省略]", "123-4567-8901",
                       "请送到清泉路22号", "放在宿舍门口", "请短信告知", "交给王同学", "给小王"):
            with self.subTest(suffix=suffix):
                self.assertFalse(self.options("请填写报名表，" + suffix + "。"))
        self.assertFalse(self.options("报名方式\n请填报名表。", checks=[plan_review.REMOVED]))
        self.assertFalse(self.options("活动将于10月3日在学生公寓旁的广场举行。"))
        self.assertFalse(self.options("内部安排\n将举办春日模型比赛。\n主办单位：青松书院"))
        self.assertFalse(self.options("志愿者招募\n请扫码报名。"))
        self.assertEqual(self.options("请通过校内平台报名。"), {"signup": "请通过校内平台报名。"})

    def test_embedded_public_sentences_stay_optional_in_center(self):
        signup = "竞赛以组队报名形式参赛，每队成员不超过6人，含队长1人。"
        detail = "参赛题目应从本年度设计竞赛官网公布的题单中选择。"
        text = f"\n  🍂欢迎共同设计木桥。{signup}指导教师须为本校教师。\n📌选题说明。{detail}题目另见官网。"
        expected = dict(signup=signup, detail=detail)
        self.assertEqual(self.options(text), expected)
        fields = center.extract(text, False, with_proof=True)
        self.assertFalse(fields["detail"] or fields["signup"])
        recovered = {}
        for hint in fields["proof"]["supplements"]:
            self.assertNotIn("value", hint)
            self.assertEqual(hint["line"], hint["end"])
            row = text.splitlines()[hint["line"]-1].encode("utf-16-le")
            recovered[hint["field"]] = row[2*hint["left"]:2*hint["right"]].decode("utf-16-le")
        self.assertEqual(recovered, expected)
        self.assertEqual(self.options("🍀欢迎参与。请通过校内平台报名。"), {"signup": "请通过校内平台报名。"})
        self.assertEqual(self.options("🎵欢迎参与。观众无需报名，直接到场。"),
                         {"signup": "观众无需报名，直接到场。"})

    def test_typed_titles_and_source_priority(self):
        for text, title in (
                ("文学院关于举办“巷陌记忆”校园读书会的通知\n二、活动主题：定格时光", "“巷陌记忆”校园读书会"),
                ("社会实践部文件\n“走进绿地”户外体验活动\n\n方案", "“走进绿地”户外体验活动"),
                ("学校面向新生开展“从头开始”乡村调研实践活动。", "“从头开始”乡村调研实践活动"),
                ("决定举办以“绿野”为主题的第六届草木绘画大赛，欢迎参加。", "第六届草木绘画大赛"),
                ("在学生会支持下举办2032年校园植物展览，欢迎参与。", "2032年校园植物展览"),
                ("山野模型大赛策划书\n竞赛名称：第二届山野模型大赛", "第二届山野模型大赛")):
            with self.subTest(text=text):
                self.assertEqual(self.options(text), {"name": title})
        for text in ("秋日集市活动方案\n活动名称：春季写生讲座", "竞赛名称\n\n竞赛时间",
                     "第二届星空读书会方案\n活动名称：第三届星空读书会",
                     "预计将举办纸桥挑战赛。", "往期活动\n内部安排\n决定举办星空观察活动。"):
            with self.subTest(text=text):
                self.assertFalse(self.options(text))

    def test_cell_values_blank_lines_and_weekday(self):
        text = ("| 竞赛名称 | 未来飞行器设计竞赛 |\n"
                "| 竞赛时间 | 2032年5月5日（周三）14:00—16:00 |\n"
                "| 竞赛内容 | 每组现场组装一架纸飞机并进行试飞。 |\n"
                "| 报名方式 | 扫码报名。 |")
        expected = dict(name="未来飞行器设计竞赛", date="2032年5月5日（周三）14:00—16:00",
                        detail="每组现场组装一架纸飞机并进行试飞。", signup="扫码报名。")
        self.assertEqual(self.options(text), expected)
        for separator in ("\t", "\n\n", "\n\n\n"):
            variant = "\n".join(
                separator.join(cell.strip() for cell in row.strip("|").split("|")) for row in text.splitlines())
            self.assertEqual(self.options(variant), expected)
        self.assertNotIn("date", self.options(text.replace("周三", "周四")))
        self.assertEqual(self.options("📌安排已公布。工作坊将于2032年5月5日（周三）14:00—16:00在东区报告厅举行。"),
                         dict(date=expected["date"], place="东区报告厅"))
        self.assertFalse(self.options("竞赛名称\n内部安排\n活动内容\n\n工作人员到场。"))
        self.assertFalse(self.options("| 场次 | 时间 | 地点 |\n| 第一场 | 5月3日 | 西区 |\n请扫码报名。"))

    def test_only_corroborated_submission_instructions(self):
        intro = "本届创意设计大赛以“希望”为主题。\n"
        document = "附件1：第六届创意设计大赛作品报送要求\n"
        submit = "参赛作品均以电子文件形式提交。"
        body = "参赛作品分为：手工类、电子类。" + submit
        self.assertEqual(self.options(intro+document+body),
                         dict(name="第六届创意设计大赛", signup=submit))
        self.assertFalse(self.options(document+body))
        self.assertFalse(self.options(intro+document.replace("创意设计", "朗诵")+body))
        for suffix in ("提交到[邮箱已省略]。", "请与负责人联系。", "仅适用于复赛选手。"):
            self.assertNotIn("signup", self.options(intro+document+body+"\n"+suffix))

    def test_method_does_not_hide_constraints_or_conflicts(self):
        for text in ("报名截止：10月8日\n活动报名截止时间为10月10日。",
                     "请在10月1日前填写报名表。", "请扫码报名。报名已截止。", "请扫码报名。\n\n报名入口已失效。",
                     "请扫码报名。\n但还需上传审批文件。", "请扫码报名。\n仅限有邀请函者。",
                     "请扫码报名。\n请将报名表发送至邮箱。", "报名方式：请扫码报名并向师傅缴纳费用。",
                     "报名方式：请扫码报名。\n参与方式：无需报名。", "无需报名。现场也需预约。",
                     "报名方式：请填写报名表。\n请通过校内平台报名。", "请扫码报名。\n改为现场登记。",
                     "报名方式\n\n请扫码报名。\n确认码为123456。", "若提前入场，请扫码报名。",
                     "第一场活动：纸花\n请扫码报名。\n第二场活动：剪纸\n观众无需报名。",
                     "工作人员报名\n\n请扫码报名。", "内部安排\n🍀欢迎参与。请通过校内平台报名。",
                     "竞赛采用组队报名，每队3人，联系人已省略。", "竞赛采用组队报名，每队3人。\n报名暂停。",
                     "竞赛采用组队报名，每队3人，由小林担任队长。", "报名已截止，请耐心等待。\n请扫码报名。",
                     "仅限受邀社员。\n请扫码报名。", "报名方式：请加群。\n请扫码报名。"):
            with self.subTest(text=text):
                self.assertNotIn("signup", self.options(text))
        text = "🚂招手致意。竞赛采用组队报名，每队3人。"
        self.assertFalse(self.options(text, proof={"questions": [{"field": "signup", "conflict": True}]}))
        self.assertFalse(self.options(text, checks=[plan_review.REMOVED]))
        self.assertFalse(self.options(text, proof={"pairs": [{}]}))

    def test_rescheduling_and_internal_dates_do_not_create_an_event(self):
        for text in ("竞赛时间：6月2日\n\n注：时间可能有变化。", "竞赛时间：6月2日\n\n\n6月3日",
                     "比赛将于6月2日举行。\n后推迟至6月3日。", "竞赛时间：6月2日\n改期：6月4日",
                     "分享会将于6月7日在礼堂举行。\n取消。", "报名工作坊将于6月7日在礼堂举行。",
                     "彩排时间：工作坊将于7月3日在小剧场举行。", "竞赛时间：2030年2月29日（周五）",
                     "竞赛时间：6月2日\n赛事时间：6月3日", "报名截止时间：4月3日",
                     "内部安排\n\n讲座将于4月4日在教室举行。"):
            with self.subTest(text=text):
                self.assertFalse(self.options(text))
