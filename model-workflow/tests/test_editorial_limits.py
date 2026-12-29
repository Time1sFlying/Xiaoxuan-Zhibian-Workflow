"""A reader instruction can look just like a staff task. Preserve its scope."""
from unittest import TestCase
from unittest.mock import Mock

from model import claim_check, drafts, editorial, guided_draft as gd, participation, reader_question
from training.writing.run import requests_for, verify_route


def make(data):
    attrs={k:v for k,v in data["facts"].items() if v and (data["facts"]["mode"]=="预告" or k!="signup")}
    f=gd.public_material(dict(attrs,event_id="x",credits={},review_mode="draft",required=[]))
    raw=drafts.normalize(f,dict(body=drafts.local_body(f)),[])
    return gd.arrange(f,raw,material_layout="letter",style=data["style"])


class Public(TestCase):
    def test_omit_fields_is_a_public_instruction_no_actual_values(self):
        for text in ["请勿在纸条上写学号。","不要在文件名中标注手机号码。","请在信封上画画。联系方式请留空。",
                     "不要在卡片背面写学号和联系方式。","作品不用署名。请隐去身份证号码。","无需在表格中填写学号。"]:
            with self.subTest(text=text):
                self.assertEqual(gd.public_lines(text),text)
                self.assertTrue(participation.missing(text,""))
                self.assertFalse(participation.missing(text,text))
                self.assertIn(editorial.sentences(text)[-1],editorial.conditions("1. "+text,[]))
        for bad in ["负责人：请勿在纸条上写学号。","内部备注：请勿在纸条上写学号。请勿入场。",
                    "请勿填写学号，学号 3912040012。","不要写学号，联系 187 0000 0123。","联系方式请留空，a@example.com。"]:
            self.assertEqual(gd.public_lines(bad),"",bad)
        self.assertEqual(gd.public_lines("请勿在卡片上写学号。3900111200。"),"请勿在卡片上写学号。")
        self.assertTrue(editorial.private_note("请勿写学号。","学号一栏会公开。"))

    def test_second_ticket_and_staff_reset(self):
        for rule in ["场间会清场，连看两场也要凭第二场的票重新入场。","中场会清场。请凭第二场的票重新入场。",
                     "首场结束后统一清场。\n第二场要重新验票。"]:
            self.assertEqual(gd.public_lines(rule+"值班同学清点桌椅。"),rule)
            self.assertTrue(participation.missing(rule,""))
            self.assertFalse(participation.missing(rule,rule))
            self.assertEqual(editorial.conditions(rule+"值班同学清点桌椅。",[]),editorial.sentences(rule))
            self.assertEqual(editorial.conditions(rule,[rule]),[])
        for bad in ["清场。","中场会清场。请工作人员凭证重新入场。",
                    "内部备注：中场会清场。请凭票重新入场。","场务安排中场清场，志愿者重新验票。",
                    "后勤组收拾桌椅。工作人员负责清点物资。","值班同学统一归还借来的器材。"]:
            self.assertFalse(gd.public_lines(bad),bad)
        self.assertTrue(editorial.private_note("中场清场。","中场清场。收好票根。另等一天再重新入场。"))
        self.assertTrue(editorial.private_note("中场清场。","换场时清场。凭票重新入场。"))
        self.assertEqual(gd.public_lines("请听从工作人员的指引重新入场。"),"请听从工作人员的指引重新入场。")

    def test_end_to_end(self):
        jobs=requests_for("campus")
        for case,want in [("c07","连看两场的同学也要凭第二场的票重新入场"),("c10","请勿在纸条上写学号"),
                          ("c02","若风力不合适，只在室内给风筝补线，不安排试飞")]:
            out,_=make(jobs[case])
            self.assertEqual(out["body"].count(want),1)
            self.assertNotIn("清点桌椅",out["body"])
        job=dict(jobs["c07"])
        job["facts"]=dict(job["facts"],detail="剧院每晚演两场。中场会清场。请凭第二场的票重新入场。值班同学清点桌椅。")
        body=make(job)[0]["body"]
        for phrase in ("中场会清场。","请凭第二场的票重新入场。"):
            self.assertIn(phrase,body)
        self.assertNotIn("清点桌椅",body)

    def test_actors_not_interchangeable(self):
        for action in "听敲读唱画剪":
            text=f"讲解员{action}一遍。观众在最后一排。教练负责计时。"
            self.assertTrue(claim_check.issue("教练"+action+"一遍",text))
            self.assertFalse(claim_check.issue("讲解员先"+action+"一遍",text))
        self.assertTrue(claim_check.issue("领队朗诵","领队不得朗诵。朗诵由队员负责。"))
        self.assertTrue(claim_check.issue("社员现场朗诵","社员不可以朗诵。"))
        self.assertTrue(claim_check.issue("两盘旧磁带","二十盘旧磁带分成两列。"))

    def test_question_cannot_borrow_permission_from_context(self):
        for first,last,wrong in [
            ("声音可以匿名提交。","只有本人明确同意的录音才会播出。","录音可以匿名播出吗？"),
            ("投稿有机会公开发表。","文章可以匿名投稿。","我不署名也能发表吗？"),
            ("我们要看一段比赛。","球拍由社团提供，不用自带。","球拍是得自己带吗？")]:
            mat={"mode":"预告","detail":first+last}
            draft=dict(body=first+"\n\n"+last)
            write=Mock(return_value={"question":wrong})
            result,trace=reader_question.apply(mat,draft,write=write)
            self.assertIs(result,draft)
            self.assertFalse(trace["adopted"])
            self.assertLessEqual(write.call_count,1)

    def test_question_adapter_route_can_be_verified_from_calls(self):
        sample=dict(focus=True,reader=True,copy={"body":"示例"},guidance={"reader_question":{"calls":1}},
                    calls=[dict(prompt=reader_question.INSTRUCTION,adapted=True,reader=True,focus=False)])
        args=dict(focus=True,weights=False,reader=True,question_weights=True)
        self.assertEqual(verify_route(sample,**args),0)
        for changed in [dict(reader=False),dict(calls=[]),dict(calls=sample["calls"]*2),
                        dict(calls=[dict(sample["calls"][0],adapted=False)]),
                        dict(calls=[dict(sample["calls"][0],prompt="其他任务")])]:
            with self.assertRaises(ValueError):
                verify_route(dict(sample,**changed),**args)
# Explicit role and ticket checks apply even when the provider changes.
class Admission(TestCase):
    def test_new_procedures_or_new_polarities_are_refused(self):
        for generated,actual in [
            ("换票入场","连看需凭第二场的票重新入场。"),("换票入场","同学们不需要换票入场。"),
            ("可以现场购票","暂不接受现场购票。"),("现场购票","团队如有需要才可现场购票。"),
            ("必须取票","可以取票或出示电子码。"),("持票入场","请刷卡入场。"),
            ("无需换票","必须先换票。"),("扫码签到","扫码签到仅限工作人员。"),
            ("扫码签到","志愿者到岗后扫码签到。"),("免费入场","未说明入场费。"),
            ("缴纳押金","不收取押金。"),("现场报名","是否现场报名另行通知。")]:
            with self.subTest(generated=generated,actual=actual):
                self.assertTrue(claim_check.issue(generated,actual))
        for generated,actual in [("换票入场","请同学们先换票入场。"),
                                 ("领取门票","入场前领取门票。"),("无需换票","当天无需换票。"),
                                 ("须先取票","观众须先取票。"),("可自行取票","观众可自行取票。")]:
            self.assertFalse(claim_check.issue(generated,actual),generated)

    def test_short_writer_gets_the_correct_reader_role(self):
        from model import line_edit, writing_lesson
        jobs=requests_for("campus")
        for key,expected in [("c07","观演"),("c05","征集")]:
            f=jobs[key]["facts"];sheet=line_edit.prepare(f,gd.public_lines(f["detail"]),"")
            self.assertEqual(writing_lesson.lens(f,sheet.rows,""),expected)
            prompt=writing_lesson.prompt(sheet,f,"")
            self.assertIn(writing_lesson.rules()[expected],prompt)
            self.assertNotIn("岗位",prompt)
        f=jobs["c07"]["facts"]
        raw=dict(title="辩论现场：手机静音与换票入场",body=[])
        draft,_,audit=line_edit.apply(line_edit.prepare(f,f["detail"],""),f,raw)
        self.assertNotIn("换票入场",draft.get("title",""))
        self.assertIn("票务或办理要求缺少原文依据",audit["reasons"])
