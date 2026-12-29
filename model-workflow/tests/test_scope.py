"""Short previews must preserve the choices, demonstrations and division of work in public copy."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from model import center, drafts, guidance, guided_draft, lead, local_writer, reader_line, story
from training.workshop import assess_passages, contrast_passages

ROOT = Path(__file__).resolve().parents[1]


def sample(detail):
    return dict(account="演示社团", name="艺术体验课", date="2031 年 3 月 2 日",
                place="二号楼", detail=detail, mode="预告", signup="社团主页报名。",
                event_id="test", confirmed=True, demo=True, credits={})


class ReaderScope(TestCase):
    def test_pick_one_is_not_a_comparison_and_vice_versa(self):
        source="从壁报和年册里挑一张照片，沿着照片的外边画线。"
        self.assertIn("选一样",reader_line.boundaries(source))
        self.assertTrue(reader_line.changes_choice("壁报和年册有什么不同？",source))
        self.assertFalse(reader_line.changes_choice("你想选哪张照片？",source))
        both=source+"画完对照两个版本，看看区别。"
        self.assertFalse(reader_line.single_pick(both))
        self.assertFalse(reader_line.changes_choice("两个版本的区别是什么？",both))
        self.assertFalse(reader_line.changes_choice("同一束光，两种颜色有何不同？","对照两种颜色的亮度。"))

    def test_no_new_helper_or_assignment(self):
        source="每人选一种馅料，用面点老师准备好的面团包一只包子。"
        for claim in ("志愿者会协助你联系老师。","同班同学一起来做。","其他同学会帮忙看管炉火。",
                      "由学长示范如何和面。","安排一位摄影师记录过程。"):
            self.assertTrue(reader_line.changes_choice(claim,source),claim)
        self.assertFalse(reader_line.changes_choice("同学们，想包哪种馅？",source))
        self.assertFalse(reader_line.changes_choice("志愿者来帮忙。",source+"志愿者协助。"))

    def test_demonstration_and_senses(self):
        source="讲解员现场示范如何读出古币上的文字。"
        self.assertIn("示范",reader_line.boundaries(source))
        self.assertTrue(reader_line.changes_choice("来试试辨认古币上的文字。",source))
        self.assertFalse(reader_line.changes_choice("一起来看讲解员的示范。",source))
        self.assertFalse(reader_line.changes_choice("来试试辨认古币。",source+"大家练习辨认古币。"))
        self.assertTrue(reader_line.changes_choice("听听花纹的细节。","将窗花贴在白墙上，观察花纹细节。"))
        self.assertFalse(reader_line.changes_choice("听听录音里的故事。","看照片并播放当时的录音。"))

    def test_same_checks_for_captions_and_proposed_prose(self):
        f=sample("每人挑一幅喜欢的画，自己做一张书签。")
        claim="志愿者会帮你把书签送给同学。"
        packet={"title":f["name"],"kind":"预告","policy":{},"blocks":{"正文1":[f["detail"]]}}
        self.assertIn("分工",guidance.check_lead(packet,claim))
        prompt=guided_draft.writer_input(dict(input=dict(facts=f),rules=[]))
        self.assertIn("只选一样",str(prompt["rules"]))
        clean=drafts.normalize(f,dict(body=drafts.local_body(f)),[])
        bad=dict(clean,body=clean["body"]+"\n\n"+claim)
        recovered,issues=guided_draft.guard_copy(f,bad)
        self.assertIn("body",issues)
        self.assertEqual(recovered["poster"],clean["poster"])
        self.assertNotIn(claim,recovered["body"])

    def test_the_four_style_examples_obey_their_own_constraints(self):
        scene = dict(front="", kind="故事", cue="",
                     passing=["3 个人一桌，纸顺时针传 2 轮。","每接过一张纸，贴一枚贴纸，给那位同学留一句话，不用署名。"],
                     back="在纸背面写下如果是同桌或老师，会怎样讲述。")
        for _, label, line in lead._EXAMPLES:
            material = dict(scene, front="在纸上写下或画出一件与"+label+"有关的事。")
            self.assertEqual(lead.check_focus(material, {"opening":line}),{"opening":line})
        self.assertTrue(lead.ungrounded("不准写在背面。",""))
        self.assertFalse(lead.ungrounded("那次拿不准的选择。",""))

    def test_real_craft_prompt_and_intact_fallback(self):
        f=center.extract((ROOT/"examples/leaf/长文案策划样例.md").read_text(),False)
        f.update(mode="预告",confirmed=True,event_id="test",demo=True,credits={})
        scene=story.workshop_scene(f)
        old="银杏叶的纹路，和香樟叶的叶背有什么不同？"
        self.assertNotIn("有什么不同",lead.scoped_brief(scene))
        self.assertIn("只选一样",lead.scoped_brief(scene,single=False))
        self.assertRaises(ValueError,lead.check_one,scene,{"opening":old})
        audit={}
        with patch.object(local_writer,"available",return_value=True), \
                patch.object(local_writer,"POLISH_ONLY",False), \
                patch.object(local_writer,"write",return_value={"opening":old}) as call:
            drafted,_,_=story.compose(f,audit=audit,pair_opening=True)
        call.assert_called_once_with(lead.scoped_brief(scene))
        self.assertNotIn(old,drafted["body"])
        self.assertEqual(audit["restored_prose"],["开场"])
        self.assertEqual(audit["writing"]["adopted"],[])
        self.assertIn("叶背",drafted["body"])

    def test_short_summary_includes_what_will_happen(self):
        f=sample("两只杯子的水位不同。\n1. 用筷子分别轻敲杯沿。\n2. 对比两只杯子发出的音高。")
        text,_,_=story.compose(f,local=False,audit={},pair_opening=True)
        self.assertEqual(text["summary"],"两只杯子的水位不同。用筷子分别轻敲杯沿。对比两只杯子发出的音高。")
        self.assertEqual(text["body"].count("用筷子"),1)


class FieldContrast(TestCase):
    def test_two_distinct_briefs_per_new_case(self):
        cases=contrast_passages.build()
        self.assertEqual(len(cases),36)
        self.assertEqual(len({x["source"] for x in cases}),18)
        for first,second in zip(cases[0::2],cases[1::2]):
            self.assertEqual(first["source"],second["source"])
            self.assertNotEqual(first["prompt"],second["prompt"])
            self.assertNotIn("其他人怎么帮忙",second["prompt"])
            self.assertNotIn("看或听",second["prompt"])
            self.assertEqual(second["prompt"].count(first["source"]),1)

    def test_duplicate_text_gets_one_rating(self):
        cases=contrast_passages.build()
        with TemporaryDirectory() as folder:
            path=Path(folder)
            for model in ("base","adapted"):
                rows=[json.dumps(dict(id=x["id"],seed=22,s="{}",
                    prompt_hash=hashlib.sha256(x["prompt"].encode()).hexdigest())) for x in cases]
                (path/(model+".jsonl")).write_text("\n".join(rows),encoding="utf8")
            items=contrast_passages.answers(cases,path,[22])
            blind=assess_passages.blind(items)
            self.assertEqual(len(blind),18)
            self.assertFalse(any("version" in x or "/" in x["name"] for x in blind))
            ratings=[dict(x,rating="D") for x in blind]
            scores=contrast_passages.score(items,ratings)
            self.assertEqual(len(scores),72)
            self.assertEqual(contrast_passages.report(scores)["first"]["adapted"]["rating"],{"D":18})
            self.assertRaises(ValueError,contrast_passages.answers,cases[::-1],path,[22])
            self.assertRaises(ValueError,contrast_passages.score,items,ratings[:-1])
