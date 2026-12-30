"""Synthetic workshop and non-workshop material. Tests never require MLX, GPU or a network."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile
import subprocess

from docx import Document

from model import center, drafts, editorial, guided_draft, layout, lead, local_writer, story, studio
from model.demo import SAMPLE


def sample(**kw):
    details = """这是一次成长主题的纸上工作坊。材料由社团提供。
1. 入座：随机分组，4 人一桌。
2. 约定：不打分、不外传、可以不分享。
3. 情景引导：例如“我真笨”，试着把它还原成一件小事。
4. 创作：在 A4 纸上画出或写下最近想不通的事，可以做拼贴。
5. 传阅：作品逆时针传递 3 轮，每人贴一张贴纸并写一句匿名留言。
6. 换位重写：在纸背面写下“一年后再看”或“如果是朋友遇到”。
7. 分享：自愿发言，不点名、不轮流。
8. 撤场：经费报销。负责人手机号 13900000453。"""
    facts = dict(mode="预告", confirmed=True, name="画在背面的风景——一次成长工作坊",
                 account="小麦社团", audience="仅限新社员", deadline="3月20日",
                 date="2020 年 3 月 22 日（周日）14:00—15:30", place="图书馆东门",
                 detail=details, signup="在线提交表单，以入选邮件为准", credit_check=True)
    facts.update(kw)
    return facts


def response():
    return dict(opening="如果朋友跟你说“我真笨”，你会先问问怎么了。",
                turn="轮到自己，我们倒常常省了这一问。",
                front="把最近想不通的事写在纸上，画一画，或者做张拼贴。",
                back="纸翻到背面，从朋友或一年后的视角再写一次。",
                ending="把刚才想问的那句话也留给自己。")


class Demonstration(TestCase):
    def test_unnamed_example_and_staff_only_rehearsal(self):
        example="主持人先举一个例子，讲述一件刚刚发生的小事。"
        head="3. 情景引导："
        self.assertEqual(story.public_example(head+example),example)
        for private in ("后台分工："+example,"彩排："+example,
                        "情景引导："+example+"负责人记下反馈。",
                        "情景引导：主持人将为工作人员示范流程。",
                        "情景引导：主持人示范怎样清点桌椅。",
                        "引导：主持人不再示范，改为放录音。"):
            self.assertFalse(story.public_example("3. "+private))
        self.assertFalse(story.cue(example))
        f=sample(event_id="public-demo",credits={},past_event=True,demo=True)
        f["detail"]=f["detail"].replace("例如“我真笨”，试着把它还原成一件小事。",example)
        d,link,_=story.compose(f,local=False,audit={},pair_opening=True)
        revised,trace=guided_draft.arrange(f,drafts.normalize(f,d,[]),anchor=link,inserted=True,
                                           invited=True,material_layout="letter")
        self.assertEqual(revised["body"].count(example),1)
        self.assertNotIn("我真笨",revised["body"])


class StoryTest(TestCase):
    def setUp(self):
        sandbox = TemporaryDirectory()
        self.root = Path(sandbox.name)
        self.addCleanup(sandbox.cleanup)
        for target in ("model.center.ask", "model.painting.generate", "urllib.request.urlopen"):
            stub = patch(target, side_effect=AssertionError("unexpected remote call"))
            self.addCleanup(stub.stop)
            self.addCleanup(stub.start().assert_not_called)

    def test_agreement_dedup_requires_every_original_clause(self):
        seen=["画上不打分，写下的事不外传。","你也可以不分享。"]
        self.assertTrue(story._already_shown("小组约定：不打分、不外传、可以不分享。",seen))
        self.assertFalse(story._already_shown("小组约定：不打分、不外传、可以不分享。",seen[:1]))
        self.assertFalse(story._already_shown("约定：不打分、不外传、结束后销毁原件。",seen))
        full="开场与约定：说明三条规则，不打分、不外传、可以不分享。"
        split=["大家先约好，不打分，不外传。小组分享时，你可以只听。"]
        self.assertTrue(story._already_shown(full,split))
        self.assertTrue(story._already_shown(full,["我们约好，不打分，不外传。","你**可以不分享**，只听一听。"]))
        self.assertFalse(story._already_shown(full,["不打分，不外传。你可以只听音乐。"]))
        self.assertFalse(story._already_shown(full,["不打分，不外传。不是每个人都可以不分享。"]))
        self.assertFalse(story._already_shown(full[:-1]+"、原件须归还。",split))

    def test_select_from_actions_and_qualifications(self):
        f = sample()
        self.assertTrue(editorial.paper_exchange(f))
        self.assertEqual(layout.choose_layout("auto", f), "story")
        for mode in ("回顾", "通知"):
            self.assertFalse(editorial.paper_exchange(dict(f, mode=mode)))
        self.assertFalse(editorial.paper_exchange(sample(detail="在卡纸上写下邀请，交换明信片。")))
        self.assertEqual(layout.choose_layout("classic", f), "classic")
        cues = story.spine(f)
        self.assertEqual(cues['cue'], "我真笨")
        self.assertIn("4 个人", cues["passing"][0])
        self.assertIn("逆时针传 3 轮", cues["passing"][0])
        for polish in (False, True):
            prompt = story.prompt(cues, polish=polish)
            for item in ("13900000453", "负责人", f["place"], f["signup"], f["account"], "经费报销"):
                self.assertNotIn(item, prompt)
        self.assertFalse(story.cue("同学写道“我真笨”。如果是朋友呢？"))
        self.assertFalse(story.cue("老师举例“我真棒”。如果是朋友呢？"))

    def test_original_numbers_no_cross_pollination(self):
        for n, k, way in ((7, 6, "顺时针"), (2, 1, "逆时针"), (9, 8, "顺时针")):
            text = sample()["detail"].replace("4 人一桌", f"{n}人一桌").replace("逆时针传递 3 轮",f"{way}传递{k}轮")
            scene = story.spine(sample(detail=text))
            self.assertIn(f"{n} 个人", scene["passing"][0])
            self.assertIn(f"{way}传 {k} 轮", scene["passing"][0])
        # A different activity with a single note has no invented number or direction.
        self.assertEqual(story.exchange("写给朋友", "交换画纸，写下留言。"), ["交换画纸，写下留言。"])

    def test_only_infer_total_comments_for_confirmed_rotation(self):
        original=sample()["detail"]
        full="作品逆时针传递 3 轮，每人贴一张贴纸并写一句匿名留言。"
        worded=original.replace("4 人一桌","四人一桌").replace("传递 3 轮","传递三轮")
        self.assertEqual(lead.handoff(story.spine(sample(detail=worded))),"三")
        for unconfirmed in ("大约4人一桌","3 到 4 人一桌","4 人一桌或单独入座","各自入座","4 人一桌，另有 5 人一桌"):
            self.assertFalse(lead.handoff(story.spine(sample(detail=original.replace("4 人一桌",unconfirmed)))))
        for rule in (full.replace("每人贴","每人可贴"),full.replace("3 轮","3 轮或 2 轮"),
                     full.replace("作品逆","作品原则上逆"),full.replace("并写","，可以不写"),
                     full.replace("。","，也可以只传纸。"),full.replace("。","，中途可以退出。"),
                     full.replace("。","，另标出一个细节。")):
            f=sample(detail=original.replace(full,rule))
            scene=story.spine(f)
            self.assertFalse(lead.handoff(scene))
            self.assertIn(rule,scene["passing"])
            self.assertFalse(story.illustrated_pass(scene["passing"][-1]))
            notes=[]
            raw,anchor,_=story.compose(f,ask=lambda _:self.fail("uncertain transfer"),local=False,
                                       audit={},pair_opening=True,notes=notes)
            self.assertIn(rule,raw["body"])
            self.assertIn("不推算",notes[0])
            self.assertNotIn("别人的字",raw["body"])
            self.assertNotIn("三位同桌",raw["summary"])

    def test_extra_consent_terms_are_not_lost_among_staff_notes(self):
        for text,needed in (
                ("自愿发言，不点名、不轮流、不拍照、不录音，每组由组长引导。","不拍照、不录音"),
                ("自愿发言，不点名、不轮流，请勿拍摄他人的画纸，未经本人同意不拍照。","未经本人同意不拍照"),
                ("可以全程旁听，不点名，每组由组长引导。","可以全程旁听"),
                ("自愿发言，不点名、不轮流，每组由组长引导，只有本人可以朗读自己的内容。","只有本人可以朗读自己的内容")):
            f=sample(detail=sample()["detail"].replace("自愿发言，不点名、不轮流。",text))
            f.update(demo=True,credits={},event_id="consent")
            raw,anchor,_=story.compose(f,local=False,audit={},pair_opening=True)
            out,_=guided_draft.arrange(f,drafts.normalize(f,raw,[]),anchor=anchor,inserted=True,
                                       invited=True,material_layout="letter")
            self.assertEqual(out["body"].count(needed),1)
            self.assertEqual(out["body"].count("不点名"),1)
            self.assertNotIn("组长",out["body"])
            self.assertNotIn("13900000453",out["body"])

    def test_sticker_art_is_not_promised_for_a_different_exchange(self):
        f=sample(detail=sample()["detail"].replace("贴一张贴纸并写一句匿名留言","写一句匿名留言，不贴贴纸"))
        result=center.create(dict(facts=f,guided=True,reader="club",layout="letter",localWriter=False),
                             store=self.root)
        self.assertIn("不贴贴纸",result["copy"]["body"])
        self.assertNotIn("贴上一枚",result["copy"]["body"])
        self.assertEqual(result["inlineCount"],0)

    def test_another_club_only_uses_its_own_scene(self):
        f = center.extract((SAMPLE/"长文案策划样例.md").read_text(encoding="utf8"),False)
        f.update(mode="预告",confirmed=True)
        self.assertEqual(layout.choose_layout("auto",f),"invite")
        scene = story.workshop_scene(f)
        result = dict(opening="香樟叶的正面和叶背，哪一面更有意思？",
                      turn="翻过来，看看手指下的纹路。", ending="下次翻书，就能用上这张书签了。")
        self.assertEqual(story.check_prose(scene,result),result)
        with self.assertRaises(ValueError):
            story.check_prose(scene,dict(result,ending="在书签上给朋友留言。"))
        with patch.object(local_writer, "available",return_value=True),\
             patch.object(local_writer, "write",return_value=result) as writer:
            item=center.create(dict(facts=f,layout="story"),store=self.root)
        self.assertNotIn("朋友",writer.call_args.args[0])
        self.assertEqual(item["theme"],"desk")
        self.assertEqual(item["inlineCount"],0)
        self.assertNotEqual(item["decoration"]["subject"],"trail")
        body=item["copy"]["body"]
        for key in ("滚墨","裁成书签",result["ending"],f["signup"]):
            self.assertIn(key,body)
        for word in ("匿名","团辅","贴纸","挫折","失败"):
            self.assertNotIn(word,body)

    def test_wrap_only_adds_soft_breaks(self):
        for source,block in [
            ("如果朋友发来一句“我真笨”，你可能会先问怎么了。",dict(type="paragraph",role="intro")),
            ("题目——有一定字数的完整活动名称",dict(type="paragraph",role="notice")),
            (sample()["date"],dict(type="fact",label="时间")),
            ("报名方式不变，"+"请核对本人填写的各项内容，"*3+"名额 5 人，报名成功以邮件为准",dict(type="fact",label="报名")),
        ]:
            printed=layout.reading_lines(block,source)
            self.assertIn("\n",printed)
            self.assertEqual(printed.replace("\n",""),source)

    def test_balanced_sentences_preserve_words_and_quotes(self):
        for sentence in ("打开手里的纸，先看看别人的画，再写几句话，不用署名。",
                         "这张纸传回来了。现在想想刚才的事。试着换个说法。",
                         "看看“第一幅画，第二幅画”，选一张你喜欢的。"):
            printed = layout.reading_lines(dict(type="paragraph",role="scene"),sentence)
            self.assertIn("\n",printed)
            self.assertEqual(printed.replace("\n",""),sentence)
            self.assertNotIn("画，\n第二",printed)
            self.assertTrue(all(len(row)>1 for row in printed.splitlines()))
        self.assertEqual(layout.scene_lines("这一段没有合适的标点就不在词语中途添加断行。"),
                         "这一段没有合适的标点就不在词语中途添加断行。")

    def test_weekday_campus_and_account_stay_together(self):
        fields=[
            ("时间", "2026 年 3 月 22 日（周日）14:00—15:30", "\n（周日）14:00"),
            ("地点", "中心校区社团活动中心二楼剧场", "校区\n社团"),
            ("报名", "线上报名。在微信公众号“小麦社团学生协会”发布的推文中，通过表单填写个人信息，名额 16 人，报满为止。", "\n“小麦社团学生协会”发布的\n推文中，通过")
        ]
        for label,value,expected in fields:
            wrapped=layout.reading_lines(dict(type="fact",label=label),value)
            self.assertIn(expected,wrapped)
            self.assertEqual(wrapped.replace("\n",""),value)
        self.assertEqual(layout.reading_lines(dict(type="paragraph",role="sharing"),
                                              "只听一听。大家不必轮流发言。"),
                         "只听一听。\n大家不必轮流发言。")

    def test_editing_and_attribution_do_not_count_unmodified_lines(self):
        f=sample()
        scene=story.spine(f)
        raw=story.first_pass(scene)
        edited=dict(raw,opening=raw["opening"].replace("如果","要是").replace("“","‘").replace("”","’"))
        sources={}
        draft,_,provider=story.compose(f,ask=lambda _:edited,sources=sources)
        self.assertEqual(sources["开场"],provider)
        self.assertTrue(all(x=="按材料整理" for name,x in sources.items() if name!="开场"))
        self.assertIn("“我真笨”",draft["body"])
        self.assertIn(raw["back"],draft["body"].replace("\n",""))
        self.assertNotIn("‘",draft["body"])
        with self.assertRaises(ValueError):
            story.check_prose(scene,dict(raw,back=raw["back"]+"你说呢？"))

    def test_observation_and_unverified_steps(self):
        f=center.extract((SAMPLE/"长文案策划样例.md").read_text(encoding="utf8"),False)
        scene=story.workshop_scene(f)
        raw=story.observation_outline(scene)
        self.assertIn("叶背",raw["opening"])
        self.assertIn("书签",raw["ending"])
        self.assertEqual(story.check_prose(scene,raw),raw)
        for turn in ("把叶子穿绳做书签。",scene["actions"][0],"这就是秋天的密码。"):
            with self.assertRaises(ValueError):
                story.check_prose(scene,dict(raw,turn=turn))
        self.assertEqual(story.observation_outline(dict(scene,intro="一起做点东西。")), {})

    def test_model_scope_and_fallback(self):
        f = sample()
        scene = story.spine(f)
        self.assertEqual(story.check_prose(scene, response()), response())
        for key, value in (
            ("opening", "昨天我遇到一个朋友，画了一台手机。"),
            ("turn", "我也会先安慰自己没关系。"),
            ("front", "纸在五个人手里传三轮，写一张纸条。"),
            ("front", "你可以在纸上写下留言。"),
            ("back", "朋友和你一起翻面写。"),
            ("back", "朋友遇到这件事，翻面再写，或等一年后再来取。"),
            ("ending", "现场报名送学分。"), ("ending", "一定会治愈所有的焦虑。"),
            ("ending", "扫码预约名师。"), ("ending", "明天到九楼。"),
            ("ending", "下次请联系 13800000000。"), ("ending", "<img src=x>。"),
            ("ending", ["无效"])):
            raw = dict(response(), **{key:value})
            with self.subTest(key=key,value=value):
                with self.assertRaises(ValueError):
                    story.check_prose(scene, raw)
        with patch.object(local_writer, "available", return_value=True), \
             patch.object(local_writer, "write", side_effect=ValueError("超时")) as write:
            notes = []
            draft, _, provider = story.compose(f, notes=notes)
            self.assertEqual(provider, "本地策划案改写")
            self.assertIn(f["signup"], draft["body"])
            self.assertEqual(len(notes), 1)
            write.assert_called_once()
        with patch.object(local_writer, "write", side_effect=AssertionError()) as write:
            story.compose(f, local=False)
            write.assert_not_called()

    def test_local_worker_does_not_send_prompt_in_argv(self):
        with patch.object(local_writer, "available", return_value=True), \
             patch("model.local_writer.subprocess.run") as command:
            command.return_value = subprocess.CompletedProcess([], 0, '{"ok":true}', '')
            self.assertEqual(local_writer.write('仅供本机'), {"ok": True})
            args, kwargs = command.call_args
            self.assertNotIn("仅供本机", args[0])
            self.assertEqual(kwargs["input"], "仅供本机")
            self.assertEqual(kwargs["env"]["HF_HUB_OFFLINE"], "1")
            self.assertIn("-I", args[0])
            command.return_value = subprocess.CompletedProcess([], 0, 'unusable', '')
            with self.assertRaises(ValueError):
                local_writer.write('另一次')
            command.return_value = subprocess.CompletedProcess([], 0, '{}', '')
            self.assertEqual(local_writer.write('正常释放'), {})

    def test_word_images_provenance_and_facts(self):
        f = sample()
        with patch.object(local_writer, "available", return_value=True), \
             patch.object(local_writer, "POLISH_ONLY", False), \
             patch.object(local_writer, "write", return_value=response()) as writer:
            item = center.create(dict(facts=f, credits={"文案": "编辑小组"}), store=self.root)
        writer.assert_called_once()
        self.assertEqual((item["theme"], item["palette"]["layout"]), ("folio", "story"))
        self.assertEqual(item["inlineCount"], 1)
        folder = self.root/item["id"]
        report = studio.read(folder/"审核.json")
        self.assertIn("插画库", report["art_source"])
        self.assertEqual(report["paragraph_sources"]["传阅"], "按材料整理")
        self.assertEqual(report["paragraph_sources"]["开场"], local_writer.PROVIDER)
        self.assertEqual(item["paragraphSources"], report["paragraph_sources"])
        self.assertEqual(item["artSource"], report["art_source"])
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["response_hash"], studio.checksum(item["copy"]))
        self.assertFalse(report["layout"].get("frontloaded", False))
        self.assertIn(editorial.DUAL, item["warnings"])
        self.assertIn(editorial.PAST, item["warnings"])
        for name in ("秀米带图稿.docx", studio.LIGHT_WORD):
            doc = Document(folder/name)
            text = "\n".join(p.text for p in doc.paragraphs)
            for key in ("name", "date", "place", "audience", "signup", "deadline"):
                self.assertIn(f[key], text.replace("\n", ""))
            for needed in ["文案丨编辑小组", editorial.ARCHIVE, "不打分", "不外传", "可以不分享", "材料由社团提供"]:
                self.assertIn(needed, text)
            self.assertNotIn("待填", text)
            self.assertNotIn("13900000453", text)
            self.assertLess(text.index("贴纸"), text.index(f["signup"]))
            self.assertLess(text.index(editorial.ARCHIVE), text.index(f["signup"]))
            self.assertIn("怎么了",text)
            self.assertGreaterEqual(len(doc.inline_shapes),2)
        plan = studio.read(folder/"版式.json")
        keys = [b.get("asset") for b in plan["blocks"] if b["type"]=="image"]
        self.assertEqual(keys, ["hero","inline01"])
        with ZipFile(folder/"秀米带图稿.docx") as doc:
            blobs = {sha256(doc.read(n)).hexdigest() for n in doc.namelist() if n.startswith("word/media/")}
        for asset in plan["assets"].values():
            self.assertIn(asset["sha256"], blobs)
        svg = ET.parse(folder/"海报与封面"/"海报.svg").getroot()
        labels = {node.get("id"):node.text for node in svg.iter() if node.tag.endswith("}text")}
        for key, expected in (("event",f["name"]),("date",f["date"]),("location",f["place"]),("access","本场活动已结束")):
            self.assertEqual("".join(v for k,v in labels.items() if k==key or k.startswith(key+"-")),expected)
        self.assertIn("往期", labels["mark"])
        self.assertNotIn(f["signup"],"".join(filter(None,labels.values())))
        self.assertNotIn("deadline",labels)

    def test_change_anchor_no_duplicate_or_mutation(self):
        f = sample()
        with patch.object(local_writer,"write",side_effect=AssertionError()) as model:
            item = center.create(dict(facts=f,localWriter=False),store=self.root)
            path = self.root/item["id"]
            src = path/"秀米带图稿.docx"
            stock = src.read_bytes()
            copy = item["copy"]
            change = dict(copy,body=copy["body"].replace("贴上一枚贴纸","选一枚贴纸贴上"))
            edit = center.create(dict(facts=f,theme=item["theme"],copy=change,previous=item["id"]),store=self.root)
            self.assertEqual(edit["inlineCount"],1)
            self.assertIn("选一枚贴纸贴上",edit["copy"]["body"])
            self.assertTrue(any("配套插图" in x for x in edit["warnings"]))
            self.assertEqual(stock,src.read_bytes())
            original = item["gallery"][0]
            removal = center.reflow(dict(id=item["id"],editPhotos=[dict(original, remove=True)],
                                         articleOnly=True),store=self.root)
            self.assertEqual(removal["copy"],item["copy"])
            self.assertEqual(removal["paragraphSources"],item["paragraphSources"])
            self.assertEqual(removal["artSource"],item["artSource"])
            self.assertNotIn("paragraphSources",edit)
            self.assertEqual(removal["inlineCount"],0)
            self.assertEqual(stock,src.read_bytes())
            model.assert_not_called()

    def test_manual_art_is_not_mixed_with_paired_stock(self):
        result = center.create(dict(facts=sample(),theme="garden",localWriter=False),store=self.root)
        self.assertEqual(result["theme"],"garden")
        self.assertEqual(result["inlineCount"],0)
        self.assertNotIn("art_source",studio.read(self.root/result["id"]/"审核.json"))
