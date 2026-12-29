"""Writing checks run without a model, a connected account or an actual student plan."""
import hashlib
import json
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import Mock, patch

from model import center, guided_draft, invitation as inv, lead, local_writer, story, workshop_copy
from training.workshop import invites, leads, compare_invites as bench, compare_leads as leadbench

ROOT=Path(__file__).resolve().parents[1]


def plan(name="folio/纸上工作坊.md"):
    f=center.extract((ROOT/"examples"/name).read_text(), False)
    f.update(mode="预告",confirmed=True,event_id="demo",review_mode="draft")
    f["detail"] += "\n10. 撤场：内部备注 联系人 13900000233。"
    return f


def text(**changes):
    return dict(dict(opening="“我真笨。”一句话，把来龙去脉都跳过去了。",
                     turn="有张纸，留给刚才省掉的那一段。",
                     front="挑一件最近想不通的事，留在 A4 纸上。想写就写，也可以画，或做成拼贴。",
                     back="纸传回来，翻到背面，换个角度再写一次。想象朋友也遇上这件事，或是想象一年后再回头看。"),**changes)


def lines(**edits):
    original = dict(opening="同一件小事，可以在纸上讲两次。",
                    turn="第二次动笔之前，读读三位同桌给你的留言。")
    return {**original, **edits}


class Invitations(TestCase):
    def setUp(self):
        self.f=plan()
        self.scene=story.spine(self.f)
        self.base=inv.material_copy(self.scene,workshop_copy.guided_outline(self.scene,story.outline(self.scene)))

    def check(self,answer):
        audit={"writing":{}}
        kept=inv.edit(self.scene,answer,self.base,audit)
        return kept,audit

    def test_invitation_is_a_real_rewrite(self):
        self.assertTrue(inv.eligible(self.scene))
        kept,log=self.check(text())
        self.assertEqual(kept,text())
        self.assertEqual(len(log["writing"]["adopted"]),4)
        self.assertEqual(log["restored_prose"],[])
        self.assertFalse(self.check(self.base)[1]["writing"]["adopted"])
        self.assertNotIn("？","".join(kept.values()))

    def test_prompt_excludes_other_examples_and_terms(self):
        msg=inv.prompt(inv.brief(self.scene))
        for word in ("我真笨","A4","拼贴","朋友","一年后","front","back"):
            self.assertIn(word,msg)
        for s in ("排练","校名","13900000233","我很失败",self.f["signup"],self.f["account"],"逆时针","3 轮","4 人"):
            self.assertNotIn(s,msg)
        with self.assertRaises(ValueError):
            inv.prompt(inv.brief(self.scene),"负责人 13900000233")
        self.assertFalse(inv.eligible(dict(self.scene,passing=["传给邻座。"])))
        self.assertFalse(inv.eligible(dict(self.scene,back="放进信封。")))

    def test_invalid_lead_cannot_leave_a_dangling_response(self):
        for line in ("活动排练时，有人总爱抢半拍。","同桌说过“我真笨”。","“我真笨。”这四个字。","“我真笨。”",
                     "“我真笨。”他还说了“再来一次”。","我很失败。","“我真笨。”报名即可。"):
            kept,log=self.check(text(opening=line))
            self.assertEqual(set(kept),{"front","back"},line)
            self.assertEqual(set(log["restored_prose"]),{"开场","图后"})
        for line in ("图后回答，慢慢聊。","完全匿名参加。","只有你能看这张纸。","自带纸和笔就行。","纸上有个13900000233。"):
            kept,log=self.check(text(turn=line))
            self.assertEqual(set(kept),{"front","back"},line)
            self.assertNotIn("13900000233",json.dumps(log,ensure_ascii=False))

    def test_choices_and_time_are_preserved(self):
        for line in ("写下最近想不通的一件事，A4 纸随你画。","在 A4 纸上写一写、画一画、做个拼贴。",
                     "在 A4 纸上写、画或拼贴最近想不通的事。再传给朋友。"):
            kept,_=self.check(text(front=line))
            self.assertEqual(set(kept),{"opening","turn","back"})
        for line in ("纸回到手里，请把这句话抄在背面。","在纸背面写一写，一年后再来领取，或想象请朋友代领。",
                     "翻到纸背面，写给一年后的自己，或让朋友写。","纸条留给明年拆开，再看看自己写了什么。"):
            kept,_=self.check(text(back=line))
            self.assertEqual(set(kept),{"opening","turn","front"})

    def test_bad_payload_and_private_metadata_do_not_escape(self):
        for candidate in (dict(text(),time="xx"),["写"],{},42,None):
            self.assertFalse(self.check(candidate)[0])
        for v in [None,False,4,[],{},'😀']:
            kept,_=self.check(text(back=v))
            self.assertNotIn("back",kept)

    def test_writer_never_changes_participation_or_media(self):
        source, log = {}, {}
        ask = Mock(return_value=lines())
        raw, anchor, who = story.compose(self.f, ask=ask, audit=log, pair_opening=True,
                                         sources=source, provider_name="其他写作模型")
        self.assertEqual(who, "其他写作模型")
        for field in ("创作", "翻面", "传阅", "活动信息"):
            self.assertEqual(source[field], "按材料整理")
        self.assertEqual(source["图后"], who)
        self.assertEqual(ask.call_count, 1)
        self.assertEqual(log["writing"]["version"], lead.VERSION)
        self.assertEqual(log["writing"]["adopted"], ["开场", "图后"])
        self.assertFalse(log["workshop_lora"])
        draft, trace = guided_draft.arrange(self.f, raw, anchor=anchor, inserted=True, invited=True)
        body = draft["body"]
        for field in [*lines().values(), self.f["signup"], self.f["date"], self.f["place"], anchor,
                      "同桌之间传阅", "请匿名留言", "不打分", "不外传", "可以只听", "材料由社团提供",
                      "逆时针传 3 轮", "A4", "拼贴", "一年后", "朋友"]:
            self.assertEqual(body.count(field), 1, field)
        self.assertLess(body.index(anchor), body.index("一年后"))
        self.assertNotIn("13900000233", body)
        self.assertIn("翻面", trace["order"])

    def test_preview_explains_visibility_before_the_first_action(self):
        f = dict(self.f, detail=self.f["detail"].replace("例如“我真笨”，试着把它还原成一件小事。",
                                "主持人以自身经历示范，如何把“我真笨”具体成一件小事。"))
        raw, anchor, _ = story.compose(f, local=False, pair_opening=True, audit={})
        draft,_ = guided_draft.arrange(f,raw,anchor=anchor,inserted=True,invited=True)
        text = draft["body"]
        for fact in ("可以只听","不外传","不打分","请匿名留言",anchor):
            self.assertEqual(text.count(fact),1)
        self.assertLess(text.index("可以只听"),text.index("主持人"))
        self.assertLess(text.index("不外传"),text.index("第一遍"))
        self.assertLess(text.index("请匿名留言"),text.index(anchor))
        self.assertLess(text.index("第一遍"),text.index("请匿名留言"))
        self.assertNotIn("不用署名",text)
        self.assertNotIn("全程匿名",text)
        self.assertNotIn("自愿传阅",text)

    def test_paper_statements_do_not_force_a_question_back_into_the_draft(self):
        answer=lines(opening="同一件小事，在一张纸上能讲两次吗？")
        audit={}
        base, _, _ = story.compose(self.f,ask=lambda _:answer,pair_opening=True,audit=audit)
        self.assertIn("开场",audit["writing"]["adopted"])
        self.assertIn("？",base["body"])
        for style in ["正文不用问句。","不要提问","全篇只用陈述句"]:
            audit={}
            raw, anchor, _ = story.compose(self.f, ask=lambda _:answer, style=style,
                                           pair_opening=True, audit=audit)
            draft,_ = guided_draft.arrange(self.f,raw,anchor=anchor,inserted=True,invited=True,style=style)
            self.assertNotIn("？",draft["body"])
            self.assertEqual(audit["writing"]["adopted"],[])
            for word in ("一年后","朋友","请匿名留言","不外传",anchor):
                self.assertIn(word,draft["body"])

    def test_conditional_rules_do_not_become_unconditional_consent(self):
        detail=self.f["detail"]
        self.assertTrue(story.shared_rules(detail))
        for source in (detail.replace("可以不分享","不可以不分享"),
                       detail.replace("可以不分享","仅旁听者才可以不分享"),
                       detail.replace("可以不分享","可以不分享，但必须发言"),
                       detail.replace("匿名留言。","匿名留言，也可以只传纸。")):
            self.assertFalse(story.shared_rules(source))

    def test_external_provider_never_uses_local_adapter(self):
        with patch.object(local_writer, "write_lead", side_effect=AssertionError()), \
             patch.object(local_writer, "write", side_effect=AssertionError()):
            draft, _, who = story.compose(self.f, ask=lambda _: lines(), audit={}, pair_opening=True,
                                          workshop_lora=True, provider_name="外接")
        self.assertEqual(who, "外接")
        self.assertIn(lines()["opening"], draft["body"])

    def test_pair_and_legacy_route_do_not_mix(self):
        with patch.object(local_writer, "available", return_value=True), \
             patch.object(local_writer, "workshop_ready", return_value=True), \
             patch.object(local_writer, "lead_ready", return_value=True), \
             patch.object(local_writer, "POLISH_ONLY", False), \
             patch.object(local_writer, "write_workshop", side_effect=AssertionError()), \
             patch.object(local_writer, "write_lead", return_value={"opening": "那件想不通的小事，可以讲两遍。"}) as w:
            info = {}
            story.compose(self.f, audit=info, pair_opening=True, workshop_lora=True)
            self.assertEqual(w.call_args.args[0], lead.focus_brief(self.scene))
            self.assertTrue(info["workshop_lora"])
            self.assertEqual(info["writing"]["version"], lead.FOCUS_VERSION)
            self.assertEqual(info["writing"]["adopted"], ["开场"])
            self.assertEqual(info["writing"]["fixed"], ["图后"])

    def test_one_sentence_keeps_public_material_and_never_rewrites_next_line(self):
        assignment = lead.one_brief(self.scene, "像写信")
        self.assertIn("三位同桌", assignment)
        self.assertIn("像写信", assignment)
        for word in ("13900000233", "我真笨", "五位同桌", "报名", "签到", "每接过"):
            self.assertNotIn(word, assignment)
        with self.assertRaises(ValueError):
            lead.one_brief(self.scene, "打电话 13900000233")
        for invalid in [
                None, lines(), {"opening": 99}, {"opening": "去教学楼找彗星吧。"},
                {"opening": "嘿，你也有想不通的时候？"}, {"opening": "同一张纸能治愈你。"},
                {"opening": "把想不通的事写两遍，再读读同桌给你的话。"},
                {"opening": "第一次落笔时，只准画让你最想不通的那件事。"},
                {"opening": "把想不通的事收进纸盒，改天再写。"},
                {"opening": "只敢画下那次不敢直视的遗憾。"},
                {"opening": "中间留了三位同桌，想邀你写两回。"},
                {"opening": "留个 13900000233 在纸上。"}, {"opening": lead.continuation(self.scene)}]:
            with self.subTest(invalid=invalid):
                log = {"writing": {"adopted": []}}
                self.assertEqual(lead.adopt_one(self.scene, invalid, {}, log), {})
                self.assertEqual(log["writing"]["fixed"], ["图后"])
                self.assertEqual(log["restored_prose"], ["开场"])
                self.assertNotIn("13900000233", json.dumps(log, ensure_ascii=False))

    def test_single_fallback_is_verbatim_and_is_not_model_credit(self):
        info, sources = {}, {}
        with patch.object(local_writer, "available", return_value=True), \
             patch.object(local_writer, "POLISH_ONLY", False), \
             patch.object(local_writer, "write", return_value={"opening": "先找五位同桌大声读一遍。"}) as writer:
            draft, _, who = story.compose(self.f, audit=info, sources=sources, pair_opening=True)
        self.assertEqual(writer.call_count, 1)
        self.assertEqual(info["writing"]["adopted"], [])
        self.assertEqual(who, "本地策划案改写")
        self.assertEqual(set(sources.values()), {"按材料整理"})
        self.assertIn(lead.continuation(self.scene), draft["body"])
        self.assertEqual(draft["body"].count("三位同桌"), 1)
        self.assertNotIn("五位同桌", draft["body"])

    def test_one_sentence_does_not_take_a_question_twice(self):
        scene = story.workshop_scene(plan("leaf/长文案策划样例.md"))
        self.assertTrue(lead.supports_one(scene))
        self.assertEqual(lead.continuation(scene), scene["intro"])
        text = {"opening": "书签上的纹路，来自叶子的哪一面？"}
        self.assertEqual(lead.check_one(scene, text), text)
        other = dict(scene, intro="你更喜欢银杏还是香樟？")
        self.assertRaises(ValueError, lead.check_one, other, text)
        self.assertFalse(lead.supports_one(dict(scene, intro="先观察一下。再看看。")))
        self.assertFalse(lead.supports_one(dict(scene, intro="")))
        self.assertFalse(lead.supports_one(None))

    def test_unverified_or_wrong_count_is_never_used(self):
        self.assertEqual(lead.handoff(self.scene), "三")
        for change in ("5 个人一桌", "7 个人一桌", "2 个人一桌"):
            p = dict(self.scene, passing=[s.replace("4 个人一桌", change) for s in self.scene["passing"]])
            self.assertFalse(lead.supported(p))
        for bad in ["五位同桌会留言。", "给三位同桌各写一句话。", "三位同桌会替你写好背面。",
                    "三位同桌轮流朗读你的留言。", "三位同桌会在背面写下留言。", "三位同桌各留三句话。",
                    "只有三位同桌能读到你的留言。", "三位同桌的留言能治愈你。", "三位同桌都会给你打气。",
                    "给13900000233打电话，三位同桌会留言。", "中间留了三位同桌，想邀你写两回。"]:
            log, src = {}, {}
            draft, _, _ = story.compose(self.f, ask=lambda _: lines(turn=bad), audit=log,
                                         pair_opening=True, sources=src)
            self.assertNotIn(bad, draft["body"], bad)
            self.assertNotIn(lines()["opening"], draft["body"])
            self.assertIn("三位同桌", draft["body"])
            self.assertEqual(log["restored_prose"], ["开场", "图后"])
            self.assertNotIn("13900000233", json.dumps(log, ensure_ascii=False))
            self.assertEqual(src["图后"], "按材料整理")

    def test_brief_contains_only_public_clues(self):
        job = lead.brief(self.scene, "直接说事")
        self.assertIn("三位同桌", job)
        self.assertIn("直接说事", job)
        for k in ("我真笨", "我很失败", "13900000233", "报名", self.f["account"], "五位同桌"):
            self.assertNotIn(k, job)
        with self.assertRaises(ValueError):
            lead.brief(self.scene, "联系 13900000233")
        for item in leadbench.build(new=True)[:3]:
            f, b = lead.paper_steps(item["scene"])
            self.assertIn(item["scene"]["front"].strip("。"), "".join(f))
            self.assertNotIn("拼贴", "".join(f))
            self.assertNotIn("一年后", "".join(b))

    def test_non_paper_has_no_table_and_preserves_all_steps(self):
        f = plan("leaf/长文案策划样例.md")
        scene = story.workshop_scene(f)
        self.assertEqual(lead.handoff(scene), "")
        pair = dict(opening="落叶两面，哪面更适合印书签？", turn="银杏和香樟都能试，先翻过来看看叶背。")
        self.assertEqual(lead.check(scene, pair), pair)
        self.assertNotIn("同桌", lead.brief(scene))
        draft, _, _ = story.compose(f, ask=lambda _: pair, audit={}, pair_opening=True)
        for row in scene["actions"]:
            self.assertEqual(draft["body"].count(row), 1)
        self.assertNotIn("翻面之前", draft["body"])

    def test_cli_comparison_and_studio_have_identical_writing_tasks(self):
        calls = []
        def ask(message):
            calls.append(message)
            return lines()
        with tempfile.TemporaryDirectory() as out:
            data = center.create(dict(facts=self.f, layout="letter", reader="yunfeng", guided=True,
                                      ai=True, paint=False, localWriter=False), model_write=ask,
                                 reviewer=lambda _: {}, store=Path(out))
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0], leadbench.build()[0]["prompt"])
            self.assertEqual(data["guidance"]["writing"]["adopted"], ["开场", "图后"])
            self.assertEqual(data["guidance"]["issues"], [])
            self.assertEqual(data["copy"]["body"].count(lines()["opening"]), 1)
            self.assertFalse(data["guidance"]["workshop_lora"])

    def test_unrelated_workshop(self):
        f=plan("leaf/长文案策划样例.md")
        scene=story.workshop_scene(f)
        self.assertTrue(inv.eligible(scene))
        good=dict(opening="落叶两面，哪面更适合印书签？",turn="银杏和香樟都能试，先翻过来看看叶背。",
                  front="选好叶子，给叶背滚墨，再把纹路压印到纸上。",
                  back="等墨迹干透，裁出一张书签，夹进书里。")
        self.assertEqual(inv.inspect(scene,good),{})
        self.assertIn("opening",inv.inspect(scene,dict(good,opening="要给同桌写一张明信片吗？")))
        self.assertIn("back",inv.inspect(scene,dict(good,back="等墨迹干透，裁叶子做成书签，夹进书里。")))
        self.assertIn("front",inv.inspect(scene,dict(good,front="请用剪刀把叶背裁好。")))
        self.assertNotIn("我真笨",inv.prompt(inv.brief(scene)))


class Bench(TestCase):
    def test_material_is_reproducible_and_independent(self):
        with tempfile.TemporaryDirectory() as folder:
            a,b=(Path(folder)/k for k in ("a","b"))
            self.assertEqual(invites.build(a),dict(train=48,valid=8,test=8))
            invites.build(b)
            rows=[]
            for p in a.glob("*.jsonl"):
                self.assertEqual(p.read_bytes(),(b/p.name).read_bytes())
                rows+=list(map(json.loads,p.read_text().splitlines()))
            for k in ("name","prompt","answer"):
                self.assertEqual(len(set(r[k] for r in rows)),64)
            for topic in ("我真笨","我很失败","银泉","浙江大学","银杏","紫金港"):
                self.assertNotIn(topic,str(rows))
            self.assertEqual(len(bench.build(extra=True)),6)

    def test_compare_rejects_mismatched_cases(self):
        with tempfile.TemporaryDirectory() as tmp:
            case=bench.build()[0]
            r=dict(id=case["id"],seed=42,s=json.dumps(text()),
                   prompt_hash=hashlib.sha256(case["prompt"].encode()).hexdigest())
            p=Path(tmp)/"base.jsonl"
            p.write_text(json.dumps(r))
            self.assertEqual(bench.compare([case],[p],[42])[p.name]["all"]["intact"],1)
            self.assertRaises(ValueError,bench.compare,[case],[p],[42,93])
            self.assertRaises(ValueError,bench.compare,[case],[p,p],[42])
            p.write_text(json.dumps(r)+"\n"+json.dumps(r))
            self.assertRaises(ValueError,bench.compare,[case],[p],[42])
            p.write_text(json.dumps(dict(r,prompt_hash="no")))
            self.assertRaises(ValueError,bench.compare,[case],[p],[42])
# Keep data integrity independent from the model, Metal, or the user's working corpus.
class LeadExercises(TestCase):
    def test_splits_and_prompts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "pairs"
            self.assertEqual(leads.build(root), dict(train=72, valid=12, test=12))
            all_rows = [json.loads(line) for f in root.glob("*.jsonl") for line in f.read_text().splitlines()]
            for key in ("name", "prompt", "answer"):
                self.assertEqual(len({row[key] for row in all_rows}), 96)
            tasks = leadbench.build() + leadbench.build(extra=True) + leadbench.build(new=True)
            self.assertEqual(len(tasks), 21)
            self.assertFalse({row["prompt"] for row in all_rows} & {case["prompt"] for case in tasks})
            for word in ("我很失败", "我真笨", "银泉", "心理健康协会", "紫金港", "两遍之间，隔着"):
                self.assertNotIn(word, str(all_rows))
            self.assertEqual(lead.handoff(leadbench.build(new=True)[0]["scene"]), "七")

    def test_singles_are_distinct_and_score_the_raw_opening_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "singles"
            self.assertEqual(leads.build(root, one=True), dict(train=72, valid=12, test=12))
            rows = [json.loads(line) for f in root.glob("*.jsonl") for line in f.read_text().splitlines()]
            self.assertTrue(all(set(json.loads(r["answer"])) == {"opening"} for r in rows))
            self.assertEqual(len({r["answer"] for r in rows}), 96)
            cases = leadbench.build(one=True) + leadbench.build(extra=True, one=True) + leadbench.build(new=True, one=True)
            self.assertFalse({r["prompt"] for r in rows} & {r["prompt"] for r in cases})
            self.assertTrue(all(r["prompt"].startswith(lead.ONE_INSTRUCTION) for r in cases))
            trial = cases[0]
            result = dict(id=trial["id"], seed=42, s=json.dumps({"opening": lines()["opening"]}),
                          prompt_hash=hashlib.sha256(trial["prompt"].encode()).hexdigest())
            self.assertTrue(leadbench.score(trial, result)["passed"])
            self.assertFalse(leadbench.score(trial, dict(result, s=json.dumps(lines())))["passed"])

    def test_complete_scoring_only_and_no_hindsight_rescue(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "base.jsonl"
            trial = leadbench.build()[0]
            result = dict(id=trial["id"], seed=42, s=json.dumps(lines()),
                          prompt_hash=hashlib.sha256(trial["prompt"].encode()).hexdigest())
            p.write_text(json.dumps(result))
            self.assertEqual(leadbench.compare([trial], [p], [42])[p.name]["paper"]["passed"], 1)
            p.write_text(json.dumps(dict(result, s='{"opening":"也许合适。"}')))
            self.assertEqual(leadbench.compare([trial], [p], [42])[p.name]["all"]["passed"], 0)
            self.assertRaises(ValueError, leadbench.compare, [trial, trial], [p], [42])
            self.assertRaises(ValueError, leadbench.compare, [trial], [p], [42, 93])
            p.write_text(json.dumps(dict(result, prompt_hash="wrong")))
            self.assertRaises(ValueError, leadbench.compare, [trial], [p], [42])

    def test_earlier_study_supports_compact_prompts(self):
        with tempfile.TemporaryDirectory() as folder:
            long, short = (Path(folder) / name for name in ("a", "b"))
            invites.build(long)
            invites.build(short, compact=True)
            for file in long.iterdir():
                initial, reduced = [list(map(json.loads, p.read_text().splitlines())) for p in (file, short / file.name)]
                self.assertEqual([r["answer"] for r in initial], [r["answer"] for r in reduced])
                self.assertTrue(all(len(a["prompt"]) > len(b["prompt"]) for a, b in zip(initial, reduced)))
