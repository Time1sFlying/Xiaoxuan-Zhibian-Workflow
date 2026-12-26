"""Invitation order, interchangeable Word files and offline reflow on synthetic facts."""

import base64
from io import BytesIO
import json
from pathlib import Path
from random import Random
from subprocess import TimeoutExpired
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from docx import Document
from lxml import html
from PIL import Image

from model import center, decoration, drafts, layout, studio, word, word_preview
from model.corpus import read


class ChapterArtTest(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        example = read(Path(__file__).with_name("stargazing.json"))
        self.facts, self.copy = example["facts"], example["copy"]
        self.theme = dict(example["theme"], layout="invite", decoration="auto")
        self.source = studio.markdown(self.facts, self.copy)
        for target in ("model.center.ask", "model.painting.generate", "urllib.request.urlopen"):
            secret = patch(target, side_effect=AssertionError("Local proof must not use a model"))
            self.addCleanup(secret.stop)
            self.addCleanup(secret.start().assert_not_called)

    def generate(self, name="demo", **kwargs):
        dest = self.root / name
        studio.generate(self.facts, lambda _: self.copy, dest, theme=self.theme,
                        posters=False, **kwargs)
        return dest

    def test_whole_information_group_follows_lead(self):
        self.assertEqual(layout.choose_layout("auto", self.facts), "invite")
        plan = layout.build(self.facts, self.copy, self.source, self.theme)
        self.assertTrue(plan["frontloaded"])
        lines = [layout.plain(b) for b in plan["blocks"]]
        self.assertLess(lines.index("这回，绕一下白桥吧。"), lines.index("活动信息"))
        i = lines.index("活动信息")
        self.assertEqual(lines[i + 1:i + 4], [self.facts[k] for k in ("date", "place", "signup")])
        self.assertIn("遇到阴雨，当晚取消", lines[i + 4])
        self.assertEqual(lines[i + 5], "我只路过，也能看吗？")
        self.assertEqual([2, 0, 1], decoration.select("auto", self.facts, plan)["stages"])
        by_name = self.source.replace("## 活动信息", "## " + self.facts["name"])
        self.assertTrue(layout.build(self.facts, self.copy, by_name, self.theme)["frontloaded"])

    def test_incomplete_ambiguous_or_unrelated_groups_stay_put(self):
        signup = self.facts["signup"]
        for text in [
            self.source.replace(signup, "参与要求是" + signup),
            self.source.replace("## 活动信息", "## 沿着河边走"),
            self.source.replace("## 活动信息", self.facts["date"] + "\n\n## 活动信息"),
            self.source.replace("## 活动信息", "## 活动信息\n\n" + self.facts["date"]),
            self.source.replace("## 活动信息", "## 活动信息\n\n" + "长段" * 256),
            self.source.replace("## 活动信息", "---\n\n## 活动信息"),
        ]:
            control = layout.build(self.facts, self.copy, text)
            proposed = layout.build(self.facts, self.copy, text, self.theme)
            self.assertFalse(proposed.get("frontloaded"))
            self.assertEqual(control["blocks"], proposed["blocks"])
        for mode in ("回顾", "通知"):
            plan = dict(control, layout="invite", mode=mode)
            layout.arrange(plan)
            self.assertFalse(plan.get("frontloaded"))

    def test_subject_and_density_choices(self):
        plan = layout.build(self.facts, self.copy, self.source, self.theme)
        self.assertEqual(decoration.select("auto", self.facts, plan)["style"], "slim")
        field = dict(plan, layout="field")
        paper = dict(self.facts, name="校园插画小展", mode="回顾")
        pick = decoration.select("auto", paper, field)
        self.assertEqual((pick["subject"], pick["style"]), ("paper", "scene"))
        for facts, target in [
            (dict(self.facts, mode="通知"), field),
            (dict(self.facts, name="跑步", account="田径社"), field),
            (self.facts, dict(plan, layout="campus")),
            (self.facts, dict(plan, blocks=[])),
            (self.facts, dict(plan, blocks=[{"type":"section"}] * 9)),
        ]:
            self.assertIsNone(decoration.select("auto", facts, target))
        with self.assertRaises(ValueError):
            decoration.select("../invalid", self.facts, plan)

    def test_identical_photos_shared_exactly_and_headings_still_editable(self):
        photo = self.root / "photo.png"
        Image.frombytes("RGB", (480, 320), Random(12).randbytes(480*320*3)).save(photo)
        raw = photo.read_bytes()
        self.copy["body"] = self.copy["body"].replace("## 想多待", "## 02 想多待")
        dest = self.generate(art=photo)
        plan = read(dest / "版式.json")
        self.assertEqual(len({b["id"] for b in plan["blocks"]}), len(plan["blocks"]))
        self.assertEqual(len({plan["assets"][f"chapter{i}"]["sha256"] for i in range(1,4)}), 3)
        body = (dest / "秀米带图稿.docx").read_bytes()
        other = (dest / word_preview.OTHER_WORD).read_bytes()
        self.assertEqual(raw, (dest / "素材/主视觉.png").read_bytes())
        tree = html.fromstring((dest / "Word导入预览.html").read_text(encoding="utf8"))
        pieces = json.loads(tree.get_element_by_id("otherPayload").text)
        self.assertTrue(any(isinstance(part, list) for part in pieces))
        self.assertEqual(other, b"".join(body[a[0]:a[1]] if isinstance(a,list)
                                         else base64.b64decode(a, validate=True) for a in pieces))
        self.assertNotIn(str(self.root), tree.text_content())
        for content, height in [(body,76), (other,156)]:
            doc = Document(BytesIO(content))
            self.assertEqual([p.text for p in doc.paragraphs if p.style.name=="Heading 2"],
                             ["活动信息", "我只路过，也能看吗？", "02 想多待一会儿呢？"])
            with ZipFile(BytesIO(content)) as archive:
                self.assertIsNone(archive.testzip())
                data = [archive.read(n) for n in archive.namelist() if n.startswith("word/media/")]
            self.assertIn(raw, data)
            self.assertEqual([Image.open(BytesIO(b)).size for b in data].count((1080,height)), 3)
        self.assertEqual(len(Document(dest / word_preview.LIGHT_WORD).inline_shapes), 1)
        self.assertFalse(list(dest.glob("*.part")))
        blank = html.fromstring(word_preview.blank_page())
        self.assertFalse(blank.get_element_by_id("otherPayload").text)
        self.assertNotIn(self.facts["name"], blank.text_content())

    def test_failed_or_oversized_alternative_preserves_primary(self):
        real_draw = word.ornament
        def fail_on_second(ink, accent, which):
            if which.startswith("moon-scene-"):
                raise TimeoutExpired("node", 20)
            return real_draw(ink, accent, which)
        with patch.object(word, "ornament", side_effect=fail_on_second):
            failure = self.generate("timeout")
        self.assertIn("分节对照稿生成失败", str(read(failure/"审核.json")["warnings"]))
        with patch.object(word_preview, "MAX_COMPANION_BYTES", 1), patch.object(studio, "MAX_COMPANION_BYTES", 1):
            big = self.generate("large")
        with patch.object(word, "ornament", return_value=None):
            bare = self.generate("fallback")
        self.assertNotIn("decoration", read(bare/"版式.json"))
        for dest in (failure,big,bare):
            self.assertFalse((dest / word_preview.OTHER_WORD).exists())
            self.assertFalse(list(dest.glob("*.part")))
            doc = Document(dest / "秀米文字稿.docx")
            self.assertIn(self.facts["signup"], "\n".join(p.text for p in doc.paragraphs))

    def test_center_reflow_keeps_original_and_recovery_uses_primary(self):
        with patch.object(center, "OUT", self.root):
            original = center.create(dict(facts=self.facts, copy=self.copy, theme="lake"))
            path = self.root / original["id"] / "秀米带图稿.docx"
            before = path.read_bytes()
            self.assertEqual(original["decoration"]["style"], "slim")
            self.assertIn("other", original["available"])
            old = center.reflow(dict(id=original["id"], articleOnly=True, decoration="original"))
            self.assertIsNone(old["decoration"])
            self.assertNotIn("other", old["available"])
            new = center.reflow(dict(id=old["id"], articleOnly=True, decoration="scene"))
            self.assertEqual(new["copy"], original["copy"])
            self.assertEqual(new["decoration"]["style"], "scene")
            self.assertEqual(path.read_bytes(), before)
        recover = self.root / "recovered"
        drafts.recover(recover, self.facts, self.copy, None, self.theme, [], "本地")
        tree = html.fromstring((recover/"Word导入预览.html").read_text(encoding="utf8"))
        self.assertEqual(base64.b64decode(tree.get_element_by_id("payload").text),
                         (recover/"秀米文字稿.docx").read_bytes())
        self.assertTrue(tree.get_element_by_id("otherPayload").text)
