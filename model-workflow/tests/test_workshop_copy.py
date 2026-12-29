"""Exercise the public writing boundary without an API, private article or GPU."""
from pathlib import Path
import json
import tempfile
from unittest import TestCase
from unittest.mock import patch

from model import center, local_writer, plan_test, story, workshop_copy
from model import editorial, materials


ROOT = Path(__file__).resolve().parents[1]


def sample():
    plan = ROOT / "examples/folio/纸上工作坊.md"
    f = center.extract("\n".join(materials.pages(plan)), False)
    f.update(mode="预告",confirmed=True)
    f["detail"] += "\n9. 撤场：内部备注，联系人 13900000233。"
    return f


def proposal():
    return dict(opening="那张纸回到你手里，你会先看哪儿？",
                turn="同桌留的字，就在你的画旁边。",
                front="把最近想不通的一件事留在 A4 纸上。写几句、画一画，或做张拼贴。",
                back="纸传回来，翻到背面再写一遍。试着想象朋友遇到这件事，或是自己在一年后再看。",
                ending="纸的两面，说的是同一件事。")


def frame(**changes):
    data = dict(opening="假如朋友说“我真笨”，你会怎么回答？",
                turn="换成自己，你也可以慢慢想一想再回答。",
                ending="这张纸的背面，还有另一种写法。")
    return dict(data, **changes)


class WorkshopCopyTests(TestCase):
    def setUp(self):
        self.f = sample()
        self.scene = story.spine(self.f)
        self.original = story.first_pass(self.scene)

    def keep(self, **change):
        audit = {}
        out = story.keep_valid_prose(self.scene, dict(proposal(), **change), False, audit, directed=True)
        return out, audit

    def test_prompt_is_local_and_grounded(self):
        msg = workshop_copy.prompt(workshop_copy.brief(self.scene))
        self.assertIn("A4", msg)
        self.assertIn("另排", msg)
        for sensitive in ("13900000233", "联系人", "负责人", self.f["account"], self.f["place"],
                          self.f["signup"], "我真笨", "我很失败", "逆时针"):
            self.assertNotIn(sensitive, msg)
        incomplete = dict(self.scene,passing=["共同阅读一次。"])
        self.assertFalse(workshop_copy.brief(incomplete))
        missing = dict(self.scene,passing=[s.replace("3 轮","1 轮") for s in self.scene["passing"]])
        self.assertFalse(workshop_copy.brief(missing))

    def test_drop_unsupported_timeline_without_losing_front(self):
        values, audit = self.keep(back="在背面写给一年后的朋友，或等一年后再来领取。")
        self.assertEqual(values["front"], proposal()["front"])
        self.assertNotIn("领取", values["back"])
        self.assertIn("翻面", audit["restored_prose"])
        self.assertNotIn("领取", str(audit))
        self.assertTrue(audit["writing"]["issue"])

    def test_only_the_offending_slot_is_reverted(self):
        values, audit = self.keep(front="翻面后在 A4 纸上写出最近想不通的事，也可以画或拼贴。")
        self.assertEqual(values,dict(proposal(),front=self.original["front"]))
        self.assertEqual(audit["restored_prose"],["创作"])
        for bad in ("在 A4 纸上写最近的事，画画和拼贴都可以。", "写下最近想不通的事，再在纸上画或拼贴。",
                    "在 A4 纸上画最近想不通的事，可以写或拼贴，最后带回家。"):
            self.assertNotEqual(self.keep(front=bad)[0]["front"],bad)

    def test_no_fake_privacy_or_invented_end(self):
        for key,line in [("turn","纸上写的事，只有你自己能看到。"),
                         ("opening","这张纸会让你治愈吗？"),
                         ("turn","同桌会读你的纸，每个人必须轮流分享。"),
                         ("turn","你贴上贴纸，写了“同学，你很棒”。"),
                         ("turn","你见到的是同桌的留言，今晚来写几句。"),
                         ("ending","轮到你把纸再传出去。"),
                         ("ending","纸等着下一次的传阅。")]:
            values,audit = self.keep(**{key:line})
            self.assertNotIn(line,values.values())
            self.assertTrue({"开场","转折","收尾"}.issubset(audit["restored_prose"]))
            self.assertEqual(values["front"],proposal()["front"])
            self.assertEqual(values["back"],proposal()["back"])

    def test_untouched_frame_and_factual_slots(self):
        changed,log = self.keep()
        self.assertEqual(changed,proposal())
        self.assertEqual(log["restored_prose"],[])
        self.assertTrue(log["writing"]["shape"])
        self.assertNotIn("issue",log["writing"])
        with patch.object(local_writer,"write_workshop",side_effect=AssertionError()), \
             patch.object(local_writer,"write",side_effect=AssertionError()):
            sources={}
            draft,anchor,who = story.compose(self.f,ask=lambda m:frame(),sources=sources,
                                            audit={},workshop_lora=True,provider_name="外部适配")
        self.assertEqual(who,"外部适配")
        self.assertEqual(sources["活动信息"],"按材料整理")
        self.assertEqual(sources["传阅"],"按材料整理")
        self.assertEqual(sources["创作"],"按材料整理")
        self.assertEqual(sources["转折"],"外部适配")
        self.assertEqual(sources["翻面"],"按材料整理")
        self.assertIn("逆时针传 3 轮",draft["body"])
        self.assertIn(self.f["signup"],draft["body"])
        self.assertEqual(draft["body"].count(anchor),1)

    def test_duplicate_clauses_and_predictions(self):
        scene={"short":"体验","intro":"先找两块不同的材料。","actions":["把两块材料放在一起，看看边缘是否吻合。","在纸上描下轮廓。"]}
        self.assertTrue(workshop_copy.repeats("请你把两块材料放在一起。看看边缘！",scene["actions"]))
        self.assertFalse(workshop_copy.repeats("两块材料的边弯成了什么样？",scene["actions"]))
        for bad in ("两块材料严丝合缝地拼回原状。","今晚带上手机记录轮廓。","请把两块材料放在一起，看看边缘。",
                    "记得把修好的照片发群里。","这两块材料像极了犹豫不决的我们。"):
            with self.assertRaises(ValueError):
                workshop_copy.verify(scene,{"turn":bad},["turn"])

    def test_fixed_adapter_is_for_prose_only(self):
        with patch.object(local_writer,"available",return_value=True), \
             patch.object(local_writer,"workshop_ready",return_value=True), \
             patch.object(local_writer,"POLISH_ONLY",False), \
             patch.object(local_writer,"write",side_effect=AssertionError()), \
             patch.object(local_writer,"write_workshop",return_value=frame()) as adapted:
            log={}
            draft,_,who=story.compose(self.f,audit=log,workshop_lora=True)
            self.assertEqual(who,local_writer.WORKSHOP_PROVIDER)
            self.assertTrue(log["workshop_lora"])
            self.assertEqual(adapted.call_count,1)
            self.assertIn(frame()["turn"],draft["body"])
            self.assertNotIn("13900000233",adapted.call_args[0][0])
        with patch.object(local_writer,"workshop_ready",return_value=False), \
             patch.object(local_writer,"write_workshop",side_effect=AssertionError()):
            with self.assertRaises(ValueError):
                plan_test.run("not-used.md", "unused",guided=True,workshop_lora=True)

    def test_no_lora_on_rules_only_or_manual_reflow(self):
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(local_writer,"write",side_effect=AssertionError()), \
             patch.object(local_writer,"write_workshop",side_effect=AssertionError()):
            root=Path(tmp)
            info=center.create(dict(facts=self.f,localWriter=False,guided=True,workshopLora=True,
                                    reader="yunfeng",layout="letter"),store=root)
            report=json.loads((root/info["id"]/"审核.json").read_text())
            self.assertEqual(report["guidance"]["draft_calls"],0)
            self.assertFalse(report["guidance"].get("workshop_lora"))
            self.assertNotIn("13900000233",info["copy"]["body"])
            next_info=center.reflow(dict(id=info["id"],articleOnly=True),store=root)
            self.assertEqual(info["copy"], next_info["copy"])


class WorkshopFrameTests(TestCase):
    def setUp(self):
        self.f = sample()
        self.scene = story.spine(self.f)
        self.original = workshop_copy.guided_outline(self.scene, story.outline(self.scene))

    def keep(self, candidate):
        log = {"writing":{"adopted":[]}}
        kept = story.keep_frame(self.scene, candidate, self.original, log)
        return dict(self.original, **kept), log

    def test_small_brief_and_sourced_hypothetical(self):
        points = workshop_copy.angles(self.scene)
        msg = workshop_copy.frame_prompt(points)
        self.assertIn("假如朋友对你说“我真笨”", msg)
        self.assertIn("纸的背面", msg)
        for token in ("我很失败", "13900000233", "贴纸", self.f["signup"], self.f["account"], "逆时针", "轮流"):
            self.assertNotIn(token, msg)
        self.assertFalse(workshop_copy.angles(dict(self.scene, passing=["传过一回。"])))
        with self.assertRaises(ValueError):
            workshop_copy.frame_prompt(dict(points, 变化="联系人 13900000233"))

    def test_supplied_actions_and_verified_parts_survive_a_bad_ending(self):
        for bad in ("一年后凭纸回来领取作品。", "这张纸写的只有自己看得见。", "把纸交给老师点评。", "把纸上的事写成回信。", "纸条上多了一句“我们永远陪你”。"):
            rows, log = self.keep(frame(ending=bad))
            self.assertEqual(rows["opening"], frame()["opening"])
            self.assertEqual(rows["turn"], frame()["turn"])
            self.assertEqual(rows["ending"], self.original["ending"])
            self.assertEqual(log["restored_prose"], ["收尾"])
            self.assertEqual(log["writing"]["adopted"], ["开场","转折"])
            self.assertNotIn(bad, str(log))
            self.assertEqual(rows["front"], self.original["front"])
            self.assertEqual(rows["back"], self.original["back"])

    def test_one_wrong_speaker_or_false_rule(self):
        for bad in ("朋友说“我很失败”，你会怎么答？", "你记得自己说“我真笨”的那一天吗？", "朋友说“我真笨”，你为什么不去报名？"):
            rows, log = self.keep(frame(opening=bad))
            self.assertEqual(rows["opening"],self.original["opening"])
            self.assertEqual(log["restored_prose"], ["开场"])
        for bad in ("你可以自己收好，不用给同桌看。","你自己也要轮流分享。", "你也可以自己一个人，不用交给别人看。",
                    "试着把这句话，换成你对自己说。","这句话，也说给自己听。"):
            rows, log = self.keep(frame(turn=bad))
            self.assertNotIn(bad,rows.values())
            self.assertEqual(log["restored_prose"], ["转折"])

    def test_wrong_shape_cannot_replace_body(self):
        for answer in (frame(back="写给朋友，再传一轮。"), {"body":"出发！"}, 42, []):
            result, log = self.keep(answer)
            self.assertEqual(result,self.original)
            self.assertFalse(log["writing"]["shape"])
            self.assertEqual(log["writing"]["adopted"],[])
        same = {k:self.original[k] for k in story.BRIDGE}
        self.assertEqual(self.keep(same)[1]["writing"]["adopted"],[])

    def test_public_copy_preserves_rights_with_bad_external_output(self):
        from model import guided_draft
        f = dict(self.f,past_event=True,event_id='paper-test',review_mode='draft')
        f["detail"] = f["detail"].replace("例如“我真笨”，试着把它还原成一件小事。",
                                         "主持人以自身经历示范，如何把“我真笨”具体成一件小事。")
        audit, src = {}, {}
        raw, anchor, who = story.compose(f, ask=lambda _:frame(ending="必须再传一轮纸。"), audit=audit,
                                         sources=src,provider_name="测试模型")
        self.assertEqual(who,"测试模型")
        self.assertEqual(src["收尾"],"按材料整理")
        self.assertEqual(src["创作"],"按材料整理")
        body = guided_draft.arrange(f,raw,anchor=anchor,inserted=True)[0]["body"]
        for word in ("A4","写下来","画出来","拼贴","背面","朋友","一年后","逆时针传 3 轮",
                     "不点名","同桌之间传阅","不打分","不外传","可以只听",f["date"],f["signup"]):
            self.assertIn(word,body)
        for word in ("？","我真笨","请匿名留言",anchor,"材料由社团提供"):
            self.assertEqual(body.count(word),1,(word,body))
        self.assertNotIn("必须再传",body)
        self.assertLess(body.index("同桌之间传阅"),body.index("主持人"))
        self.assertLess(body.index("主持人"),body.index("A4"))
        self.assertLess(body.index("A4"),body.index(anchor))
        self.assertLess(body.index(anchor),body.index("一年后"))
        self.assertNotIn("13900000233",body)

    def test_framing_does_not_import_a_different_clubs_example(self):
        scene = dict(short="印叶子",intro="从银杏和香樟叶里挑一片，观察叶背上的纹路。",
                     actions=["给叶背滚墨，把它压印到纸上。", "等墨迹干了，裁成书签，夹进书里。"])
        self.assertNotIn("朋友",workshop_copy.frame_prompt(workshop_copy.angles(scene)))
        base = workshop_copy.guided_outline(scene,story.outline(scene))
        self.assertEqual("".join(base.values()).count("？"),1)
        result = story.keep_frame(scene,frame(),base,{"writing":{}})
        self.assertFalse(result)
        for wrong in ("等墨干了，那片叶子能变成书签，夹在书里。","把落叶剪成书签，留在书页里。"):
            result = story.keep_frame(scene,dict(base,ending=wrong),base,{"writing":{}})
            self.assertFalse(result)
        good = dict(base, ending="印了叶脉的纸，正好夹进书里。")
        self.assertEqual(story.keep_frame(scene,good,base,{"writing":{}}),good)

    def test_polish_is_anchored_and_no_extra_calls(self):
        prompts = []
        def edit(msg):
            prompts.append(msg)
            return frame(ending="想写给朋友的那句，纸的背面也一样。")
        audit, sources = {}, {}
        draft, _, _ = story.compose(self.f, ask=edit, audit=audit, sources=sources)
        self.assertEqual(len(prompts), 1)
        self.assertEqual(audit["writing"]["adopted"], ["开场","转折"])
        self.assertEqual(audit["restored_prose"], ["收尾"])
        self.assertIn("润色", audit["writing"]["task"])
        self.assertIn(self.original["ending"],prompts[0])
        self.assertIn(self.original["ending"],draft["body"])
        self.assertNotIn("也一样",draft["body"])
        for item in (self.f["date"],self.f["signup"],"13900000233","A4","我很失败"):
            self.assertNotIn(item,prompts[0])

    def test_unseen_cue_only_changes_when_the_material_allows_it(self):
        for cue in ("我还是做不到","我总觉得自己不够好"):
            f=dict(self.f,detail=self.f["detail"].replace("我真笨",cue))
            scene=story.spine(f)
            self.assertTrue(workshop_copy.can_polish(scene))
            raw=workshop_copy.guided_outline(scene,story.outline(scene))
            self.assertIn(cue,raw["opening"])
            self.assertNotIn("我真笨",str(raw))
            self.assertIn("朋友",raw["opening"])
            self.assertFalse(workshop_copy.can_polish(dict(scene,cue="")))
            self.assertFalse(workshop_copy.can_polish(dict(scene,back="任选一个题目，写在纸背面。")))
            self.assertFalse(workshop_copy.can_polish(dict(scene,passing=["每桌只读一次。"])))


class WorkshopExperimentTests(TestCase):
    def test_no_test_labels_in_training(self):
        from training.workshop import prepare
        first = list(prepare.exercises())
        second = list(prepare.frame_exercises())
        self.assertEqual([sum(s==k for s,*_ in second) for k in ("train","valid","test")],[36,6,6])
        self.assertEqual({n:s for s,n,_,_ in first},{n:s for s,n,_,_ in second[:len(first)]})
        self.assertEqual(len({p for _,_,p,_ in second}),len(second))
        for _,_,prompt,answer in second:
            self.assertEqual(set(json.loads(answer)),set(story.BRIDGE))
            self.assertFalse(any(k in prompt+answer for k in ("我很失败","我真笨","纸上工作坊","心协","问卷星")))

    def test_paired_scores_require_identical_tasks_and_seeds(self):
        from training.workshop import score_frames
        import hashlib
        data = {"活动":dict(id="活动",scene=story.spine(sample()),prompt="写稿")}
        digest=hashlib.sha256("写稿".encode()).hexdigest()
        record = dict(id="活动",seed=42,prompt_hash=digest,s=json.dumps(frame()))
        with tempfile.TemporaryDirectory() as root:
            a,b=Path(root)/"a",Path(root)/"b"
            a.write_text(json.dumps(record))
            b.write_text(json.dumps(dict(record,s="invalid")))
            result=score_frames.compare(data,[a,b])
            self.assertEqual(result["a"]["stats"]["adopted"],[3,3])
            self.assertEqual(result["b"]["stats"]["adopted"],[0,3])
            for change in [dict(seed=43),dict(prompt_hash="wrong")]:
                b.write_text(json.dumps(dict(record,**change)))
                with self.assertRaises(ValueError):
                    score_frames.compare(data,[a,b])
