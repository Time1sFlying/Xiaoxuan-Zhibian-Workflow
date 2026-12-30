"""One writing response, optional grounded paragraphs and independent fallbacks."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import json
import re
from xml.etree import ElementTree as ET
from model import claim_check, editor, elaboration, guided_poster, guided_proof, plan_review, poster, xiumi_flow
from training.writing import edition_book


MATERIAL=("活动将讲解人像摄影的构图技巧和光影运用。大家可以仔细观察照片里的人物和背景。"
          "现场还有关于拍摄难点的交流，结束前留出答疑时间。")
TEXT="人像摄影的构图里，给目光前面多留些空白。"
OFFER=dict(after="先看照片里的光影",evidence="人像摄影的构图技巧",text=TEXT)
CORE=["看看照片里的人物。","## 光落在哪里","先看照片里的光影，再看看背景。","## 和大家交流","拍摄时遇到的难点，留到答疑时间一起聊。"]
FACTS=dict(mode="预告",account="摄影社",name="人像摄影交流",date="2032年3月19日",place="文艺楼",
           detail=MATERIAL,confirmed=True,signup="由社员填表。")


class Elaboration(TestCase):
    def setUp(self):
        self.draft=dict(title="人像摄影交流",body="\n\n".join(CORE),summary="留意画面中的光影。")
        self.job=dict(facts=FACTS,layout="mobile",reader="club",lineStrategy="developed",source="answers",answers=[])

    def supplement(self,values,style="",allow=lambda d:True,core=None):
        rows=core if core is not None else CORE
        audit={}
        result=elaboration.apply(dict(self.draft,body="\n\n".join(rows)),dict(body=rows,details=values),
                                 FACTS,style,allow,audit)
        return result,audit["development"]

    def test_suggest_a_paragraph_once_no_mandatory_minimum(self):
        body,log=self.supplement([OFFER,OFFER])
        self.assertEqual(body['body'].count(TEXT),1)
        self.assertEqual(log['added'],1)
        self.assertEqual(body['body'].replace("\n\n"+TEXT,""),self.draft['body'])
        self.assertEqual(log['characters'],len(TEXT))
        self.assertNotIn('evidence',json.dumps(log))
        self.assertEqual(self.supplement([OFFER],allow=lambda d:False)[0],self.draft)
        self.assertEqual(self.supplement([OFFER],"请保留短稿")[0],self.draft)
        self.assertEqual(self.supplement([OFFER],"正文在一百字内")[0],self.draft)
        self.assertEqual(self.supplement([])[0],self.draft)
        too_long = "人像摄影的构图里，目光前面留出多少空白，整张照片的感觉也会跟着变。"
        self.assertEqual(self.supplement([dict(OFFER,text=too_long)])[0],self.draft)
        self.assertEqual(elaboration.budget("荐书专栏设在二楼。师生可以借阅。")[0],0)

    def test_no_time_overwriting_or_invented_reward(self):
        for item in [[],None,{"text":TEXT},dict(OFFER,evidence="不存在的现场讲解"),
                     dict(OFFER,after="看看照片里的人物"),dict(OFFER,after="不在文中的地方"),
                     *[dict(OFFER,text=s) for s in (
                        "读完人像摄影的构图技巧，每人送一本画册。",
                        "人像摄影的构图技巧将在明晚由专业嘉宾分享。",
                        "人像摄影的构图教学移至新地点，请去大礼堂。",
                        "人像摄影的构图分享前，凭会员卡才能入场。",
                        "看人像摄影的构图技巧，现场还有乐队伴奏。",
                        "人像摄影的构图课结束后，作品将上传到公众号。",
                        "人像摄影的构图技巧，解锁一场艺术盛宴。",
                        "人像摄影的构图技巧。\n**地点**　另一间教室。",
                        "人像摄影的构图技巧和光影运用。先看照片里的光影，再看看背景。",
                        "先看照片里的光影，再看看背景。",
                        "大家围着桌子聊起小时候的故事。")]]:
            with self.subTest(item=item):
                self.assertEqual(self.supplement([item])[0],self.draft)
        result,trace=self.supplement([dict(OFFER,text="新增的秘密文案，发布原文。"),OFFER])
        self.assertEqual(trace["added"],1)
        self.assertNotIn("秘密文案",str(trace)+str(result))

    def test_no_question_chains_or_new_section(self):
        ask=dict(OFFER,text="人像摄影的构图里，哪处空白更吸引你？")
        self.assertEqual(self.supplement([ask],"不要问句")[0],self.draft)
        core=["你在看什么？"]+CORE[1:]
        self.assertEqual(self.supplement([ask],core=core)[1]["added"],0)
        self.assertEqual(self.supplement([ask])[1]["added"],1)
        self.assertEqual(self.supplement([dict(OFFER,text="## 人像摄影的构图技巧怎么用？")])[1]["added"],0)

    def test_existing_prompt_unchanged_and_new_reply_goes_through_the_editor(self):
        short=editor.run(dict(self.job,lineStrategy='sections'))["task"]
        long=editor.run(self.job)["task"]
        self.assertNotIn('"details"',short["prompt"])
        self.assertIn('"details"',long["prompt"])
        self.assertIn("evidence",long["prompt"])
        def replay(suggestions):
            job=dict(self.job,answers=[])
            for _ in range(6):
                state=editor.run(job)
                if state['state']!='needs_answer':
                    self.assertEqual(state['state'],'ready')
                    return state
                task=state['task']
                reply=(dict(title="人像摄影和构图",body=CORE,summary="留意画面中的光影。",theme="desk",
                            poster="人像里的光影",details=suggestions) if task["number"]==1 else {})
                job["answers"].append(dict(id=task["id"],reply=reply))
            self.fail("unexpected model retry")
        a=replay([])
        b=replay([OFFER])
        broken=replay([dict(OFFER,text="人像摄影的构图课有机会获得奖品。")])
        self.assertEqual(a["answered"],b["answered"])
        self.assertEqual(a["copy"],broken["copy"])
        self.assertEqual(b["copy"]["body"].count(TEXT),1)
        self.assertEqual(b["guidance"]["sections"]["development"]["added"],1)
        self.assertEqual(a["copy"]["body"],b["copy"]["body"].replace("\n\n"+TEXT,""))
        self.assertNotIn("details",b["copy"])
        rules=editor.run(dict(self.job,source="rules"))
        self.assertNotIn(TEXT,rules["copy"]["body"])

    def test_compact_is_optional_and_cannot_bypass_either_review(self):
        original="人像摄影的构图里，给目光的前面多留一点空白，看看表情的变化。"
        compact="人像摄影的构图里，给目光的前面多留些空白，再看看表情。"
        bad="人像摄影的构图里，给目光前面留些空白。每人送画册。"
        core=CORE+["再看看环境与人物各占多大的画面，视线落在什么地方。"]
        self.assertTrue(xiumi_flow.sparse_endings(original))
        self.assertEqual(xiumi_flow.sparse_endings(compact),0)
        self.assertIsNone(xiumi_flow.sparse_endings("英文缩写和 mixed 正文暂不判断句尾。"))
        offer=dict(OFFER,text=original,compact=compact)
        revised,trace=self.supplement([offer],core=core)
        self.assertIn(compact,revised["body"])
        self.assertNotIn(original,revised["body"])
        self.assertEqual(trace["compact"],1)
        self.assertEqual(trace["characters"],len(compact))
        for rejected in (bad,[],None,compact+"？","人像摄影的构图在现场可以参加抽奖。"):
            kept,_=self.supplement([dict(offer,compact=rejected)],core=core)
            self.assertIn(original,kept["body"])
        base,_=self.supplement([offer],core=core,allow=lambda d:compact not in d["body"])
        self.assertIn(original,base["body"])
        banned,trace=self.supplement([dict(offer,text=bad)],core=core)
        self.assertNotIn(compact,banned["body"])
        self.assertEqual(trace["added"],0)

    def test_references_are_local_to_optional_prose(self):
        for text,source in (
                ("想了半天没想通，换个角度。","合作桌游需要推理。"),
                ("回头再看看犹豫最久的那一项。","答题包含判断、多选。"),
                ("同一部电影，大家想起不同的事情。","放映后分享。")):
            self.assertTrue(claim_check.issue(text,source))
            self.assertFalse(claim_check.issue(text,source,descriptive=True))
        for text in ("参加活动需要半天。","班级轮流值班半天。","课程长达半天。",
                     "参赛者只能报一项。","每人限答一项。","一部电影，下午加映。",
                     "同一部电影，分两场放映。","想了半天没想通，还可以再答一次。",
                     "所有人需交同一部电影。","每组最多一人，填写犹豫最久的那一项。"):
            with self.subTest(text=text):
                self.assertTrue(claim_check.issue(text,"电影放映之后有知识答题。",descriptive=True))

    def test_measure_final_positions_without_echoing_model_fields(self):
        original={"development":{"added":1,"characters":len(TEXT)}}
        for src in [TEXT+"\n\n"+TEXT, "## 问题\n\n"+TEXT+"再想一想。", "原句"]:
            audit=json.loads(json.dumps(original))
            elaboration.locate(dict(body=src),[TEXT],audit)
            self.assertEqual(audit,original)
        audit=json.loads(json.dumps(original))
        elaboration.locate(dict(body="## 第一节\n\n这是一段原文。\n\n"+TEXT),[TEXT],audit)
        self.assertEqual(audit["development"]["positions"],[2])
        self.assertNotIn(TEXT,str(audit))
        audit=json.loads(json.dumps(original))
        elaboration.locate(dict(body="原文。\n\n"+TEXT,summary=TEXT),[TEXT],audit)
        self.assertEqual(audit,original)

    def test_disputed_topic_stays_visible_for_review(self):
        f=dict(name="立冬电影夜",detail="节气知识活动以立冬为题。读一段关于“小暑”时节的介绍。")
        self.assertEqual(plan_review.alternate_terms(f),("小暑",))
        self.assertIn("小暑",plan_review.topic_checks(f)[0])
        self.assertFalse(plan_review.topic_checks(dict(f,name="从立冬到小暑")))
        self.assertFalse(plan_review.topic_checks(dict(f,detail="立冬节气讲座当天有小雪。")))
        self.assertIn("系列名",plan_review.topic_checks(dict(name="三月乐集",date="2031年4月10日"))[0])
        self.assertFalse(plan_review.topic_checks(dict(name="十一月乐集",date="2031年11月10日")))
        self.assertFalse(plan_review.topic_checks(dict(name="九月到十月的展览",date="2031年9月12日")))

    def test_study_cannot_call_a_deleted_condition_an_expansion(self):
        compare=edition_book.compare_length
        new=dict(self.draft,body=self.draft["body"]+"\n\n"+TEXT)
        self.assertEqual(compare(self.draft,new,FACTS)["additions"],[TEXT])
        for bad in [dict(new,title="换个标题"),dict(new,body=TEXT),dict(new,body=new["body"]+"\n\n"+TEXT),
                    dict(new,body=new["body"]+"\n\n**地点**　体育馆")]:
            with self.assertRaises(ValueError):
                compare(self.draft,bad,FACTS)


class PosterBalance(TestCase):
    def test_two_complete_dates_even_at_a_year_boundary(self):
        value="2031年12月31日23：40-2032年1月1日00：30"
        self.assertEqual(poster.date_rows(value,46,870),["2031年12月31日23：40-","2032年1月1日00：30"])
        self.assertEqual(poster.date_rows(value,22,1300),[value])
        self.assertEqual("".join(poster.date_rows(value,46,320)),value)

    def test_series_event_and_reader_decision_all_survive(self):
        f=dict(FACTS,name="第三届校园艺术节——班级合唱比赛",past_event=True)
        caption="可以清唱也可以伴奏"
        copy=dict(poster="\n".join([f['name'],caption,f['date'],f['place'],f['signup']]))
        svg=guided_poster.compose(f,copy,"data:image/png;base64,AA==",dict(poster_layout="spread",
                  paper="#ffffff",ink="#173036",accent="#981717"))
        with TemporaryDirectory() as folder:
            path=Path(folder)/"poster.svg"
            path.write_text(svg,encoding="utf-8")
            self.assertFalse(guided_proof.poster_checks(path,f)[0])
            root=ET.parse(path)
            lines=[e for e in root.findall('.//{*}text') if re.fullmatch(r'event(?:-2)?|tagline',e.attrib.get("id",""))]
            self.assertEqual([a.text for a in lines],["第三届校园艺术节","——班级合唱比赛",caption])
            for before,after in zip(lines,lines[1:]):
                self.assertGreater(int(after.get("y"))-int(after.get("font-size")),int(before.get("y")))
