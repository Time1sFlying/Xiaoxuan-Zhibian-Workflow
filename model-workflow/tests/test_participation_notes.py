"""Keep readers' choices, including when a note shares a row with staff logistics."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from model import center, drafts, editorial, guided_draft, line_edit, participation
from docx import Document


def material(text):
    return dict(account="演示社团", name="书签交换", date="2031 年 3 月 2 日",
                place="二号楼", detail=text, mode="预告", signup="社团主页报名。",
                event_id="test", confirmed=True, demo=True, credits={})


class PublicDetails(TestCase):
    def test_public_redaction_is_different_from_a_private_value(self):
        for row in ("请把要展出的手稿抄在纸上，个人联系方式请留空。","报名时不要填写学号和手机号。","请隐去本人联系方式。",
                    "请勿公开自己的学号。","请把便签传给下一位，手机号一栏无需填写。"):
            self.assertEqual(guided_draft.public_lines(row),row)
            self.assertIn(row,participation.protected(row))
            self.assertTrue(guided_draft.internal_line(row,"社团通知。"))
            sheet=line_edit.prepare(material(row),row,"")
            self.assertIsNotNone(sheet)
            self.assertFalse(sheet.edits)
        for row in ("内部备注：联系方式请留空。","学号请留空，联系方式是本人手机号。",
                    "联系方式请留空，手机 139 0000 0072。","请勿填写学号，改填 1234-5678。",
                    "先写联系方式再删去。","姓名请留空，负责人核对。","手机号请留空，发给 fake@example.com。"):
            self.assertFalse(guided_draft.public_lines(row),row)

    def test_redaction_instruction_survives_writing_and_word_export(self):
        row="抄一张想展示的纸条，个人联系方式请留空。"
        other="编辑选出一部分放在展板上。"
        private="内部备注：负责人核对名单。"
        f=material(row+other+"\n"+private)
        short=drafts.normalize(f,dict(body=other),[])
        repaired,fields=guided_draft.guard_copy(f,short)
        self.assertIn("body",fields)
        self.assertIn(row,repaired["body"])
        self.assertNotIn("负责人",str(repaired))
        for writer in (None,lambda q:dict(body=[dict(id=1,text="在纸条上写联系方式。")])):
            with TemporaryDirectory() as tmp:
                item=center.create(dict(facts=f,localWriter=False,guided=True,layout="letter",reader="club"),
                                   store=Path(tmp),model_write=writer,reviewer=lambda q:{})
                self.assertIn(row,item["copy"]["body"])
                self.assertNotIn("核对名单",str(item["copy"]))
                for kind in ("秀米带图稿.docx","秀米轻量稿.docx"):
                    doc=Document(Path(tmp)/item["id"]/kind)
                    text="".join(p.text for p in doc.paragraphs)
                    self.assertEqual("".join(text.split()).count(row),1,kind)
                    self.assertNotIn("核对名单",text)

    def test_mixed_final_step(self):
        f=material("一起做书签。\n1. 设计：在纸上写下书名。\n2. 互换：和同伴交换书签。\n"
                   "3. 收尾与撤场：发放阅读清单，合影自愿，物料清点、场地复原。")
        before=deepcopy(f)
        d=drafts.normalize(f,editorial.compose(f),[])
        result,trace=guided_draft.arrange(f,d)
        for copy in [d,result]:
            self.assertEqual(copy["body"].count("发放阅读清单"),1)
            self.assertEqual(copy["body"].count("合影自愿参加"),1)
            self.assertNotIn("撤场",str(copy))
            self.assertNotIn("物料清点",str(copy))
        self.assertEqual(f,before)

    def test_no_promise_on_incomplete_or_internal_plan(self):
        for label,body in [("活动结束","活动有变，取消合影，拟发放阅读清单。"),
                           ("临时分工","合影自愿，发放阅读清单。"),
                           ("工作人员分工","发放阅读清单，合影自愿。"),
                           ("收尾","若条件允许，发放心理资源卡，合影自愿。"),
                           ("结束","改为发放作品领取单，取消合影。"),
                           ("收尾","工作人员专属，合影自愿。"),
                           ("合影","自愿参加合影的同学填写授权书。")]:
            self.assertFalse(editorial.closing_notes("5. "+label+"："+body))
        self.assertEqual(editorial.closing_notes("6. 结束：合影自愿，合影不强制，场地复原。"),
                         ["合影自愿参加。"])

    def test_optional_action_is_not_a_command(self):
        self.assertEqual(editorial.reader_line("参与者可用自己的画笔。"), "可以用自己的画笔。")
        self.assertEqual(editorial.reader_line("大家可以挑选一个主题。"), "可以挑选一个主题。")
        self.assertEqual(editorial.reader_line("每人只可选一个主题。"), "每人只可选一个主题。")

    def test_plain_material_is_safe_even_if_the_planner_crashes(self):
        f=material("请带好身份证原件入场。\n工作人员分工：联系 13900000000。交表给组长。\n"
                   "用蜡笔画一张书签。内部备注：ops@example.com")
        f["signup"]="报名联系电话 13900000003。"
        source=deepcopy(f)
        with TemporaryDirectory() as folder, patch.object(guided_draft,"arrange", side_effect=ValueError("模拟故障")):
            for writer in (None, lambda prompt:{"body":"负责人 13900000004。"}):
                result=center.create(dict(facts=f,guided=True,localWriter=False),store=Path(folder),model_write=writer)
                saved=result["copy"]
                self.assertTrue(result["guidance"]["skipped"])
                for forbidden in ("工作人员分工","13900000000","交表","ops@","13900000004"):
                    self.assertNotIn(forbidden,str(saved))
                self.assertIn("带好身份证原件",saved["body"])
                self.assertIn(f["signup"],saved["body"])
                self.assertIn("书签",saved["body"])
        self.assertEqual(f,source)

    def test_no_private_default_when_no_public_details(self):
        f=material("负责人：13900000000。社团内部报销。")
        m=guided_draft.public_material(f)
        self.assertIn("待确认",m["detail"])
        draft=drafts.normalize(f,dict(body="经费 500 元。"),[])
        out,fields=guided_draft.guard_copy(f,draft)
        self.assertIn("body",fields)
        self.assertNotIn("1390000",str(out))

    def test_mock_art_brief_does_not_include_private_notes(self):
        f=material("每人带一张书签来交换。\n经费：100 元。内部汇报。")
        def fake(facts,direction):
            self.assertIn("书签",facts["detail"])
            self.assertIn("纸面",direction)
            self.assertNotIn("经费",str(facts))
            self.assertNotIn("1390000",direction)
            raise ValueError("模拟不可用")
        with TemporaryDirectory() as root, patch("model.center.painting.generate",side_effect=fake) as art:
            out=center.create(dict(facts=f,guided=True,localWriter=False,paint=True,
                                   direction="暖色纸面。\n负责人：13900000009"),store=Path(root))
            art.assert_called_once()
            self.assertIn("书签",out["copy"]["body"])
class VerifyReading(TestCase):
    def test_body_polish_keeps_scope_and_conditions(self):
        from model import reader_copy
        action="参与者可以自行挑选画纸。"
        note="不需要素描经验。可只来旁听。"
        f=material("先看看示例。\n"+action+"\n"+note)
        self.assertEqual(reader_copy.in_person(f,action),"你可以自己挑选画纸。")
        self.assertEqual(reader_copy.spoken_paragraphs(f,["不需要素描经验。","可只来旁听。"]),([note],1))
        for item in ("已报名的参加者可以选一幅样稿。","参与者只可选一张纸。","参与者可在周五前确认。","参与者可在工作人员协助下参加。"):
            self.assertEqual(reader_copy.in_person(dict(f,detail=item),item),item)
        self.assertEqual(reader_copy.in_person(dict(f,required=[action]),action),action)
        self.assertEqual(reader_copy.spoken_paragraphs(dict(f,detail=note.replace("。可","。\n可")),
                          ["不需要素描经验。","可只来旁听。"])[1],0)
        draft=drafts.normalize(f,{"body":drafts.local_body(f)},[])
        conversational,log=guided_draft.arrange(f,draft,material_layout="letter")
        formal,trace=guided_draft.arrange(f,draft,material_layout="letter",style="正式，保留原句。")
        self.assertIn("你可以自己挑选画纸。",conversational["body"])
        self.assertIn(note,conversational["body"])
        self.assertIn(action,formal["body"])
        self.assertNotIn('phrasing',trace['reader'])
        self.assertGreaterEqual(log["reader"]["phrasing"],2)

    def test_a_writer_must_not_change_roles(self):
        from model import guidance
        f=material("先给社刊挑一张封面，社员教大家排版。")
        proposal=drafts.normalize(f,{"body":"你想挑封面，还是想等社员教排版？",
                                     "title":"这期社刊用哪张封面"},[])
        actual,changed=guided_draft.guard_copy(f,proposal)
        self.assertIn("body",changed)
        self.assertEqual(actual["title"],proposal["title"])
        self.assertNotIn("还是",actual["body"])
        packet,*_=guided_draft.public_brief(f,actual,"",False,False,"")
        self.assertIn("二选一",guidance.check_lead(packet,"你想挑封面，还是想等社员教排版？"))

    def test_closing_does_not_undo_actor_or_invite_twice(self):
        f=material("1. 裁纸：裁出封套。\n2. 盖印：把章盖到封套上。\n"
                   "3. 活动结束：发放阅读清单，合影自愿，物料清点。")
        draft=drafts.normalize(f,{"body":"选一枚章压在纸上。\n结束时会发放阅读清单。\n合影自愿参加。"},[])
        for _ in range(2):
            draft,_=guided_draft.arrange(f,draft)
            self.assertEqual(draft["body"].count("阅读清单"),1)
            self.assertEqual(draft["body"].count("合影自愿参加"),1)
