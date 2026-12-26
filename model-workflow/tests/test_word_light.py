"""The optional Xiumi companion preserves article content and the original Word."""
from base64 import b64decode
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from docx import Document
from lxml import html
from PIL import Image

from model import studio, word
from model.corpus import read
from model.demo import SAMPLE
from model.word_preview import blank_page, write_preview


class LightWordTest(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.facts = read(SAMPLE / "preview.json")
        self.copy = read(SAMPLE / "preview.answer.json")

    def generate(self, name, **kwargs):
        target = self.root / name
        studio.generate(self.facts, lambda _: self.copy, target, posters=False,
                        theme={"layout": "club"}, **kwargs)
        return target

    @staticmethod
    def picture(mode="RGB", orientation=None):
        raw = BytesIO()
        img = Image.new(mode, (1350, 900), (25,45,75,128) if mode=="RGBA" else (25,45,75))
        if orientation:
            img.getexif()[274] = orientation
        img.save(raw, "PNG", compress_level=0, exif=img.getexif())
        return raw.getvalue()

    def test_compression_respects_aspect_alpha_and_exif(self):
        for mode, orientation, wh, fmt in (("RGB",None,(1080,720),"JPEG"),
                                           ("RGB",6,(900,1350),"JPEG"),
                                           ("RGBA",None,(1080,720),"PNG")):
            with self.subTest(mode=mode, orientation=orientation):
                raw = self.picture(mode, orientation)
                packed = word.compact_picture(raw)
                self.assertLess(len(packed), len(raw))
                with Image.open(BytesIO(packed)) as img:
                    self.assertEqual((img.size, img.format), (wh, fmt))
                    if mode == "RGBA":
                        self.assertEqual(img.getpixel((0,0))[3],128)
                self.assertEqual(word.compact_picture(packed),packed)

    def test_separators_are_text_and_inline_photos_stay_in_order(self):
        art = self.root / "hero.png"
        art.write_bytes(self.picture())
        out = self.generate("两稿", art=art, insertions=[
            dict(after="叶背才是印版", path=SAMPLE / "art.png", alt="活动现场", caption="照片说明")
        ])
        plan = read(out / "版式.json")
        old, small = out / "秀米带图稿.docx", out / word.LIGHT_WORD
        a, b = Document(old), Document(small)
        self.assertEqual(a.core_properties.title,b.core_properties.title)
        self.assertEqual(a.core_properties.subject,b.core_properties.subject)
        self.assertEqual(len(b.inline_shapes),2)
        self.assertLess(small.stat().st_size,old.stat().st_size)
        self.assertEqual((out / plan["assets"]["hero"]["path"]).read_bytes(),art.read_bytes())
        expected = {"ornament":"·　·　·","rule":"——"}
        for block, p, q in zip(plan["blocks"], a.paragraphs, b.paragraphs, strict=True):
            self.assertEqual(q.text,expected.get(block["type"],p.text))
            if block["type"] == "image":
                self.assertEqual(q._p.xpath(".//wp:docPr/@descr"),[block["alt"]])
        self.assertIn("照片说明", [p.text for p in b.paragraphs])
        with ZipFile(old) as z:
            self.assertTrue(any(z.read(n)==art.read_bytes() for n in z.namelist() if n.startswith("word/media/")))
        page = html.fromstring((out / "Word导入预览.html").read_text(encoding="utf8"))
        for key, path in (("payload",old),("litePayload",small)):
            el = page.get_element_by_id(key)
            self.assertEqual(b64decode(el.get("data-name")).decode(),path.name)
            self.assertEqual(b64decode(el.text,validate=True),path.read_bytes())
        self.assertFalse(page.xpath("//script[@src]|//iframe|//link|//img[@src]"))

    def test_light_failure_or_large_files_leave_primary_usable(self):
        with patch("model.word.compact_picture",side_effect=OSError("image failed")):
            out = self.generate("保留", art=SAMPLE / "art.png")
        self.assertTrue((out / "秀米带图稿.docx").is_file())
        self.assertFalse((out / word.LIGHT_WORD).exists())
        self.assertFalse(list(out.glob("*.part")))
        self.assertIn("轻量 Word 生成失败",str(read(out/"审核.json")["warnings"]))
        self.assertNotIn("下载轻量 Word",(out / "打开预览.html").read_text(encoding="utf8"))
        with patch("model.studio.MAX_COMPANION_BYTES",1):
            large = self.generate("仅下载",art=SAMPLE / "art.png")
        self.assertTrue((large / word.LIGHT_WORD).is_file())
        page = html.fromstring((large / "Word导入预览.html").read_text(encoding="utf8"))
        self.assertFalse(page.get_element_by_id("litePayload").text)
        self.assertTrue(page.get_element_by_id("payload").text)

    def test_second_file_is_checked_and_blank_reader_contains_no_snapshot(self):
        first, second = self.root/"first.docx", self.root/"second.docx"
        Document().save(first)
        second.write_bytes(b"invalid")
        with self.assertRaises(ValueError):
            write_preview(first,self.root/"bad.html",light=second)
        self.assertFalse((self.root/"bad.html").exists())
        page = html.fromstring(blank_page())
        for element in ("payload","litePayload","coverPayload"):
            self.assertFalse(page.get_element_by_id(element).text)
        self.assertIn("connect-src 'none'",page.xpath("//meta[@http-equiv]/@content")[0])
