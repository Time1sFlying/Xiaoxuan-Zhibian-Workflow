"""A minimal brief should not solicit an invented scene just to fill a screen."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock

from model import center, guided_draft, studio


def payload(line,mode="预告",guided=True):
    facts=dict(account="校园交流社",name="手作工作坊",date="2030 年 6 月 1 日",
               place="图书馆二层",signup="报名方式待确认",mode=mode,confirmed=True,
               demo=True,detail=line)
    return dict(facts=facts,guided=guided,localWriter=False,reader="club",layout="letter")


class Brief(TestCase):
    def test_has_action_matters_more_than_length(self):
        for detail in ("活动内容待确认","手作工作坊","活动名称：手作工作坊\n地点：图书馆二层",
                       "由交流社和手工社共同举办的、面向交换生的纸上绘画工作坊。",
                       "活动简介：面向全校交换生的手作活动。","时间：2030 年 6 月 1 日"):
            self.assertTrue(guided_draft.material_only(payload(detail)["facts"]),detail)
        for detail in ("试折一只小船。","带上两张旧照片。","到场后可自选材料。","只看，不操作。",
                       "面向毕业生的工作坊。把照片排成一行。","地点改为北操场。","时间：调整到周三",
                       "只面向获邀的同学。","师兄会来讲怎样搭舞台。","海报征集取消。"):
            self.assertFalse(guided_draft.material_only(payload(detail)["facts"]),detail)

    def test_empty_and_internal_only_never_trigger_a_writer_or_reviewer(self):
        for guided,line in ((True,""),(False,""),(True,"内部备注：工作人员提前到场布置展台。"),
                            (True,"由手工社和交流社联合举办的、面向交换生的手作工作坊。")):
            with self.subTest(line=line,guided=guided),TemporaryDirectory() as tmp:
                writer=Mock(return_value=dict(title="每人一张面具",body="现场会发面具。"))
                reviewer=Mock(return_value={})
                out=center.create(payload(line,guided=guided),store=Path(tmp),model_write=writer,reviewer=reviewer)
                writer.assert_not_called()
                reviewer.assert_not_called()
                self.assertNotRegex(str(out["copy"]),"面具|展台")
                self.assertIn("图书馆二层",out["copy"]["body"])
                self.assertIn("报名方式待确认",out["copy"]["body"])
                self.assertIn("还缺参加者",str(out["warnings"]))
                if guided:
                    trace=out["guidance"]
                    self.assertTrue(trace["material_only"])
                    self.assertEqual(trace["draft_calls"],0)
                    self.assertIn("还缺参加者",str(trace["manual"]))
                self.assertTrue((Path(tmp)/out["id"]/"秀米带图稿.docx").is_file())

    def test_one_short_real_step_is_not_a_blank(self):
        line="用两张色纸拼出今天看到的天空。"
        with TemporaryDirectory() as tmp:
            writer=Mock(return_value=dict(body=[],title="每人一张面具"))
            out=center.create(payload(line),store=Path(tmp),model_write=writer,reviewer=lambda _: {})
            writer.assert_called_once()
            self.assertNotIn("面具",str(out["copy"]))
            self.assertIn(line,out["copy"]["body"])
            self.assertNotIn("material_only",out["guidance"])

    def test_missing_recap_or_notice_detail_is_actionable(self):
        for mode,need in (("回顾","确实发生"),("通知","通知事项")):
            with TemporaryDirectory() as tmp:
                writer=Mock(return_value={})
                result=center.create(payload("",mode),store=Path(tmp),model_write=writer)
                writer.assert_not_called()
                self.assertIn(need,str(result["warnings"]))
