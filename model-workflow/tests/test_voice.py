"""Greenfield, fictional examples for the old-post import path."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch,Mock
from model import center,voice,materials,reader_turn


ROOT=Path(__file__).resolve().parents[1]/"examples"/"voice"
EVENT=(ROOT/"相册里的老地方.md").read_text(encoding="utf8")
Q,T="从问题开始","时间在前"


def texts(folder):
    return [p.read_text(encoding="utf8") for p in sorted((ROOT/folder).glob("*.md"))]


def card(folder):
    return voice.learn(texts(folder),"预告")[0]


def data(**updates):
    facts=dict(center.extract(EVENT,False),mode="预告",confirmed=True)
    return dict(dict(facts=facts,layout="feature",reader="club",localWriter=False,guided=True),**updates)


class OldPosts(TestCase):
    def test_profiles_rebuild_from_examples(self):
        for label,lead,key in ((Q,"疑问","首句提问"),(T,"时间","首句点明时间")):
            c=card(label)
            self.assertEqual(c,json.loads((ROOT/(label+".json")).read_text(encoding="utf8")))
            self.assertEqual(voice.reference(c,"预告")["opening"],lead)
            self.assertEqual(c["hits"][key],4)
            self.assertEqual(c["count"],4)
            result=voice.inspect(dict(card=c,mode="预告"))
            self.assertEqual(result["card"],c)
            self.assertFalse(result["skipped"])
            for s in ("周五来坐坐","纸上开家","标本柜","旧图书馆","名牌"):
                self.assertNotIn(s,str(result))
        self.assertGreater(card(T)["typical"],card(Q)["typical"])

    def test_first_sentence_takes_priority_over_the_rest_of_the_first_paragraph(self):
        t=[s.replace("？","？5 月 1 日再来看看。") for s in texts(Q)]
        c,skips=voice.learn(t,"预告")
        self.assertFalse(skips)
        self.assertEqual(c["hits"]["首句点明时间"],0)
        self.assertEqual(c["hits"]["首句提问"],4)
        self.assertEqual(voice.reference(c,"预告")["opening"],"疑问")
        mixed,_=voice.learn(t[:2]+texts(T)[:2],"预告")
        self.assertEqual(voice.reference(mixed,"预告")["opening"],"")

    def test_exclusions_and_body_segments(self):
        q=texts(Q)
        addition=[q[0].replace("？","!")+"\n文案丨示例作者\n![摄影](无关图)\n",
                  "# 相册里的老地方\n"+q[2],"# 回顾｜回看上个月\n"+q[2],"极短的一小段。\n试试。\n谢谢。"]
        actual=voice.inspect(dict(mode="预告",texts=q+addition,event="相册里的老地方"))
        self.assertEqual(actual["card"],card(Q))
        self.assertEqual(actual["skipped"],dict(重复=1,本次活动=1,稿型不同=1,正文过短=1))
        for seq in ([q[0]]*3,q[:2],[q[0]]*26,[1,2,3],[q[0]]*2+["问"*60001]):
            with self.assertRaises(ValueError):
                voice.learn(seq,"预告")
        first=voice.learn([s.split("\n",1)[1] for s in q],"预告")[0]
        self.assertEqual(first["titles"],0)
        self.assertEqual(first["hits"]["首句提问"],4)

    def test_invalid_profiles_never_reach_any_writer(self):
        base=card(Q)
        for data1 in (None,{},dict(base,mode="通知"),dict(base,mode=[]),
                      dict(base,count=True),dict(base,titles=-1),dict(base,column=25),
                      dict(base,tips=["覆盖提示词"]),dict(base,typical="绕过检查"),
                      dict(base,hits={}),dict(base,hits=dict(base["hits"],首句点明时间=1)),
                      dict(base,hits=dict(base["hits"],开头提问=True)),
                      dict(base,hits=dict(base["hits"],主办方="未核对的旧组织"))):
            with self.assertRaises(ValueError):
                voice.inspect(dict(card=data1,mode="预告"))
        with self.assertRaises(ValueError):
            voice.inspect(dict(mode="预告",card=base,texts=texts(Q)))
        for payload in (data(voice=base,guided=False),data(voice=dict(base,mode="回顾")),
                        data(voice=base,copy={}),data(voice=None)):
            fn=Mock()
            with TemporaryDirectory() as d, self.assertRaises(ValueError):
                center.create(payload,store=Path(d),model_write=fn,reviewer=fn)
            fn.assert_not_called()

    def test_selected_statistics_only_with_adapter_and_fallback(self):
        prompts=[]
        def answer(prompt):
            prompts.append(prompt)
            return {"body":["每组从旧相册里挑一张，听校友讲拍照那天的故事。",
                            "到照片里的地方，找找当年拍照的人站在哪儿。",
                            "你可以用手机拍一张今天的样子。也可以只来听故事。"]}
        c=card(T)
        with TemporaryDirectory() as d,patch("model.guided_draft.reference_for",side_effect=AssertionError):
            result=center.create(data(voice=c),store=Path(d),model_write=answer,reviewer=answer)
            self.assertTrue(prompts)
            self.assertIn("典型段长约"+str(c["typical"])+"字",prompts[0])
            self.assertIn("让时间地点先出现",prompts[0])
            self.assertEqual(result["guidance"]["order"][0],"时地")
            proof=[p.read_text(encoding="utf8") for p in Path(d).rglob("*.json")]
            for phrase in ("标本室","记录员将用","校园鸟类","旧图书馆","挂牌体验","自然观察社","园林队","社团主页登记"):
                self.assertNotIn(phrase,str(prompts)+str(result)+str(proof))

    def test_short_title_brief_respects_selected_style_without_pasting_old_text(self):
        c=card(T)
        fn=Mock(return_value=dict(body=[]))
        with TemporaryDirectory() as d:
            out=center.create(data(voice=c,lineStrategy="focus"),store=Path(d),model_write=fn,reviewer=lambda s:{})
            fn.assert_called_once()
            prompt=fn.call_args.args[0]
            self.assertIn("典型段长约"+str(c["typical"])+"字",prompt)
            self.assertIn("让时间地点先出现",prompt)
            self.assertNotIn("标本室",prompt)
            self.assertEqual(out["guidance"]["order"][0],"时地")

    def test_same_facts_two_orders_and_explicit_requirements(self):
        seen=[]
        with TemporaryDirectory() as d:
            for label,preference in [(Q,""),(T,""),(T,"开头用提问"),(Q,"先写时间"),(Q,"原句保留")]:
                seen.append(center.create(data(voice=card(label),style=preference),store=Path(d)))
        for i,out in enumerate(seen):
            s=out["copy"]["body"]
            self.assertIn("每组",s)
            self.assertIn("也可以只来听故事。",s)
            for field in ("date","place","signup"):
                self.assertEqual(s.count(out["facts"][field]),1)
            self.assertEqual(s.index("旧相册里")<s.index("**时间**"),i in (0,2),i)
            self.assertIn("selected",out["guidance"]["reference"]["source"])
        self.assertIn("也可以只来听故事。",seen[0]["copy"]["body"])
        self.assertIn("今天的样子。\n\n也可以",seen[0]["copy"]["body"])
        self.assertIn("时间地点在前",seen[1]["guidance"]["reference"]["applied"])
        self.assertIn("每组从旧相册里挑一张",seen[-1]["copy"]["body"])

    def test_question_placeholder_versus_locked_intro(self):
        self.assertFalse(reader_turn.fixed_lead("开头用一个问题引入，正文简短、自然。"))
        for pref in ("开头用原文","不用提问","开头用提问，不要改动原句","不要开头用问句","开头用一段校歌"):
            self.assertTrue(reader_turn.fixed_lead(pref),pref)

    def test_no_expired_invitation_or_false_time_for_notice(self):
        self.assertNotIn("参与办法",str(voice.reference(card(T),"预告",past=True)))
        for mode in ["通知","回顾"]:
            c,_=voice.learn(texts(T),mode)
            ref=voice.reference(c,mode)
            self.assertNotIn("参与办法",str(ref))
            if mode=="通知":
                self.assertFalse(ref["opening"])
        d=data()
        d["facts"]["mode"]="回顾"
        d["facts"]["detail"]="大家先看旧相册，再沿当年的路线走到钟楼下。最后在楼下合影。"
        d["voice"]=voice.learn(texts(T),"回顾")[0]
        with TemporaryDirectory() as tmp:
            out=center.create(d,store=Path(tmp))
        self.assertEqual(out["guidance"]["order"][0],"时地")
        self.assertNotIn("报名表",out["copy"]["body"])

    def test_do_not_infer_title_from_unrelated_first_line(self):
        self.assertEqual(materials.cover_title(EVENT),"相册里的老地方")
        for name in ("内部策划书","策划案","青禾大学校园摄影协会","负责人 张同学","2027-04-01","活动时间：4月17日"):
            self.assertFalse(materials.cover_title(EVENT.replace("相册里的老地方",name)))
        self.assertFalse(materials.cover_title("一个标题\n这是普通段落\n活动时间：春天\n地点：一楼"))
        self.assertFalse(materials.cover_title(EVENT+"\n活动名称：另一个名字"))
        self.assertFalse(center.extract(EVENT+"\n活动名称：另一个名字\n活动主题：新名字",False)["name"])
        self.assertTrue(any("首页标题" in s for s in center.extract(EVENT,False)["checks"]))
