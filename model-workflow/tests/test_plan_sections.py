"""Regression tests spanning intake, public prompts and local plan copy."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from docx import Document

from model import center, editorial, guided_draft, materials, line_edit
from training.writing.run import requests_for


class SourcePlans(TestCase):
    def test_word_list_breaks_and_table_have_the_same_steps(self):
        source = ["1. 社员演示如何调整投影仪。", "2. 同学们把影子画在纸上。", "请自带画笔。"]
        for kind in ("table", "paragraphs", "numbered", "breaks"):
            with self.subTest(kind=kind), TemporaryDirectory() as td:
                doc = Document()
                doc.add_paragraph("主办方：纸影社")
                if kind == "table":
                    table = doc.add_table(rows=1, cols=2)
                    table.cell(0, 0).text = "活动流程"
                    table.cell(0, 1).text = source[0]
                    table.cell(0, 1).add_paragraph("\n".join(source[1:]))
                else:
                    doc.add_paragraph("二、主要安排")
                    if kind == "breaks":
                        doc.add_paragraph("\n".join(source))
                    elif kind == "numbered":
                        for row in source[:2]:
                            doc.add_paragraph(row[3:],style="List Number")
                        doc.add_paragraph(source[2])
                    else:
                        for row in source:
                            doc.add_paragraph(row)
                doc.add_paragraph("三、执行分工")
                doc.add_paragraph("活动后将样稿交给宣传组。")
                p = Path(td) / "影子.docx"
                doc.save(p)
                d = materials.intake([p])
                self.assertEqual(d["facts"]["detail"], "\n".join(source))
                self.assertEqual(len(editorial.steps(d["facts"]["detail"])), 2)
                self.assertFalse(d["facts"]["confirmed"])

    def test_keep_inline_list_and_adjacent_requirements_without_swallowing_another_event(self):
        text = ("活动内容：看到黑板上的两张食谱了吗？\n1. 选一张。\n2. 照着步骤试一遍。\n"
                "三、参加须知\n请自带围裙。\n四、预算\n内部核对。\n活动地点：食堂")
        f = center.extract(text, False, with_proof=True)
        self.assertEqual(f["detail"], "看到黑板上的两张食谱了吗？\n1. 选一张。\n2. 照着步骤试一遍。\n请自带围裙。")
        self.assertEqual(f["place"], "食堂")
        proof = next(x for x in f["proof"]["locations"] if x["field"]=="detail")
        self.assertEqual((proof["line"],proof["end"]),(1,5))
        self.assertFalse(center.extract(text+"\n活动内容：另一场待定。",False)["detail"])
        simple = center.extract("活动内容：小组辩论。\n时间：周五\n其他事项\n学分另计。",False)
        self.assertEqual(simple["detail"],"小组辩论。")

    def test_skip_hidden_and_preserve_user_numbering(self):
        with TemporaryDirectory() as td:
            d = Document()
            p=d.add_paragraph("第一句。")
            p.add_run("不公开的修订。").font.hidden=True
            p.add_run().add_break()
            p.add_run("第二句。")
            d.add_paragraph("1. 手动编号",style="List Number")
            d.add_paragraph("普通项目",style="List Bullet")
            d.save(Path(td)/"a.docx")
            self.assertEqual(next(materials.pages(Path(td)/"a.docx")),
                             "第一句。\n第二句。\n1. 手动编号\n普通项目")


class EditorRoles(TestCase):
    def test_a_section_label_applies_to_the_whole_line_or_staff_list(self):
        text = ("到场的同学可以试投。\n二、志愿者分工\n1. 前台记录人数。\n2. 出发前备好钥匙。\n"
                "三、参加须知\n自带运动鞋。\n后期分工：印刷邀请函。周一交首版。\n工作人员提前半小时到场。")
        self.assertEqual(guided_draft.public_lines(text), "到场的同学可以试投。\n三、参加须知\n自带运动鞋。")
        self.assertFalse(editorial.steps(text))
        for row in ("志愿者先示范两遍。", "社员分工合作搭好了舞台。", "报名的志愿者需完成培训。",
                    "等工作人员到场后再入场。", "工作人员提前半小时到场后，同学们才能入场。"):
            self.assertEqual(guided_draft.public_lines(row), row)
        self.assertNotIn("请自带",str(editorial.conditions("执行分工：提前到场。请自带备用钥匙。",[])))

    def test_stage_actions_and_reminders_keep_their_subjects(self):
        text = ("1. 示范：主持人先给大家演示怎样卷纸。\n2. 集合：在红门下签到，领取卡片。\n"
                "3. 体验：大家把纸绕在笔上。\n4. 后勤：工作人员负责清点工具。\n"
                "每人限领一份，不能代领。\n自带彩笔。\n本场不接受现场报名。")
        actions = editorial.analyze(text)[0]
        self.assertEqual(len(actions), 3)
        self.assertIn("主持人先",actions[0][1])
        self.assertIn("在红门下签到",actions[1][1])
        self.assertEqual(editorial.conditions(text,[t for _,t in actions]),
                         ["每人限领一份，不能代领。","自带彩笔。","本场不接受现场报名。"])
        self.assertFalse(editorial.conditions(text,[text]))

    def test_model_prompt_never_sees_internal_handoffs(self):
        for job in requests_for("submissions").values():
            f = job["facts"]
            sheet = line_edit.prepare(f,guided_draft.public_lines(f["detail"]),"")
            self.assertIsNotNone(sheet)
            prompt = line_edit.prompt(sheet,f,"")
            for raw in ("桌布六张","后勤组","各留一人","备用钥匙","打印台词条","周一交初稿","整理剩余布料","收回路牌"):
                self.assertNotIn(raw, prompt)
