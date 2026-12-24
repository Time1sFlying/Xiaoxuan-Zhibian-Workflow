"""Protect file-only Word previews, position anchors and the original DOCX."""

import base64
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import unquote
from zipfile import ZipFile

from docx import Document
from lxml import html

from model.corpus import read
from model.demo import SAMPLE
from model.layout import add_pictures, build, plain
from model.studio import generate, markdown
from model.word_preview import TEMPLATE, write_preview


class WordPreview(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.facts = read(SAMPLE / "preview.json")
        self.copy = read(SAMPLE / "preview.answer.json")
        self.plan = build(self.facts, self.copy, markdown(self.facts, self.copy))
        self.anchor = next(plain(b) for b in self.plan["blocks"] if b["type"] == "paragraph")
        self.art = SAMPLE / "art.png"

    def test_preview_snapshot_is_the_exact_file_not_recreated_body(self):
        word = self.root / "草稿 & '特殊字符'.docx" if os.name == 'nt' else self.root / '草稿"><script> &.docx'
        doc = Document()
        doc.add_paragraph("应当作为文字显示 <img src='/a' onerror='alert(1)'>")
        doc.save(word)
        page = write_preview(word, self.root / "sub" / "预览.html")
        markup = page.read_text(encoding="utf-8")
        self.assertNotIn(word.name, markup)
        tree = html.fromstring(markup)
        payload = tree.get_element_by_id("payload")
        self.assertEqual(base64.b64decode(payload.get("data-name")).decode(), word.name)
        self.assertEqual(base64.b64decode(payload.text, validate=True), word.read_bytes())
        self.assertFalse(tree.xpath("//script[@src]|//iframe|//link|//img[@src]"))
        self.assertIn("connect-src 'none'", tree.xpath("//meta[@http-equiv]/@content")[0])

    def test_positioned_images_with_and_without_hero(self):
        for hero in (None, self.art):
            with self.subTest(hero=bool(hero)), patch("model.word.ornament",return_value=None):
                out = self.root / ("有主图" if hero else "无主图")
                insertion = dict(after=self.anchor, path=self.art, alt="第二幅图 <&> 仍是文字")
                report = generate(self.facts, lambda _: self.copy, out,
                                  art=hero, insertions=[insertion], png=False)
                self.assertTrue(report["layout"]["art"])
                plan = read(out / "版式.json")
                anchor = next(i for i,b in enumerate(plan["blocks"]) if plain(b)==self.anchor)
                self.assertEqual(plan["blocks"][anchor + 1]["asset"], "inline01")
                self.assertEqual(plan["assets"]["inline01"]["path"],"素材/正文图-01.png")
                self.assertEqual((out / "素材/正文图-01.png").read_bytes(), self.art.read_bytes())
                self.assertEqual(len({b["id"] for b in plan["blocks"]}),len(plan["blocks"]))
                word = out / "秀米带图稿.docx"
                doc = Document(word)
                self.assertEqual(doc.paragraphs[anchor].text,self.anchor)
                self.assertEqual(len(doc.inline_shapes), 2 if hero else 1)
                self.assertEqual(doc.paragraphs[anchor+1]._p.xpath(".//wp:docPr/@descr"),[insertion["alt"]])
                with ZipFile(word) as parts:
                    self.assertIsNone(parts.testzip())
                target = html.fromstring((out / "图文预览.html").read_text())
                self.assertEqual(target.xpath('//img/@alt')[-1],insertion["alt"])
                self.assertFalse(target.xpath('//script'))
                handoff = html.fromstring((out / "打开预览.html").read_text())
                href = handoff.xpath('//a[.="看 Word 导入预估"]/@href')[0]
                page = html.fromstring((out / unquote(href)).read_text())
                self.assertEqual(base64.b64decode(page.get_element_by_id("payload").text), word.read_bytes())

    def test_reject_non_unique_and_missing_positions_before_loading_files(self):
        block = next(b for b in self.plan["blocks"] if plain(b) == self.anchor)
        self.plan["blocks"].append(block.copy())
        for anchor in (self.anchor,"稿子里没有这一段"," "):
            with self.subTest(anchor=anchor), self.assertRaises(ValueError):
                add_pictures(self.plan, None, [dict(after=anchor,path="不存在.png",alt="插画")])
        self.assertFalse(self.plan["assets"])

    def test_cover_in_full_package_is_separate_from_word_body(self):
        target = self.root / "带封面"
        generate(self.facts, lambda _: self.copy, target, art=self.art, png=True)
        page = html.fromstring((target / "Word导入预览.html").read_text())
        double = (target / "海报与封面/双图封面.png").read_bytes()
        self.assertEqual(base64.b64decode(page.get_element_by_id("coverPayload").text), double)
        word = target / "秀米带图稿.docx"
        with ZipFile(word) as doc:
            for path in doc.namelist():
                if path.startswith("word/media/"):
                    self.assertNotEqual(doc.read(path), double)
        with self.assertRaisesRegex(ValueError, "拼接封面"):
            write_preview(word, self.root / "invalid.html", cover=self.art)
        self.assertFalse((self.root / "invalid.html").exists())

    def test_reject_bad_input_without_overwriting_word_or_template(self):
        word = self.root / "a.docx"
        word.write_bytes(b"bad package")
        out = self.root / "a.html"
        with self.assertRaises(ValueError):
            write_preview(word,out)
        self.assertFalse(out.exists())
        self.assertEqual(word.read_bytes(),b"bad package")
        Document().save(word)
        for dest in (word,TEMPLATE):
            with self.assertRaises(ValueError):
                write_preview(word,dest)
        self.assertIn("{{DOCX_DATA}}",TEMPLATE.read_text(encoding="utf-8"))
