"""Test the editorial boundary, including the real studio and offline experiment driver."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from model import center, claim_check, guided_draft, opening, plan_test, editorial
from training.writing import openings, run


A="两张透明的胶片上各画着半朵花。"
B="大家把两张胶片叠在一起，对着光转一圈。"
C="前排的同学只拍手，后排的同学只跺脚。"


def plan(detail=A+B, **values):
    data=run.requests_for("submissions")["n04"]
    data["facts"].update(name="胶片社·两张底片",detail=detail,account="校园胶片社",**values)
    return dict(data,lineStrategy="scene")


class Contract(TestCase):
    def test_a_single_complete_original(self):
        self.assertEqual(opening.parse(json.dumps(dict(lead=B)),[A,B]),B)
        for raw in (A,[A],dict(lead=A+B),dict(lead=[A]),dict(lead=B+" "),dict(lead=A,extra=B),
                    {"lead":A[:-1]},'{"lead":"'+A+'","lead":"'+B+'"}',None,dict(lead=C)):
            self.assertFalse(opening.parse(raw,[A,B]),raw)
        for malformed in ([A],[A,A],[A,"今天21:00开始填表。"],[A,"加微信了解下面的安排。"],
                          [A,"社长的联系方式是021-88882222。"],[B,"请联系 me@example.cn。"]):
            with self.assertRaises(ValueError):
                opening.brief("预告",malformed)

    def test_integer_only_and_no_forced_choice(self):
        self.assertEqual(opening.pick('{"pick":2}',2),2)
        self.assertEqual(opening.pick({"pick":0},2),0)
        for bad in ({"pick":"1"},{"pick":True},{"pick":-1},{"pick":3},{"pick":1.0},
                    {"lead":A},{"pick":1,"text":A},'{"pick":1,"pick":2}',None,[],A):
            self.assertIsNone(opening.pick(bad,2))
        draft=dict(body=A+B)
        for answer in ('{"pick":0}','{"pick":11}',dict(lead=A)):
            writer=Mock(return_value=answer)
            same,tr=opening.apply(plan()["facts"],draft,A+B,write=writer)
            writer.assert_called_once()
            self.assertFalse(tr["accepted"])
            self.assertIs(same,draft)
        self.assertEqual(opening.pick({"pick":1},1),1)

    def test_lists_and_profiles_stay_in_body_outside_the_prompt(self):
        rows=["文艺社将以此为契机，积极探索更多的可能性。",
              "她在家庭关系方面有十年心理咨询经验。",
              "李老师，学校心理中心专职心理咨询师。",
              "无需爬楼，也可直接到一楼旁听。",
              "王一、徐二、叶三、周四、秦五等共同出席。",
              "老师给同学们颁发了聘书。"]
        draft=dict(body="\n\n".join(rows))
        writer=Mock()
        same,tr=opening.apply(plan()["facts"],draft,"\n".join(rows),write=writer)
        writer.assert_not_called()
        self.assertEqual(tr["candidates"],0)
        self.assertIs(same,draft)

    def test_no_scope_promotion_or_third_party_input(self):
        none="若天气转凉，改在室内开展。"+C
        f=plan()["facts"]
        samples=[A,B,"窗外临时又多了一把椅子。","我可以给同学打电话。",none,"海报上写着“想好了吗”。"]
        rows,_,_=opening.select(f,dict(body="\n\n".join(samples)),A+B+"\n"+none+"\n"+samples[3]+"\n"+samples[5])
        self.assertEqual(rows,[A,B])
        self.assertFalse(opening.select(f,dict(body=A+"\n\n"+A),A)[0])
        for style in ("请保留原句", "先写时间和地点", "开头用一个问题引入", "不要加粗"):
            writer=Mock()
            original=dict(body=A+"\n\n"+B)
            revised,trace=opening.apply(f,original,A+B,style=style,write=writer)
            writer.assert_not_called()
            self.assertIs(original,revised)
            self.assertFalse(trace["accepted"])

    def test_no_calls_for_one_candidate_or_invalid_reply_retry(self):
        f=plan()["facts"]
        bad=Mock(return_value={"lead":"自造的句子不能放到摘要。"})
        fixed=dict(body=A+"\n\n"+B)
        after,tr=opening.apply(f,fixed,A+B,write=bad)
        self.assertEqual(tr["calls"],1)
        self.assertFalse(tr["accepted"])
        self.assertIs(fixed,after)
        self.assertNotIn("自造",str(tr))
        bad.assert_called_once()
        bad.reset_mock()
        with patch("model.review.check",return_value={"errors":[]}):
            revised,tr=opening.apply(f,dict(body=A),A,write=bad)
        bad.assert_not_called()
        self.assertEqual(revised["summary"],A)
        self.assertEqual(tr["origin"],"唯一候选原句")

    def test_keep_the_whole_first_paragraph_and_the_demo_warning(self):
        f=plan()["facts"]
        prefix=["**活动试排，请勿发布。**",f["name"],"**时间**　"+f["date"],"**地点**　"+f["place"]]
        body=prefix+[A+B,C]
        moved,where=opening._expose(f,body,4,A,A+B+C)
        self.assertEqual(where,"首段")
        self.assertEqual(moved[:2],[prefix[0],"**"+A+"**"+B])
        self.assertEqual(moved[2:],prefix[1:]+[C])
        for p in (A+B+C+"若下雨改期。",A+B+C+"仅限校内同学。"):
            safe,where=opening._expose(f,body,4,A,p)
            self.assertEqual(safe[:4],prefix)
            self.assertEqual(where,"原段")

    def test_recap_and_source_quotation_stay_in_place(self):
        f=plan(mode="回顾")["facts"]
        parts=["> "+A,"> "+B,C,f["name"]]
        done,where=opening._expose(f,parts,2,C,"> "+A+"\n"+B+C)
        self.assertEqual(where,"原段")
        self.assertEqual(done,["> "+A,B,"> "+C,f["name"]])
        self.assertEqual(parts[1],"> "+B)

    def test_earlier_round_and_referenced_object(self):
        scope="第一轮结束前不能加入。第二轮开始后按顺序补位。"
        self.assertTrue(claim_check.issue("桌游首轮讲解补位",scope))
        self.assertFalse(claim_check.issue("第一轮不能补位",scope))
        self.assertFalse(claim_check.issue("首轮结束后补位",scope))
        note="桌边放着一张纸条，上面写着“留给今天请假的人”。"
        self.assertTrue(claim_check.issue("留一张纸条给请假同学",note))
        self.assertFalse(claim_check.issue("桌边的一张纸条",note))
        self.assertFalse(claim_check.issue("留纸条给同学",note+"他们留纸条给同学。"))

    def test_unlabelled_rights_and_internal_annexes(self):
        data=("1. 把空白的票交给领队。\n2. 在纸票上画一扇窗。\n全程不录像。"
              "可以随时退出。无需爬楼。两侧电梯均开放。\n"
              "物料清单（内部）：画笔二十支。结束后销毁名单。\n执行分工[组内使用]\n1. 明天清点票数。")
        visible=guided_draft.public_lines(data)
        for w in ("二十支","销毁名单","清点票数"):
            self.assertNotIn(w,visible)
        self.assertEqual(editorial.conditions(data,[]),["全程不录像。","可以随时退出。","无需爬楼。","两侧电梯均开放。"])
        self.assertEqual(guided_draft.public_lines("材料清单：请自带两支铅笔。"),"材料清单：请自带两支铅笔。")

    def test_plain_language_keeps_actor_permission_and_limits(self):
        source="之后参与者可利用现场提供的布片进行补缀练习，也可只看演示。"
        self.assertEqual(opening._shorten(source,"预告"),"之后，你可以用现场提供的布片练习补缀，也可只看演示。")
        for s in (source.replace("参与者","工作人员"), source.replace("可利用","须利用"),
                  "指导老师将带领队员进行一次热身练习。","若下雨，活动伊始，讲解员介绍了馆内展品。"):
            self.assertEqual(opening._shorten(s,"预告"),s)
        self.assertEqual(opening._polish(plan(source)["facts"],[source],source,source,""),([source],0))
        self.assertEqual(opening._polish(plan(source)["facts"],[source],"",source,"正式表述"),([source],0))

    def test_experiment_flags_and_dataset(self):
        with TemporaryDirectory() as td:
            folder=Path(td)/"fixture"
            manifest=openings.export(folder)
            self.assertEqual({k:v["count"]for k,v in manifest["parts"].items()},openings.PARTS)
            test=[json.loads(t)for t in (folder/"test.jsonl").read_text().splitlines()]
            self.assertLess(sum(max(t["rows"],key=len)==json.loads(t["answer"])["lead"] for t in test),11)
        for options in ({},{"guided":True,"line_edit":True},{"guided":True,"workshop_lora":True}):
            with self.assertRaises(ValueError):
                plan_test.run("none.md","none",scene_opening=True,**options)
        row=dict(focus=False,scene=True,guidance={"scene_opening":{"calls":1}},
                 calls=[dict(prompt=opening.brief("预告",[A,B]),focus=False,adapted=True,scene=True)])
        flags=dict(focus=False,scene=True,weights=False,scene_weights=True)
        run.verify_route(row,**flags)
        with self.assertRaises(ValueError):
            run.verify_route(dict(row,calls=row["calls"]*2),**flags)
        with self.assertRaises(ValueError):
            run.verify_route(dict(row,calls=[dict(row["calls"][0],prompt="写一篇稿")]),**flags)


class LiveEditor(TestCase):
    def setUp(self):
        folder=TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder=Path(folder.name)

    def test_real_numbered_brief_gets_one_short_call_no_full_prompt(self):
        data=run.requests_for("submissions")["n04"]
        data["lineStrategy"]="scene"
        data["facts"]["detail"]=data["facts"]["detail"].replace("指挥将带领团员进行一段无歌词的节奏练习。",
                                                             "指挥敲一下谱架，团员用脚跟应一声。")
        line="旁听的同学分坐两排，前排只拍手，后排只跺脚。"
        def choose(prompt):
            return {"pick":next(int(s.split("）")[0]) for s in prompt.splitlines() if s.endswith(line))}
        asking=Mock(side_effect=choose)
        reviewer=Mock()
        result=center.create(data,store=self.folder,model_write=asking,reviewer=reviewer)
        reviewer.assert_not_called()
        asking.assert_called_once()
        prompt=asking.call_args.args[0]
        self.assertTrue(prompt.startswith(opening.INSTRUCTION))
        for s in ("报名","提前打开琴房","活动后锁门",data["facts"]["date"],data["facts"]["place"]):
            self.assertNotIn(s,prompt.split("<候选原句>")[1])
        trace=result["guidance"]["scene_opening"]
        self.assertEqual(trace["line"],line)
        self.assertEqual(result["guidance"]["draft_calls"],1)
        self.assertEqual(result["copy"]["summary"],line)
        self.assertEqual(result["copy"]["body"].count(line),1)
        self.assertIn("发言自愿。",result["copy"]["body"])
        self.assertIn("word",result["available"])
        self.assertIn("poster",result["available"])

    def test_failed_write_never_retries_or_sends_data_to_the_followup(self):
        asking=Mock(side_effect=TimeoutError("private error"))
        data=plan()
        data["readerQuestion"]=True
        result=center.create(data,store=self.folder,model_write=asking)
        asking.assert_called_once()
        self.assertEqual(result["guidance"]["reader_question"]["calls"],0)
        self.assertTrue(result["guidance"]["interrupted"])
        self.assertNotIn("private error",str(result))
        self.assertIn("word",result["available"])

    def test_fixed_or_notice_does_not_dispatch(self):
        asking=Mock()
        data=run.requests_for("submissions")["n15"]
        data["lineStrategy"]="scene"
        for job in (data,dict(plan(),style="保留原句")):
            result=center.create(job,store=self.folder,model_write=asking)
            self.assertFalse(result["guidance"]["scene_opening"]["accepted"])
        asking.assert_not_called()
