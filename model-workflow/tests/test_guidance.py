"""Regression cases for unattended, field-scoped editorial review. No credentials or weights."""
import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
from xml.etree import ElementTree as ET

from docx import Document
from model import center, drafts, editorial, guidance, guided_draft, guided_proof, story, studio
from model.demo import SAMPLE


def case():
    return dict(title="夜观月面", kind="预告", status="试稿",
                blocks={"调焦": ["观察月球明暗交界。"], "时地": ["湖边"], "到场": ["不用报名。"]},
                art={"桥": "桥边竖图", "月面": "横幅"},
                policy=dict(early={"时地": 2, "到场": 2}, before=[("到场", "调焦")],
                            sequence=["时地", "到场", "调焦"], anchors={"月面": ["调焦"]},
                            emphasis=["到场", "时地"], poster_focus=["时地", "到场"],
                            layouts={"column": ["桥"], "spread": ["月面"]}, ask_lead=True,
                            blocked=["试稿"]))


def club():
    return dict(name="校园观星夜", account="青禾观星社", mode="预告", confirmed=True,
                date="9月16日 19:00—20:00", place="西区白桥", signup="无需报名，路过就能看。",
                detail="在桥边观察月球表面。遇到阴雨当晚取消，当日下午在社团主页通知。")


def workshop():
    f = center.extract((SAMPLE.parent/"folio"/"纸上工作坊.md").read_text(encoding="utf8"), False)
    f["detail"] = f["detail"].replace("例如“我真笨”，试着把它还原成一件小事。",
                                      "主持人以自身经历示范，如何把“我真笨”具体成一件小事。")
    return dict(f, mode="预告", confirmed=True, date="2020 年 3 月 22 日（周日）14:00—15:30")


class Controller(TestCase):
    def setUp(self):
        self.packet = case()
        self.safe = guidance.defaults(self.packet)

    def test_valid_new_choices_and_json_from_another_adapter(self):
        p = dict(self.safe["article"], order=["到场", "时地", "调焦"], lead="月球明暗交界处，有什么？")
        q = dict(layout="spread", image="月面", focus="到场")
        adapter = Mock(side_effect=[json.dumps(p), q])
        result, log = guidance.supervise(self.packet, adapter)
        self.assertEqual(result, dict(article=p, poster=q))
        self.assertEqual(log["calls"], 2)
        self.assertTrue(all(not step['initial'] for step in log['stages']))
        self.assertEqual(set(log["stages"][0]["changed"]),{"order","lead"})
        self.assertNotIn("图片说明", adapter.call_args_list[0].args[0])
        self.assertNotIn("观察月球明暗交界。", adapter.call_args_list[1].args[0])

    def test_skill_text_is_shared_but_stage_specific(self):
        writing, article, poster = (guidance.directions(k) for k in ("copy","article","poster"))
        self.assertIn("开头让同学看见", writing)
        self.assertIn("谁看作品", article)
        self.assertNotIn("左图右竖题", article)
        self.assertIn("左图右竖题", poster)
        with patch.object(guidance,"RULES",Path("nonexistent.md")):
            self.assertEqual(guidance.directions("copy"), "")
            self.assertEqual(guidance.defaults(self.packet),self.safe)

    def test_correction_cannot_change_an_approved_image(self):
        prior=dict(self.safe["article"],poster=dict(layout="invalid",image="月面",focus="时地"))
        attempt=Mock(return_value=dict(layout="column",image="桥"))
        final,trace=guidance.supervise(self.packet,attempt,prior=prior)
        self.assertEqual(final["poster"],dict(layout="spread",image="月面",focus="时地"))
        self.assertEqual(trace["stages"][1]["local"],["layout"])
        self.assertEqual(trace["stages"][1]["repaired"],[])
        self.assertIn("image",trace["stages"][1]["locked"])
        self.assertEqual(trace["stages"][1]["ignored"],1)

    def test_repair_only_missing_order_preserve_passing_fields(self):
        first = dict(self.safe["article"], order=["时地", "调焦"], emphasis="时地")
        adapter = Mock(side_effect=[first, dict(order=["到场", "时地", "调焦"], emphasis="到场",
                                               lead="哈哈哈哈。", name="篡改"), self.safe["poster"]])
        result, log = guidance.supervise(self.packet, adapter)
        self.assertEqual(result["article"]["emphasis"], "时地")
        self.assertEqual(result["article"]["order"], ["到场", "时地", "调焦"])
        self.assertEqual(result["article"]["lead"], "")
        self.assertEqual(log["stages"][0]["repaired"], ["order"])
        self.assertEqual(log["stages"][0]["ignored"], 3)
        self.assertNotIn("篡改", json.dumps(log, ensure_ascii=False))
        self.assertEqual(adapter.call_count, 3)

    def test_replay_lost_poster_without_rewriting_article(self):
        previous = dict(self.safe["article"], judgment="内审", emphasis="时地")
        snapshot = deepcopy(previous)
        adapter = Mock(return_value=self.safe["poster"])
        result, log = guidance.supervise(self.packet, adapter, prior=previous)
        adapter.assert_called_once()
        self.assertEqual(previous, snapshot)
        self.assertEqual(result["article"]["emphasis"], "时地")
        self.assertEqual(set(log["stages"][1]["repaired"]), set(guidance.POSTER))

    def test_pair_incompatible_crop_and_unknown_image(self):
        candidate = dict(self.safe["article"], pictures=[dict(image="../../秘钥", after="位置")],
                         poster=dict(layout="spread", image="桥", focus="到场"))
        result, log = guidance.supervise(self.packet, prior=candidate)
        self.assertEqual(result["poster"], dict(layout="spread", image="月面", focus="到场"))
        self.assertEqual(result["article"]["pictures"], self.safe["article"]["pictures"])
        self.assertNotIn("秘钥", json.dumps([result, log], ensure_ascii=False))

    def test_order_duplicates_inversion_and_missing_image(self):
        for broken in [dict(order=["时地", "调焦", "到场"]),dict(order=["时地", "时地", "调焦"]),
                       dict(pictures=[]),dict(pictures=[dict(image="月面", after="时地")]),
                       dict(pictures=[dict(image="月面", after="调焦", path="/tmp/file")])]:
            article = dict(self.safe["article"], **broken)
            self.assertTrue(guidance.inspect(self.packet, "article", article))
            final, _ = guidance.supervise(self.packet, prior=article)
            self.assertEqual(final, self.safe)

    def test_unique_decisions_do_not_consume_a_request(self):
        policy=self.packet["policy"]
        policy.update(ask_lead=False,emphasis=["时地"],poster_focus=["时地"],layouts={"spread":["月面"]})
        policy["before"].append(("时地","到场"))
        model=Mock(side_effect=AssertionError())
        out,trace=guidance.supervise(self.packet,model)
        self.assertEqual(out["article"]["order"],policy["sequence"])
        self.assertEqual(trace["calls"],0)
        self.assertEqual(set(trace["stages"][0]["preset"]),set(guidance.ARTICLE))
        self.assertEqual(set(trace["stages"][1]["preset"]),set(guidance.POSTER))
        model.assert_not_called()

    def test_budget_for_invalid_replies(self):
        for bad in [None, [], "data", "\x60\x60\x60bad", {"order":[{}],"pictures":[[]]},
                    {"layout":[], "image":{}, "focus":[]}, 1]:
            adapter = Mock(return_value=bad)
            result, log = guidance.supervise(self.packet, adapter)
            self.assertEqual(result, self.safe)
            self.assertEqual(adapter.call_count, 3)
            self.assertEqual(log["calls"], 3)

    def test_stop_on_timeout_and_do_not_emit_error(self):
        adapter = Mock(side_effect=TimeoutError("key=PRIVATE"))
        result, log = guidance.supervise(self.packet, adapter)
        self.assertEqual(result, self.safe)
        self.assertTrue(log["interrupted"])
        self.assertEqual(adapter.call_count, 1)
        self.assertNotIn("PRIVATE", str(log))

    def test_empty_optional_lead_is_not_counted_as_a_model_fix(self):
        prior=dict(self.safe["article"],lead="今晚一起来看月球。",poster=self.safe["poster"])
        _, log=guidance.supervise(self.packet,lambda _:{"lead":""},prior=prior)
        self.assertEqual(log["stages"][0]["repaired"],[])
        self.assertTrue(log["stages"][0]["omitted_lead"])

    def test_refuse_unsupported_lead(self):
        for text in ("今晚在桥边看月球。", "扫码报名，50人免单。", "月球明暗交界。", "看看月球，保证治愈。"):
            self.assertTrue(guidance.check_lead(self.packet, text))
        self.assertTrue(guidance.check_lead(dict(self.packet, kind="回顾"), "欢迎来观察月球。"))
        result, _ = guidance.supervise(self.packet, prior=dict(self.safe["article"], lead="今晚在桥边看月球。"))
        self.assertEqual(result["article"]["lead"], "")

    def test_future_event_cannot_claim_that_the_telescope_is_already_ready(self):
        self.assertTrue(guidance.check_lead(self.packet,"月球观测的望远镜已就位。"))
        self.assertTrue(guidance.check_lead(self.packet,"此刻大家正在等待月球出现。"))
        self.assertFalse(guidance.invented_status("报名已开放。","本场报名已开放。"))
        f=dict(club(),event_id="draft",review_mode="draft")
        draft=drafts.normalize(f,dict(body="望远镜已就位，社员正等待大家。",title="月亮怎么看？"),[])
        fixed,fields=guided_draft.guard_copy(f,draft)
        self.assertIn("body",fields)
        self.assertNotIn("已就位",fixed["body"])
        self.assertEqual(fixed["title"],draft["title"])

    def test_public_entry_condition_and_signup_followup_in_existing_draft(self):
        f = dict(club(), event_id="check", review_mode="draft", past_event=True,
                 detail="校外访客携带身份证到校门办理预约。", signup="通过阅读原文填写报名表")
        body = ("Hi，大家好！\n\n社员来讲讲怎么调焦。\n\n## 活动信息\n\n**报名**　通过阅读原文填写报名表，"
                "报名成功后，工作人员会与你联系。\n\n校外的朋友请记得携带身份证，在门口办理预约。"
                "\n\n## 主办单位\n\n青禾观星社")
        d = drafts.normalize(f,dict(body=body),[])
        result, trace = guided_draft.arrange(f,d)
        article = result["body"]
        self.assertEqual(article.count(f["signup"]), 1)
        self.assertIn("报名成功后，工作人员会与你联系。", article)
        self.assertLess(article.index("Hi，大家好！"), article.index("**时间**"))
        self.assertLess(article.index("携带身份证"), article.index("调焦"))
        self.assertLess(article.index("原报名说明"),article.index("## 主办单位"))
        self.assertFalse(trace["calls"])

    def test_private_summary_is_not_exported_with_a_cleaned_article(self):
        f = dict(club(),event_id="notes", review_mode="draft")
        d = drafts.normalize(f,dict(body="## 看月亮\n\n一起调焦。",summary="学号、身份证号在内部表单。"),[])
        result, _ = guided_draft.arrange(f,d)
        self.assertEqual(result["summary"], f["name"])

    def test_document_number_is_never_a_public_instruction(self):
        detail = "入校需携带本人身份证原件。"
        check = guided_draft.internal_line
        self.assertFalse(check("记得出示身份证入场。",detail))
        self.assertTrue(check("记得出示身份证入场。","仅校内参加"))
        for text in ("请携带身份证，身份证号为示例。", "出示身份证，另附联系方式。", "出示身份证，"
                     "00000000000000000X", "000000 00000000 000X", "携带身份证号码"):
            self.assertTrue(check(text,detail),text)

    def test_generic_material_headings_do_not_suppress_a_lead(self):
        f=dict(club(),event_id="draft",review_mode="draft")
        draft=drafts.normalize(f,dict(body=drafts.local_body(f)),[])
        self.assertIn("## 活动信息",draft["body"])
        packet,_,_=guided_draft.public_brief(f,draft,"",False,False,"")
        self.assertIn("lead",guidance.defaults(packet)["article"])

    def test_model_added_number_or_time_reverts_only_unsafe_copy(self):
        f=dict(club(), event_id="case", review_mode="draft")
        for false in ("另有 99 人参加。", "改为 02:15 集合。"):
            draft=drafts.normalize(f,dict(body=false,title="在桥边看月亮",summary="抬头看看月球。"),[])
            result, restored=guided_draft.guard_copy(f, draft)
            self.assertIn("body",restored)
            self.assertNotIn(false,result['body'])
            self.assertEqual(result['title'],draft['title'])
            self.assertEqual(result['poster'],draft['poster'])

    def test_story_keeps_verified_prose_and_records_punctuation_fix(self):
        scene=story.spine(workshop())
        source=story.outline(scene)
        returned=dict(source,opening=source["opening"].replace("如果","要是")+"。",
                      turn="明天现场报名，前 10 名免费。")
        log={}
        output=story.keep_valid_prose(scene,returned,False,log)
        self.assertEqual(output,dict(source,opening=source["opening"].replace("如果","要是")))
        self.assertEqual(log,dict(tidied=["开场"],restored_prose=["转折"]))
        self.assertEqual(returned["opening"][-2:],"”。")
        self.assertIn("明天",returned["turn"])

    def test_soft_breaks_preserve_short_prose_and_quoted_text(self):
        from model.layout import balance_short
        for line in ("你还记得上次仔细看过湖面上的倒影是什么时候吗？",
                     "最后，你想把这张做好的书签夹进哪本书里？", "等墨迹干了，裁成书签，夹进书里。",
                     "不用带器材，想加入观星社的同学在现场找社员登记。"):
            parts=balance_short(line).splitlines()
            self.assertLessEqual(max(map(len,parts)),15)
            self.assertEqual("".join(parts),line)
        quote="你想把这张写着“回家看看，带给自己”的纸夹进书里吗？"
        self.assertIn("“回家看看，带给自己”",balance_short(quote))

    def test_balanced_two_part_title_does_not_change_the_source(self):
        from model.layout import title_lines, reading_lines
        title = "回宿舍的路上·校园插画小展"
        self.assertEqual(title_lines(title), "回宿舍的路上·\n校园插画小展")
        for unchanged in ["沿湖走·画几笔", "外国作家·短篇小说分享与签售专场", "夜读鲁迅的第一本书"]:
            self.assertEqual(unchanged, title_lines(unchanged))
        self.assertEqual(title, reading_lines({"type":"title"}, title))
        self.assertEqual(title, reading_lines({"type":"title","role":"split-title"}, title).replace("\n",""))

    def test_recap_does_not_turn_into_recruitment(self):
        f=dict(club(),event_id="recap",mode="回顾",review_mode="draft",detail="同学们在桥边看了月亮。")
        f.pop('signup')
        draft=drafts.normalize(f,dict(body="马上扫码报名。"),[])
        result, restored=guided_draft.guard_copy(f,draft)
        self.assertIn("body",restored)
        self.assertNotIn("扫码报名",result["body"])
        out, log=guided_draft.arrange(f,result)
        self.assertEqual(log['poster']['layout'],'gallery')
        self.assertNotIn("如何参加",out["body"])


class GuidedStudio(TestCase):
    def setUp(self):
        sandbox=TemporaryDirectory()
        self.root=Path(sandbox.name)
        self.addCleanup(sandbox.cleanup)
        for name in ("model.local_writer.write","model.painting.generate","urllib.request.urlopen"):
            task=patch(name,side_effect=AssertionError("unexpected external call"))
            stub=task.start()
            self.addCleanup(task.stop)
            self.addCleanup(stub.assert_not_called)

    def create(self, facts, reviewer=None, **options):
        return center.create(dict(facts=facts,guided=True,localWriter=False,**options),
                             store=self.root,reviewer=reviewer)

    def test_only_same_account_same_mode_and_no_past_words(self):
        dest=self.root/"sample"
        dest.mkdir()
        config=self.root/"注册.json"
        f=club()
        config.write_text(json.dumps({f["account"]:"sample"}))
        (dest/"profile.json").write_text(json.dumps({"stats":{"account":f["account"]}}))
        sample=dict(category="预告",account=f["account"],title="新年夜观星",body="秘密地点\n教室一楼\n请留意天气。")
        rows=[dict(sample,id="s"),dict(sample,id="repeat"),dict(sample,id="recap",category="回顾"),
              dict(sample,id="internal",comparison_only=True),dict(sample,id="now",title=f["name"]),
              dict(sample,id="verbatim",body=f["name"]+"在桥边举行。")]
        def save():
            (dest/"primary.jsonl").write_text("\n".join(json.dumps(r) for r in rows))
        save()
        with patch.object(guided_draft,"REFERENCE_MAP",config):
            adapter=Mock(side_effect=TimeoutError())
            result=self.create(f,adapter)
        ref=result["guidance"]["reference"]
        self.assertEqual((ref["eligible"],ref["matches"]),(1,1))
        self.assertIn("同号写法参考",adapter.call_args.args[0])
        self.assertNotIn("秘密地点",str(ref)+adapter.call_args.args[0]+str(result["copy"]))
        self.assertFalse(guided_draft.reference_for(dict(f,account="其他社团"),config))
        rows.append(dict(sample,id="wrong",account="其他社团"))
        save()
        self.assertIn("warning",guided_draft.reference_for(f,config))
        config.write_text(json.dumps({f["account"]:"../sample"}))
        self.assertIn("warning",guided_draft.reference_for(f,config))

    def test_custom_writer_and_reviewer_accept_dictionary_or_json(self):
        f=club()
        first=dict(body="把望远镜转向桥边的夜空。",title="桥边的月亮")
        writer=Mock(return_value=json.dumps(first))
        article=dict(order=["到场","时地","正文1"],emphasis="时地",pictures=[],lead="")
        reporter=Mock(side_effect=[article,json.dumps(dict(image="主图",layout="spread",focus="到场"))])
        item=center.create(dict(facts=f,guided=True,localWriter=False),store=self.root,
                           model_write=writer,reviewer=reporter)
        self.assertEqual(item["provider"],"指定写作模型")
        self.assertEqual(item["guidance"]["reviewer"],"指定复核模型")
        self.assertEqual(item["copy"]["title"],first["title"])
        self.assertTrue(item["copy"]["body"].startswith("**报名**"))
        writer.assert_called_once()
        self.assertEqual(reporter.call_count,2)
        self.assertEqual(item["guidance"]["stages"][1]["changed"],["focus"])
        self.assertIn("开头让同学看见",writer.call_args.args[0])

    def test_broken_custom_writer_stops_and_keeps_a_local_draft(self):
        writer=Mock(return_value="[]")
        check=Mock(side_effect=AssertionError())
        item=center.create(dict(facts=club(),guided=True,localWriter=False),store=self.root,
                           model_write=writer,reviewer=check)
        self.assertEqual(item["guidance"]["calls"],0)
        self.assertTrue(item["guidance"]["interrupted"])
        self.assertIn("word",item["available"])
        check.assert_not_called()

    def test_story_reuses_anchor_date_facts_and_real_poster(self):
        facts=workshop()
        result=self.create(facts)
        g=result["guidance"]
        self.assertEqual(g["calls"],0)
        self.assertEqual(g["issues"],[])
        self.assertEqual(g["actual_layout"],"column")
        self.assertGreaterEqual(g["min_px_at_320"],10)
        draft=result["copy"]["body"]
        for left,right in (("往期活动",facts['signup']),("同桌之间传阅","主持人"),
                           ("示范","A4"),("A4","逆时针"),("逆时针",facts["signup"])):
            self.assertLess(draft.index(left),draft.index(right))
        self.assertIn("3 轮",draft)
        self.assertIn("可以只听",draft)
        self.assertNotIn("我很失败",draft)
        dest=self.root/result["id"]
        audit=studio.read(dest/"审核.json")
        self.assertEqual(audit["response_hash"],studio.checksum(result['copy']))
        self.assertEqual(audit['guidance'],g)
        svg=dest/"海报与封面/海报.svg"
        self.assertIn("往期",svg.read_text(encoding='utf8'))
        self.assertNotIn(facts['signup'],svg.read_text(encoding='utf8'))
        self.assertIn(facts['signup'],(dest/"海报文案.txt").read_text(encoding='utf8'))
        self.assertTrue((dest/"海报与封面/双图封面.png").exists())
        plan=studio.read(dest/"版式.json")
        word=dest/"秀米带图稿.docx"
        self.assertFalse(guided_proof.image_checks(word,plan))
        plan["assets"]["inline01"]["sha256"]=plan["assets"]["hero"]["sha256"]
        self.assertTrue(guided_proof.image_checks(word,plan))
        self.assertIn("方封面、横封面和双图封面尺寸比例均符合要求",g["checked"])
        self.assertEqual(len(guided_proof.cover_checks(self.root)),3)
        tree=ET.parse(svg)
        tree.find(".//{*}text[@id='date']").text="错误日期"
        tree.write(svg,encoding="utf-8")
        self.assertTrue(guided_proof.poster_checks(svg,facts)[0])

    def test_reflow_and_human_copy_never_request_reviews(self):
        original=self.create(club())
        body=original['copy']['body']
        self.assertLess(body.index("无需报名"),body.index("月球表面"))
        self.assertLess(body.index("遇到阴雨"),body.index("月球表面"))
        self.assertEqual(original["guidance"]["issues"], [])
        old_id=original['id']
        replay=center.reflow(dict(id=old_id,articleOnly=True),store=self.root)
        self.assertEqual(replay["copy"],original["copy"])
        self.assertTrue(replay["guidance"]["reflow"])
        self.assertEqual(replay["guidance"]["issues"],[])
        adapter=Mock(side_effect=AssertionError("should not run"))
        edited=self.create(club(),adapter,copy=original["copy"],previous=old_id)
        adapter.assert_not_called()
        self.assertNotIn("guidance",edited)
        self.assertEqual(edited["copy"],original["copy"])

    def test_first_failure_preserves_copy_without_paid_review(self):
        with patch.object(center, "ask", side_effect=ValueError("private 401")) as ask:
            item=self.create(club(),ai=True)
            ask.assert_called_once()
        self.assertEqual(item["guidance"]["calls"],0)
        self.assertTrue(item["guidance"]["interrupted"])
        self.assertNotIn("private 401", str(item))
        self.assertIn("word",item["available"])

    def test_limited_payload_for_different_reviewer(self):
        f=club()
        f['detail']+="\n内部备注：负责人 13900000000。"
        adapter=Mock(side_effect=TimeoutError("PRIVATE"))
        item=self.create(f,adapter)
        self.assertNotIn('13900000000',adapter.call_args.args[0])
        self.assertNotIn('13900000000',item['copy']['body'])
        self.assertNotIn('13900000000',item['copy']['summary'])
        self.assertEqual(item['guidance']['calls'],1)
        self.assertIn('word',item['available'])
        self.assertNotIn("PRIVATE", str(item['guidance']))

    def test_unverified_photo_cannot_inherit_portrait_crop(self):
        import base64
        picture=base64.b64encode((SAMPLE/'art.png').read_bytes()).decode("ascii")
        item=self.create(workshop(),image=picture)
        self.assertEqual(item["guidance"]["actual_layout"],"spread")
        self.assertEqual(item["inlineCount"],0)
        self.assertEqual(item["guidance"]["issues"],[])
        self.assertNotIn("同桌", item['copy']['poster'])

    def test_historical_notice_survives_fallback_and_preserves_original_route(self):
        f = dict(club(),date="2020 年 9 月 16 日 19:00—20:00",signup="点击阅读原文填写报名表")
        from model.poster import LayoutError
        with patch("model.guided_poster.compose",side_effect=LayoutError("event")):
            item = self.create(f)
        self.assertEqual(item["guidance"]["actual_layout"],"original")
        self.assertFalse(item["guidance"]["issues"])
        svg = ET.parse(self.root/item["id"]/"海报与封面"/"海报.svg")
        poster_text = "".join(s.text or "" for s in svg.findall(".//{*}text"))
        self.assertIn("往期试稿",poster_text)
        self.assertNotIn(f["signup"],poster_text)
        self.assertIn(f["signup"],item["copy"]["poster"])
        self.assertIn(f["signup"],item["copy"]["body"])

    def test_long_acronym_and_campus_fit_without_changing_official_name(self):
        f=dict(club(),name="ABCD（青禾大学天文兴趣小组）线下交流会",place="青禾大学城东主校区南五楼 302 室")
        item=self.create(f)
        self.assertEqual(item["guidance"]["actual_layout"], "spread")
        self.assertFalse(item["guidance"]["issues"])

    def test_required_long_route_survives_original_poster_fallback(self):
        f=club()
        f["signup"]="通过社团指定渠道填写报名表，按通知时间参加。"*4
        item=self.create(f)
        self.assertEqual(item['guidance']['actual_layout'],'original')
        self.assertIn(f["signup"], item["copy"]["body"])
        self.assertIn(f["signup"], item["copy"]["poster"])
        self.assertTrue(any("备选构图" in note for note in item["warnings"]))

    def test_incomplete_word_cannot_pass(self):
        path=self.root/'incomplete.docx'
        Document().save(path)
        self.assertTrue(guided_proof.word_checks(path,club(),{},""))
        trace=guided_proof.finish(self.root,club(),{"manual":[]})
        self.assertEqual(len(trace["issues"]),2)
