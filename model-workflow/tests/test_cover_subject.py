"""Review unknown art in both crops. Keep the original bytes and editable labels."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from xml.etree import ElementTree as ET

from PIL import Image
from model import guided_proof, poster, studio
from model.demo import SAMPLE


class CoverSubject(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.dest = self.root/"秀米居中裁切封面.svg"
        self.png = self.dest.with_suffix(".png")
        self.photo = poster.load_art(SAMPLE/"art.png")
        self.name = "秀米居中裁切封面"
        self.facts = studio.read(SAMPLE/"preview.json")
        self.copy = studio.read(SAMPLE/"preview.answer.json")

    def draw(self, source, layout="letter"):
        return poster.design(self.facts, self.copy, source, dict(layout=layout))

    def test_only_the_original_can_use_the_panorama(self):
        for layout in ("letter", "feature", "story", "invite"):
            with self.subTest(layout=layout):
                result = self.draw(self.photo, layout)
                for svg in result.values():
                    img = ET.fromstring(svg).find(".//{*}image")
                    self.assertEqual(img.get("{http://www.w3.org/1999/xlink}href"), self.photo)
                    self.assertEqual(img.get("preserveAspectRatio"), "xMidYMid meet")
                common = ET.fromstring(result[self.name]).find(".//{*}svg")
                self.assertEqual((common.get("x"), common.get("width")), ("675", "1000"))
        art = poster.load_art(poster.LIBRARY/"folio.png")
        wide = poster.load_art(poster.LIBRARY/"folio-wide.png")
        for layout in ("letter", "story"):
            doc = self.draw(art, layout)[self.name]
            self.assertIn(wide, doc)
            self.assertNotIn(art, doc)

    def test_failed_crop_cannot_pass_on_png_ratio_alone(self):
        Image.new("RGB", (2350, 1000)).save(self.png)
        def check(text):
            self.dest.write_text(text, encoding="utf8")
            return guided_proof.centered_cover_check(self.root)
        ok = self.draw(self.photo)[self.name]
        stock = self.draw(poster.load_art(poster.LIBRARY/"folio.png"))[self.name]
        self.assertEqual(check(ok), [])
        self.assertEqual(check(stock), [])
        self.assertTrue(check(ok.replace('x="675"', 'x="0"')))
        self.assertTrue(check(ok.replace("xMidYMid meet", "xMidYMid slice")))
        self.assertTrue(check(stock.replace(poster.load_art(poster.LIBRARY/"folio-wide.png"), self.photo)))
        self.assertTrue(check(stock.replace('id="event" x="1175"', 'id="event" x="67"')))
        self.assertTrue(check(stock.replace('id="mark"', 'id="missing"')))
        Image.new("RGB", (2350, 990)).save(self.png)
        self.assertTrue(check(ok))
