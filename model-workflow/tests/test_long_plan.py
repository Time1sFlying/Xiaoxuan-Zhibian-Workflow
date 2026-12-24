"""Offline regression tests for long campus plans and optional graphics failures."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from xml.etree import ElementTree as ET

from docx import Document

from model.corpus import dump, read
from model.demo import SAMPLE
from model.materials import intake
from model.poster import design, width, wrap
from model.studio import generate
from model.trial import fixture, plan_fixture


class LongPlan(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "v1"
        self.f, self.c = fixture()
        self.write = Mock(return_value=self.c)
        self.art = SAMPLE / "art.png"

    def test_realistic_docx_structure(self):
        doc = Document()
        for line in (SAMPLE / "长文案策划样例.md").read_text(encoding="utf8").splitlines():
            doc.add_paragraph(line)
        doc.add_paragraph("学分认定另见素拓网")
        path = self.root / "input.docx"
        doc.save(path)
        result = intake([path])
        self.assertFalse(result["facts"]["confirmed"])
        facts, copy, warnings = plan_fixture(path)
        self.assertTrue(facts["demo"])
        self.assertIn("请勿发布", copy["body"])
        self.assertNotIn("物料", str(copy))
        self.assertIn("素拓网", str(warnings))
        self.assertEqual(facts["signup"], result["facts"]["signup"])
        self.assertEqual(result["missing"], ["mode"])
        self.assertEqual(len(result["facts"]["name"]), 24)
        self.assertEqual(len(result["facts"]["signup"]), 70)
        self.assertIn("2. 等墨迹", result["facts"]["detail"])
        self.assertNotIn("物料", result["facts"]["detail"])
        self.assertTrue(result["warnings"])
        self.assertNotEqual(result["facts"]["account"], result["facts"]["organizer"])
        other = self.root / "other.txt"
        other.write_text("活动名称：另一项活动", encoding="utf8")
        self.assertIn("name", intake([path, other])["conflicts"])

    def test_plan_conflicts_are_not_auto_resolved(self):
        p = self.root / "input.md"
        text = (SAMPLE / "长文案策划样例.md").read_text(encoding="utf8")
        p.write_text(text + "\n报名方式：线下报名", encoding="utf8")
        with self.assertRaisesRegex(ValueError, "报名方式"):
            plan_fixture(p)

    def test_exact_title_and_facts_within_bounds(self):
        drawings = design(self.f, self.c, "data:image/png;base64,", {})
        for kind, svg in drawings.items():
            doc = ET.fromstring(svg)
            labels = doc.findall("{http://www.w3.org/2000/svg}text")
            self.assertEqual(len(labels), len({t.get("id") for t in labels}))
            groups = {"event": "name"}
            if kind == "海报":
                groups.update(access="signup", date="date", location="place")
            for prefix, field in groups.items():
                rows = [t for t in labels if t.get("id").split("-")[0] == prefix]
                self.assertEqual("".join(t.text for t in rows), self.f[field])
                if prefix in ("access", "event"):
                    self.assertGreater(len(rows), 1)
            for t in labels:
                x, y, size, track = (int(t.get(k)) for k in ("x", "y", "font-size", "letter-spacing"))
                span = size * width(t.text) + track * (len(t.text) - 1)
                left = x - {"start": 0, "middle": .5, "end": 1}[t.get("text-anchor")] * span
                safe = kind.startswith("秀米") and t.get("id").split("-")[0] in ("event","organization","mark")
                self.assertGreaterEqual(left, 675 if safe else 0)
                self.assertLessEqual(left + span, 1675 if safe else int(doc.get("width")))
                self.assertGreaterEqual(y - size, 0)
                self.assertLess(y, int(doc.get("height")))

    def test_wrapping_never_omits_content(self):
        for text in ("校内 A&B 组，限 30 人。", "工作坊——欢迎你", "abc" * 45, "报名。" * 46):
            for size in (29, 33, 46):
                lines = wrap(text, size, 870)
                self.assertEqual("".join(lines), text)
                self.assertTrue(all(width(s) * size <= 870.01 for s in lines))

    def test_larger_footer_preserves_all_lines(self):
        old = self.f["signup"]
        self.f["signup"] = old * 3
        for field in ("body", "poster"):
            self.c[field] = self.c[field].replace(old, self.f["signup"])
        svg = design(self.f, self.c, "image", {})["海报"]
        doc = ET.fromstring(svg)
        lines = [e for e in doc if e.get("id", "").startswith("access")]
        self.assertEqual("".join(t.text for t in lines), self.f["signup"])
        self.assertLess(int(lines[-1].get("y")), 1720)
        self.assertLess(int(doc.find("{http://www.w3.org/2000/svg}svg").get("height")), 800)

    def test_extreme_text_keeps_article(self):
        value = "请在报名页面确认个人信息。" * 48
        for k in ("body", "poster"):
            self.c[k] = self.c[k].replace(self.f["signup"], value)
        self.f["signup"] = value
        report = generate(self.f, self.write, self.out, art=self.art, png=False)
        self.assertEqual(report["poster_field"], "access")
        self.assertEqual(report["poster_status"], "failed")
        self.assertFalse(report["layout"]["posters"])
        self.assertFalse((self.out / "海报与封面").exists())
        doc = Document(self.out / "秀米带图稿.docx")
        self.assertIn(value, "".join(p.text for p in doc.paragraphs))
        self.assertIn(value, (self.out / "秀米正文.md").read_text(encoding="utf8"))
        self.assertIn("推文已保留", (self.out / "打开预览.html").read_text(encoding="utf8"))

    def test_render_failure_then_replay_without_inference(self):
        def fail(facts, copy, art, out, theme, png):
            out.mkdir()
            (out / "海报.svg").touch()
            raise subprocess.CalledProcessError(1, "private-information")
        draw = Mock(return_value=self.art)
        with patch("model.poster.render", side_effect=fail):
            report = generate(self.f, self.write, self.out, art=draw)
        self.assertEqual(report["poster_status"], "failed")
        self.assertNotIn("private-information", str(report))
        self.assertFalse((self.out / "海报与封面").exists())
        second = self.root / "retry"
        ok = generate(self.f, self.write, second, reuse_from=self.out, png=False)
        self.assertEqual(ok["poster_status"], "svg")
        self.assertTrue((second / "海报与封面/横封面.svg").exists())
        self.assertEqual(read(second / "稿件.json"), self.c)
        draw.assert_called_once()
        self.write.assert_called_once()

    def test_png_failure_keeps_only_complete_vectors(self):
        def fail(paths):
            paths[0].with_suffix(".png").touch()
            raise subprocess.TimeoutExpired("node", 90)
        with patch("model.poster.rasterize", side_effect=fail):
            report = generate(self.f, self.write, self.out, art=self.art)
        self.assertEqual(report["poster_status"], "svg")
        self.assertEqual(report["png_error"], "TimeoutExpired")
        gallery = self.out / "海报与封面"
        self.assertEqual(len(list(gallery.glob("*.svg"))), 4)
        self.assertFalse(list(gallery.glob("*.png")))
        self.assertIn("已保留可编辑 SVG", (self.out / "打开预览.html").read_text(encoding="utf8"))
        self.assertTrue((self.out / "Word导入预览.html").exists())

    def test_failed_art_then_local_image(self):
        error = Mock(side_effect=RuntimeError("secret"))
        report = generate(self.f, self.write, self.out, art=error)
        self.assertTrue((self.out / "秀米文字稿.docx").exists())
        self.assertNotIn("secret", str(report))
        self.assertEqual(report["art_error"], "RuntimeError")
        out = self.root / "second"
        result = generate(self.f, None, out, art=self.art, reuse_from=self.out, posters=False)
        self.assertTrue((out / "秀米带图稿.docx").exists())
        self.assertEqual(result["poster_status"], "skipped")
        self.write.assert_called_once()
        error.assert_called_once()

    def test_cache_rejects_changes_and_callbacks_without_calling_them(self):
        generate(self.f, self.write, self.out, art=self.art, posters=False)
        second = self.root / "second"
        with self.assertRaises(ValueError):
            generate(dict(self.f, place="另一个场地"), self.write, second, reuse_from=self.out)
        with self.assertRaises(ValueError):
            generate(self.f, self.write, second, reuse_from=self.out, art=self.write)
        (self.out / "素材/主视觉.png").write_bytes(b"not an image")
        with self.assertRaisesRegex(ValueError, "主视觉"):
            generate(self.f, self.write, second, reuse_from=self.out)
        dump(self.out / "稿件.json", dict(self.c, title="其他稿件"))
        with self.assertRaisesRegex(ValueError, "稿件"):
            generate(self.f, self.write, second, reuse_from=self.out)
        self.write.assert_called_once()
        self.assertFalse(second.exists())

    def test_fact_errors_still_block_export(self):
        self.c["poster"] = self.c["poster"].replace("30 人", "99 人")
        with self.assertRaisesRegex(ValueError, "报名方式"):
            generate(self.f, self.write, self.out, art=self.art)
        self.assertFalse(self.out.exists())
