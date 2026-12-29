"""Plain drafts, guided editing and the one-line writing contract. Offline, no weights."""
import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from model import center, drafts, editorial, guided_draft, lead, local_writer, reader_copy, story
from training.workshop import compare_leads


def event(*rows, name="校园电台招新", mode="预告"):
    f = dict(account="小站", name=name, date="2030 年 3 月 8 日 15:00",
             place="一号楼 501", confirmed=True, mode=mode,
             detail="\n".join(rows), event_id="reader", demo=True, credits={})
    if mode == "预告":
        f["signup"] = "填写社团主页的招新表。"
    return f


def local(f, layout="letter", write=None):
    copy = drafts.normalize(f, dict(body=drafts.local_body(f)), [])
    return guided_draft.arrange(f, copy, material_layout=layout, write=write)


class FromMaterial(TestCase):
    flat = "本次活动旨在招募更多热爱广播的同学，丰富校园文化生活。"
    sound = "带上一段想听的校园声音，也可以现场录。"
    cut = "两人共用一副耳机，把一段采访剪到 30 秒，试着配上自己的开场白。"

    def test_highlight_a_real_action_once(self):
        f = event(self.flat, self.sound, self.cut, "不需要剪辑经验。可只来旁听。",
                  "工作人员分工：检查设备，发放签到表。")
        out, trace = local(f)
        self.assertTrue(trace["reader"]["featured"])
        self.assertFalse(trace["added_lead"])
        self.assertEqual(trace["reader"]["removed"], 1)
        self.assertEqual(out["summary"], self.cut)
        self.assertEqual(out["body"].count(self.cut), 1)
        self.assertLess(out["body"].index(self.cut), out["body"].index(f["date"]))
        self.assertIn(self.sound, out["body"])
        self.assertIn("可只来旁听。", out["body"])
        self.assertIn("把一段采访剪到 30 秒", out["title_options"][0])
        self.assertEqual(out["poster"].splitlines()[1], "把一段采访剪到 30 秒")
        self.assertNotIn(self.flat, out["body"])
        self.assertNotIn("签到表", str(out))
        self.assertEqual(f["detail"].splitlines()[0], self.flat)

    def test_only_pure_purpose_lines_can_go(self):
        for s in ["为提升体验，需自备工具，特举办本次活动。", "为促进交流，仅限本院同学报名，特举办本次活动。",
                  "为提高阅读质量，请带一本原版书，特开展本次活动。", "为丰富同学们的校园生活，3 月开放登记，特举办本次活动。",
                  "为了让每个人都能参加，这次先开放 30 个名额。"]:
            out, log = local(event(s, self.cut))
            self.assertIn(s, out["body"])
            self.assertFalse(log["reader"]["removed"])
        out, _ = local(event(self.flat))
        self.assertIn(self.flat, out["body"])
        f = event(self.flat, self.cut)
        f["required"] = [self.flat]
        self.assertIn(self.flat, local(f)[0]["body"])

    def test_guides_and_rain_cautions_come_first(self):
        f = event("沿着湖边走一圈，对照记录卡认一认鸟叫声。遇到大雨活动取消，出发前一小时在主页通知。",
                  "不需要带望远镜。", name="听鸟散步")
        f["signup"] = "无需报名，直接到场。"
        out, trace = local(f, "guide")
        self.assertFalse(trace["reader"]["featured"])
        for part in ["遇到大雨", f["signup"], f["date"]]:
            self.assertLess(out["body"].index(part), out["body"].index("湖边"))
        self.assertIn("湖边", out["summary"])

    def test_recap_picks_process_not_housekeeping(self):
        start = "先用一张底片洗两张照片，各用不同的曝光时间。"
        focus = "两张照片并排挂上晾片绳，大家比较了树影深浅。"
        tail = "活动最后，同学们清洗相纸夹并收好药盘。"
        f = event("为增进同学们的交流，本次开放日圆满结束。", start, focus, tail,
                  name="暗房开放日回顾", mode="回顾")
        out, trace = local(f, "album")
        self.assertEqual(out["title"], f["name"])
        self.assertEqual(out["summary"], focus)
        self.assertLess(out["body"].index(start), out["body"].index(focus))
        self.assertIn("> "+focus, out["body"])
        self.assertNotIn("> "+tail, out["body"])
        self.assertNotIn("报名", out["poster"])
        self.assertFalse(trace["reader"]["featured"])

    def test_move_keeps_both_addresses_and_exemption(self):
        update = "原定在东区 101 的读剧会改至一号楼 501，时间不变。"
        note = "已报名的同学无需重新登记。"
        f = event(update+note, name="读剧会场地调整", mode="通知")
        out, _ = local(f, "guide")
        self.assertEqual(out["summary"], update)
        self.assertEqual(out["body"].count(update), 1)
        self.assertIn(note, out["body"])
        self.assertLess(out["body"].index(f["date"]), out["body"].index(update))

    def test_no_voice_on_authored_text_or_forms(self):
        f = event(self.sound, self.cut)
        orig = drafts.normalize(f, dict(title="来听听", summary="这行保持不动。",
                                          body="## 一段声音\n\n"+self.cut+"\n\n"+self.sound), [])
        saved = deepcopy(orig)
        out, log = guided_draft.arrange(f, orig)
        self.assertNotIn("reader", log)
        self.assertEqual(orig, saved)
        self.assertEqual(out["summary"], orig["summary"])
        self.assertEqual(out["title"], orig["title"])
        self.assertIn("## 一段声音", out["body"])
        self.assertFalse(local(event("## 录一段声音", self.sound, self.cut))[1]["reader"]["featured"])

    def test_public_prompt_keeps_assignment_private_and_avoids_two_leads(self):
        messages = []
        def read(prompt):
            messages.append(prompt)
            return {"lead": "共用一副耳机时，你会先留哪段声音？"}
        f = event(self.flat, self.sound, self.cut, "负责人电话 13900000000。")
        out, trace = local(f, write=read)
        self.assertTrue(trace['added_lead'])
        self.assertFalse(trace["reader"]["featured"])
        self.assertTrue(out["summary"].startswith("共用"))
        self.assertEqual(out["body"].count(self.cut), 1)
        self.assertIn("切入细节", messages[0])
        self.assertIn(self.cut, messages[0])
        self.assertNotIn("13900000000", str(messages))
        self.assertNotIn("13900000000", str(out))

    def test_real_export_marks_source_not_model(self):
        f = event(self.flat, self.sound, self.cut)
        with TemporaryDirectory() as folder:
            out = center.create(dict(facts=f, localWriter=False, layout="letter",
                                     reader="club", guided=True), store=Path(folder))
            self.assertEqual(out["paragraphSources"]["导语"], "活动材料原句")
            self.assertEqual(out["guidance"]["issues"], [])
            self.assertIn("带图", "".join(p.name for p in (Path(folder)/out["id"]).glob("*.docx")))


class Observation(TestCase):
    def setUp(self):
        self.inputs = {k:v for k,v in compare_leads.held_out()}

    def test_unconfirmed_results_and_new_details_stay_out(self):
        for name, row in [("织带", "这招能做出彩虹手环。"),
                          ("织带", "双手拉长编织好的弹力手环。"),
                          ("同一盏灯", "纸杯一移，墙上影子怎么少了一道？"),
                          ("敲杯", "水少的那只杯子，敲起来声音更高。"),
                          ("停格", "木偶手臂上移时，相机每拍一次。")]:
            scene = self.inputs[name]
            self.assertRaises(ValueError, lead.check_one, scene, {"opening": row})
            self.assertRaises(ValueError, lead.check, scene, {"opening": row, "turn": "你想试试吗？"})
        for name, row in [("敲杯", "两只杯子，音高有什么不同？"),
                          ("合奏", "你听，第二个声部何时加入？"),
                          ("配字幕", "采访里，哪一段话需要暂停才能读完？")]:
            self.assertEqual(lead.check_one(self.inputs[name], {"opening":row}), {"opening":row})

    def test_current_exercises_match_the_writer(self):
        tasks = compare_leads.build(focus=True, held=True)
        self.assertEqual(len(tasks), 16)
        for row in tasks:
            if "actions" in row["scene"]:
                self.assertEqual(row["prompt"], lead.look_brief(row["scene"]))
            else:
                self.assertEqual(row["prompt"], lead.focus_brief(row["scene"]))
        f = event("两只杯子的水位不同。", "1. 用筷子分别轻敲杯沿。", "2. 对比两只杯子发出的音高。",
                  name="听觉工作坊")
        scene = story.workshop_scene(f)
        self.assertRaises(ValueError, lead.look_brief, scene, "联系电话 13900000000")
        audit = {}
        with patch.object(local_writer,"available",return_value=True), \
             patch.object(local_writer,"POLISH_ONLY",False), \
             patch.object(local_writer,"write",return_value={"opening":"两只杯子，音高有什么不同？"}) as call:
            draft, _, _ = story.compose(f, audit=audit, pair_opening=True)
        call.assert_called_once_with(lead.look_brief(scene))
        self.assertEqual(audit["writing"]["adopted"],["开场"])
        self.assertEqual(audit["writing"]["fixed"],["图后"])
        self.assertEqual(draft["body"].count(scene["intro"]), 1)

    def test_roles_in_a_written_prompt_are_not_assignments(self):
        scene = self.inputs["辩论"]
        self.assertIn("主持人或计时员", scene["back"])
        acts, _, _ = editorial.analyze("1. 主持人提前准备好计时器。\n2. 翻面写下如果是主持人或计时员，会怎样讲述。")
        self.assertEqual(len(acts), 1)
        self.assertIn("计时员", acts[0][1])

    def test_one_genuine_topic_and_no_extra_round_or_forced_reading(self):
        scene = self.inputs["辩论"]
        valid = {"opening":"那场自由辩论，可以在纸上讲两遍。"}
        self.assertEqual(lead.check_focus(scene, valid), valid)
        for proposal in ["那次拿不准的选择，值得从两个方向讲。", "在纸上讲完辩论，再用同一件事讲两遍。",
                         "那场辩论，我们想听你讲两个版本。"]:
            self.assertRaises(ValueError, lead.check_focus, scene, {"opening":proposal})
class ReviewCost(TestCase):
    def test_only_unambiguous_id_spaces_and_echo_are_normalized(self):
        from model import guidance
        packet = dict(blocks={"时地":[], "正文1":[]},policy={"sample":"两个人共用一副耳机，试着剪一段采访。"})
        log = {}
        reply = {"order":["时地","正文 1"], "emphasis":"正文　1", "lead":"两个人共用一副耳机"}
        observed = guidance.normalize_choices(packet, reply, log)
        self.assertEqual(observed,{"order":["时地","正文1"], "emphasis":"正文1", "lead":""})
        self.assertEqual(log, dict(spacing=True, kept_source=True))
        self.assertEqual(reply["order"][1], "正文 1")
        for changed in ["一副耳机，试着剪一段采访。", "两个人共用两副耳机", "新成员会收到一副耳机。"]:
            self.assertEqual(guidance.normalize_choices(packet, dict(lead=changed), {})["lead"], changed)
        packet["blocks"]["正文 1"] = []
        self.assertEqual(guidance.normalize_choices(packet, {"order":["正文　1",{},23]}, {})["order"],
                         ["正文　1",{},23])

    def test_no_second_request_for_quoting_an_existing_sentence(self):
        f = event("带上一段想听的校园声音，也可以现场录。", "两个人共用一副耳机，试着剪一段采访。")
        calls=[]
        def answer(prompt):
            calls.append(prompt)
            return dict(order=["时地","正文 1","报名"],lead="两个人共用一副耳机")
        draft, log = local(f,write=answer)
        self.assertEqual(len(calls),1)
        self.assertFalse(log["added_lead"])
        self.assertEqual(draft["body"].count("两个人共用一副耳机"),1)
        self.assertTrue(log["stages"][0]["kept_source"])

    def test_private_staff_and_style_notes_are_outside_writing_and_review(self):
        from model import studio
        f = event("用同一段录音做两版开场。请携带身份证原件入场。",
                  "工作人员分工：联系 13900000000。把签收表送到实验楼。",
                  "内部备注：ops@example.com")
        f["signup"] = "以确认短信为准，联系电话 13900000001。"
        req = studio.request(f)
        before = deepcopy(req)
        safe = studio.prompt(guided_draft.writer_input(req))
        self.assertEqual(req,before)
        self.assertIn("请携带身份证原件入场", safe)
        self.assertNotIn("1390000", safe)
        self.assertNotIn("签收表", safe)
        answers=[]
        def writer(prompt):
            answers.append(prompt)
            return dict(body="用同一段录音做两版开场。请携带身份证原件入场。", title="先来试试录音")
        def reviewer(prompt):
            answers.append(prompt)
            return {}
        with TemporaryDirectory() as d:
            result=center.create(dict(facts=f, guided=True, style="语气直接。\n内部备注：私发 13900000002"),
                                 model_write=writer,reviewer=reviewer,store=Path(d))
        self.assertIn("语气直接", answers[0])
        self.assertNotIn("确认短信", answers[0])
        self.assertIn("系统负责补入", answers[0])
        self.assertNotIn("1390000", str(answers))
        self.assertNotIn("ops@", str(answers))
        self.assertIn(f["signup"], result["copy"]["body"])
        self.assertNotIn("13900000000", str(result["copy"]))
        self.assertNotIn("签收表", str(result["copy"]))
        self.assertEqual(result["guidance"]["issues"],[])
