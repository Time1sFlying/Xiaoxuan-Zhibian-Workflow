"""Confirm reader questions are optional, independently auditable and removable."""
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock,patch

from model import center,guided_proof,local_writer,reader_question as question
from training.writing.scenes import Scene


ANSWER="画纸由社团提供，不用自己带。"
QUEST="画纸要自己带吗？"
DETAIL="画一座小桥。"+ANSWER+"带走前在纸背面写上日期。"


def excerpt(text=ANSWER, *, before="", source=None):
    f=dict(detail=source or before+text,mode="预告")
    return f,dict(body=(before+"\n\n" if before else "")+text,title="请留步",summary="小小的事。",poster="测试")


class Request(TestCase):
    def test_minimal_prompt_and_one_unchanged_answer(self):
        data,draft=excerpt(before="画一座小桥。",source="画一座小桥。"+ANSWER+"\n内部备注：下班交钥匙。")
        data.update(date="下周五",signup="在书社报名")
        ask=Mock(return_value=json.dumps({"question":QUEST}))
        result,trace=question.apply(data,draft,write=ask,provider="试用")
        self.assertTrue(trace["adopted"],trace)
        self.assertEqual(trace["provider"],"试用")
        prompt=ask.call_args.args[0]
        self.assertEqual(json.loads(prompt.splitlines()[-1]),{"上文":"画一座小桥。","答复原文":ANSWER})
        for secret in ("在书社报名","下周五","钥匙","试用"):
            self.assertNotIn(secret,prompt)
        self.assertEqual(ask.call_count,trace["calls"])
        new=dict(result,body=result["body"].replace("**"+QUEST+"**\n\n",""))
        self.assertEqual(new,draft)
        self.assertEqual(result["body"].count(QUEST),1)

    def test_original_wording_and_material_veto_before_any_request(self):
        ask=Mock(side_effect=AssertionError)
        f,d=excerpt()
        for style in ("不要提问","只用陈述句","照录原句","改第三人称","不增加内容","正式公文"):
            self.assertIs(question.apply(f,d,style=style,write=ask)[0],d)
        for mode in ("回顾","通知"):
            self.assertIs(question.apply(dict(f,mode=mode),d,write=ask)[0],d)
        for s in ("今天开始画画。","可能由社团提供画纸。","主持人读出指令，画纸由老师提供。",
                  "周末能来吗？","请问画纸谁带？\n\n"+ANSWER,ANSWER+"\n\n"+ANSWER,
                  "预留电话 178 0000 0012，画纸由社团提供。","邮件发到 a@b.com，画纸由社团提供。"):
            args=excerpt(s)
            self.assertIs(question.apply(*args,write=ask)[0],args[1])
        for source in ("不可以匿名投稿。","工作人员分工：可以匿名投稿。","听说可以匿名投稿。"):
            args=excerpt("可以匿名投稿。",source=source)
            self.assertFalse(question.apply(*args,write=ask)[1]["adopted"])
        self.assertFalse(question.apply(f,d,anchor=ANSWER,write=ask)[1]["adopted"])
        self.assertFalse(question.apply(f,d,blocked="未完成",write=ask)[1]["adopted"])
        ask.assert_not_called()

    def test_no_retry_or_rule_substitution_after_failure(self):
        f,d=excerpt()
        for value in ('{"question":""}',{},'{"question":"画纸要自己带吗？","question":"纸呢？"}',
                      {"question":QUEST,"details":"额外信息"},dict(question=["画纸"]),None,
                      {"question":"画纸可以免费带走吗？"},{"question":"我需要自备相机吗？"},
                      {"question":"画纸要自己带吗"},dict(question="不用自己带吗？")):
            ask=Mock(return_value=value)
            result,a=question.apply(f,d,write=ask)
            self.assertIs(result,d,value)
            self.assertFalse(a["adopted"])
            self.assertEqual(a["calls"],1)
            self.assertEqual(ask.call_count,1)
        result,a=question.apply(f,d,write=Mock(side_effect=RuntimeError("private-error")))
        self.assertNotIn("private-error",str(a))
        self.assertTrue(a["interrupted"])
        self.assertIs(result,d)

    def test_actual_consent_distinct_from_other_rights(self):
        pairs=[
             ("画纸会在同桌之间传阅。","我的画，谁能看到？","画纸要留多少部分让同桌看？"),
             ("小组分享时，你可以只听。","我一定要发言吗？","不发言就可以匿名吗？"),
             ("投稿可以匿名。","我可以不写名字吗？","匿名投稿会被收录吗？"),
             ("两种岗位可同时报名。","两个岗位能一起报吗？","我能同时报两门课吗？"),
             ("合影自愿参加。","合影一定要参加吗？","照片会被公开发布吗？"),
             ("一个人也能报名。","一个人能报名吗？","一个人也能免费报名吗？"),
             ("只有本人另行授权的录音才会播出。","录音一定会播出吗？","录音可以匿名播出吗？")]
        for line,right,bad in pairs:
            f,d=excerpt(line)
            for text,expected in ((right,True),(bad,False)):
                with self.subTest(text=text):
                    _,a=question.apply(f,d,write=lambda p:{"question":text})
                    self.assertEqual(a["adopted"],expected,a)

    def test_worker_only_uses_protected_adapter_and_raw_json(self):
        prompt=question.brief("",ANSWER)
        with patch.object(local_writer,"available",return_value=True), \
             patch.object(local_writer,"question_ready",return_value=True), \
             patch.object(local_writer,"MODEL",local_writer.FULL), \
             patch.object(local_writer.subprocess,"run") as command:
            command.return_value=subprocess.CompletedProcess([],0,'{"question":""}','')
            self.assertEqual(local_writer.write_question(prompt),'{"question":""}')
            self.assertEqual(command.call_args.args[0][-1],"question")
            self.assertNotIn(prompt,command.call_args.args[0])
            with self.assertRaises(ValueError):
                local_writer.write_question("请改写整个宣传稿。")
            with self.assertRaises(ValueError):
                local_writer.write(prompt,question=True,workshop=True)

    def test_center_rule_path_and_word_proof(self):
        job=Scene("mock","写生社·小桥",DETAIL).payload()
        with TemporaryDirectory() as tmp,patch.object(local_writer,"write_question",side_effect=AssertionError):
            generated=center.create(dict(job,readerQuestion=True),store=Path(tmp))
            qa=generated["guidance"]["reader_question"]
            self.assertEqual(qa["provider"],"本地规则")
            self.assertTrue(qa["adopted"],qa)
            self.assertEqual(qa["calls"],0)
            self.assertEqual(generated["guidance"]["issues"],[])
            folder=Path(tmp)/generated["id"]
            for filename in ("秀米带图稿.docx","秀米轻量稿.docx"):
                doc=folder/filename
                trace=dict(reader_question=qa)
                self.assertFalse(guided_proof.word_checks(doc,job["facts"],trace,""))
                trace.update(reader_question=dict(qa,answer="不是原句。"))
                self.assertTrue(guided_proof.word_checks(doc,job["facts"],trace,""))
            with self.assertRaises(ValueError):
                center.create(dict(job,readerQuestion=True,guided=False),store=Path(tmp))
