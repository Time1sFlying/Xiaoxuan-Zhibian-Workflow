"""The medium may change. Its subject, participation rules and provenance may not."""
import base64
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from unittest import TestCase

from model import center, guided_poster, painting, scene_art as art, section_copy, visual


PUBLIC = {
    "acoustic": "教室里有吉他弹唱。",
    "tote": "自己动手手绘帆布袋。",
    "joinery": "同学们用木条拼装一座榫卯拱桥。",
    "pourclub": "咖啡师示范手冲咖啡和拿铁拉花。",
}


def sample(text):
    return dict(mode="预告", name="社团日", detail=text, signup="内部测试入口", date="2032年9月7日")


class MediumTests(TestCase):
    def test_one_subject_across_media_and_suggestions(self):
        self.assertFalse(art.ERRORS)
        for key, text in PUBLIC.items():
            with self.subTest(subject=key):
                facts = sample(text)
                self.assertEqual(art.match(facts), key)
                self.assertEqual(art.select(key, "auto"), key)
                self.assertEqual(set(art.choices(key)), set(art.MEDIA))
                first = "photo" if key in ("tote", "pourclub") else "anime"
                self.assertEqual(art.preferred(key, "预告"), first)
                self.assertNotEqual(art.preferred(key, "回顾"), "photo")
                for medium in art.MEDIA:
                    matched = art.select(key, medium)
                    self.assertEqual(art.choices(matched), art.choices(key))
                    self.assertEqual(art.ART[matched]["require"], art.ART[key]["require"])
                    text_prompt = painting.prompt(dict(facts, artStyle=medium), "")
                    self.assertIn(art.DIRECTIONS[medium], text_prompt)
                    for k in ("signup", "date"):
                        self.assertNotIn(facts[k], text_prompt)

    def test_ambiguous_partial_negative_or_wrong_action_does_not_pick_stock(self):
        for text in ("活动不含吉他弹唱。", "观看视频里的吉他弹唱。", "成品展示，手绘帆布袋。",
                     "体验手冲咖啡。", "台上是吉他弹唱。台下体验手绘帆布袋。", "在校史馆讲座。"):
            with self.subTest(detail=text):
                self.assertEqual(art.match(dict(sample(text), artStyle="anime")), "")
        self.assertEqual(art.choices("garden"), {})
        self.assertEqual(art.select("garden", "photo"), "garden")
        for value in (None, ["photo"], "未知", "../tote"):
            with self.assertRaises(ValueError):
                art.select("tote", value)

    def test_disclosure_is_bound_to_known_photo_or_declared_generation(self):
        data = (art.ROOT / "tote_photo.png").read_bytes()
        prefix = "data:image/png;base64,"
        src = prefix + base64.b64encode(data).decode("ascii")
        self.assertEqual(art.identify(src), "tote_photo")
        self.assertIn("AI生成", art.photo_mark("试稿 · 请勿发布", src, {}))
        self.assertIn("请勿报名", art.photo_mark("往期试稿 · 请勿报名", src, {}))
        self.assertIn("AI生成", art.photo_mark("试稿", None, dict(generatedPhoto=True)))
        for invalid in (prefix + "??", prefix + "QUJD", None, str(art.ROOT / "tote_photo.png")):
            self.assertIsNone(art.identify(invalid))
            self.assertEqual(art.photo_mark("校内试稿", invalid, {}), "校内试稿")

    def test_original_image_round_trip(self):
        with TemporaryDirectory() as directory:
            raw = (art.ROOT / "acoustic_photo.png").read_bytes()
            result = Path(directory) / "hero.png"
            visual.make(result, "garden", BytesIO(raw))
            self.assertEqual(result.read_bytes(), raw)
        for request in [dict(generatedPhoto=True), dict(image="img", generatedPhoto="false")]:
            with self.assertRaises(ValueError):
                center.uploaded_generated(request)

    def test_disclosure_follows_one_uploaded_image(self):
        with TemporaryDirectory() as directory:
            store = Path(directory)
            image = base64.b64encode((art.ROOT / "garden.png").read_bytes()).decode()
            facts = dict(sample(PUBLIC["tote"]), account="手绘社", place="画室", confirmed=True,
                         signup="在社团内预约。")
            uploaded = center.create(dict(facts=facts, guided=True, image=image, layout="feature",
                                          generatedPhoto=True, localWriter=False), store=store)
            self.assertTrue(uploaded["palette"]["generatedPhoto"])
            self.assertIn("AI生成", (store / uploaded["id"] / "海报与封面/海报.svg").read_text())
            kept = center.reflow(dict(id=uploaded["id"], theme="lake", articleOnly=True), store=store)
            new = center.reflow(dict(id=kept["id"], image=image, articleOnly=True), store=store)
            for version, count in ((uploaded, 1), (kept, 1), (new, 0)):
                self.assertEqual(version["copy"], uploaded["copy"])
                with ZipFile(store / version["id"] / "秀米排版稿.docx") as doc:
                    self.assertEqual(doc.read("word/document.xml").decode().count(art.PHOTO_NOTE), count)

    def test_mixed_script_uses_a_horizontal_title(self):
        self.assertTrue(guided_poster.column_title("教学楼音乐主题派对"))
        self.assertTrue(guided_poster.column_title("书页之间——阅读分享活动"))
        self.assertFalse(guided_poster.column_title("帆布袋 DIY"))
        self.assertFalse(guided_poster.column_title("小组实拍作品交流与展示工作坊"))


class SectionCopyTests(TestCase):
    def test_lessons_and_local_order(self):
        for line, rule in [("现场弹唱", "stage"), ("拼装小桥", "make"), ("投篮接力", "play"),
                           ("得分规则", "score"), ("没报上也能观看表演", "access"),
                           ("观看展览", "view"), ("春天", "scene")]:
            self.assertEqual(section_copy.lesson(line)[0], rule)
        self.assertIn("去听", section_copy.instruct("有吉他弹唱。")[1])
        self.assertIn("能否参加", section_copy.instruct("没报上可以旁听。")[1])
        self.assertIn("材料", section_copy.instruct("动手拼装。")[1])
        text = "桌上放着白纸。试着用铅笔画一棵树。给树叶上色。展示作品。"
        result = section_copy.local(text)
        self.assertIn("## ", result)
        self.assertEqual("".join(s for s in result.splitlines() if not s.startswith("## ")), text)

    def test_heading_cannot_replace_a_condition(self):
        condition = "没报上也可以参加讲座。"
        fact = sample("来听主题分享。"+condition)
        raw = dict(body=["来听主题分享。", "## 还能进门吗？", condition])
        self.assertEqual(section_copy.prepare(raw, fact)["body"], raw["body"])
        for body in (["来听主题分享。", "## "+condition, "见面聊聊。"],
                     raw["body"]+[condition], raw["body"]+["## 尾声"],
                     [condition+"\n下一环节"], ["## 试试手气"]):
            with self.assertRaises(ValueError):
                section_copy.prepare(dict(body=body), fact)
        for title in ("## 截止时间", "## 中奖 20 人", "## 报名入口", "## 活动目的"):
            self.assertEqual(section_copy.prepare(dict(body=["开门了。", title, condition]), fact)["body"],
                             ["开门了。", condition])


class OfflineBookTests(TestCase):
    def test_replay_one_job_without_retaining_intermediate_exports(self):
        import json
        from training.writing import edition_book

        with TemporaryDirectory() as folder:
            base = Path(folder)
            dest = base / "book.html"
            manifest = base / "selection.json"
            row = dict(name="木桥", school="示例大学", kind="策划书", tip="先看桥身。",
                       note="注意展示品和体验品的区别。", job="job.json")
            facts = dict(sample(PUBLIC["joinery"]), account="模型社", name="木制拱桥手作",
                         place="工作室", confirmed=True, signup="在社团内预约。")
            job = dict(facts=facts, reader="club", layout="feature", source="rules", lineStrategy="sections")
            (base / row["job"]).write_text(json.dumps(job), encoding="utf-8")
            manifest.write_text(json.dumps([row]), encoding="utf-8")
            self.assertEqual(edition_book.build(manifest, dest, replay=True), 24)
            self.assertEqual({p.name for p in base.iterdir()}, {"book.html", "selection.json", "job.json"})
            html = dest.read_text(encoding="utf-8")
            self.assertNotIn(str(base), html)
            self.assertNotIn("{{COMPARE_ART}}", html)
            payload = json.loads(edition_book._payload(html, "payload"))["items"][0]
            self.assertEqual(set(payload["versions"]), set(art.MEDIA))
            self.assertEqual(payload["default"], "anime")
            self.assertFalse(payload["baseline"])
            with self.assertRaises(ValueError):
                edition_book.replay_item(base, dict(row, job="../job.json"))
