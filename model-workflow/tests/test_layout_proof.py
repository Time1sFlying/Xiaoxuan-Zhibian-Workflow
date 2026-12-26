"""Word/Markdown parity, photo anchoring, trusted comparison panes and no-network replay."""
import base64
import hashlib
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from docx import Document
from lxml import html
from PIL import Image

from model import center, gallery, layout, studio
from model.corpus import read
from model.demo import SAMPLE


class LayoutProof(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.facts = read(SAMPLE / "preview.json")
        self.copy = read(SAMPLE / "preview.answer.json")
        self.copy["body"] = "**往期活动试稿，报名已结束。**\n\n" + self.copy["body"]
        self.art = SAMPLE / "art.png"
        for target in ("model.center.ask", "model.painting.generate", "urllib.request.urlopen"):
            stub = patch(target, side_effect=AssertionError("Unexpected network"))
            self.addCleanup(stub.stop)
            self.addCleanup(stub.start().assert_not_called)
        out = patch.object(center, "OUT", self.root)
        out.start()
        self.addCleanup(out.stop)

    def test_order_and_literal_facts(self):
        original = studio.markdown(self.facts, self.copy)
        versions = {}
        for name in layout.LAYOUTS:
            plan = layout.build(self.facts, self.copy, original, {"layout": name})
            texts = [layout.plain(b) for b in plan["blocks"]]
            versions[name] = texts
            self.assertCountEqual(versions["classic"], texts)
            self.assertEqual(texts[1], "往期活动试稿，报名已结束。")
            for k in ["name", "date", "place", "signup"]:
                self.assertIn(self.facts[k], layout.markdown(plan))
            self.assertEqual([b["section"] for b in plan["blocks"] if b["type"] == "section"], [1,2])
        self.assertLess(versions["brief"].index("怎么参加"), versions["brief"].index("叶背才是印版"))
        self.assertLess(versions["classic"].index("叶背才是印版"), versions["classic"].index("怎么参加"))
        other = original.replace("## 怎么参加", "## 这里有另一个故事")
        self.assertFalse(layout.build(self.facts, self.copy, other, {"layout":"brief"}).get("frontloaded"))

    def test_profiles_are_explicit_and_auto_is_explainable(self):
        for name, mode, expected in [
            ("期末心理班会", "回顾", "record"), ("企业走访", "回顾", "field"),
            ("乐团纳新", "预告", "club"), ("报名截止", "通知", "brief"),
            ("趣味手作", "预告", "journal"),
        ]:
            facts = dict(self.facts, mode=mode, name=name)
            self.assertEqual(layout.choose_layout("auto", facts), expected)
            self.assertEqual(layout.choose_layout("classic", facts), "classic")
        for invalid in [None, [], "javascript:alert(1)"]:
            with self.assertRaises(ValueError):
                layout.choose_layout(invalid, self.facts)

    def test_proof_is_self_contained_and_images_keep_their_order(self):
        for name in ("record", "field", "club", "campus", "journal", "brief"):
            folder = self.root / name
            studio.generate(self.facts, lambda _:self.copy, folder, art=self.art,
                            theme={"layout":name}, posters=False)
            docx = folder/"秀米带图稿.docx"
            doc = Document(docx)
            plan = read(folder/"版式.json")
            self.assertEqual(len(doc.paragraphs),len(plan["blocks"]))
            self.assertEqual(len({r["id"] for r in plan["blocks"]}),len(doc.paragraphs))
            markup = (folder/"Word导入预览.html").read_text(encoding="utf8")
            tree = html.fromstring(markup)
            self.assertEqual(base64.b64decode(tree.get_element_by_id("payload").text), docx.read_bytes())
            self.assertEqual(len(tree.xpath('//template//img')), len(doc.inline_shapes))
            self.assertEqual(len(tree.xpath('//template//*[@data-kind]')),len(doc.paragraphs))
            self.assertFalse(tree.xpath('//script[@src]|//iframe|//link|//img[@src]'))
            self.assertTrue(all(len(p.runs)==1 for p in doc.paragraphs if p.style.name=="Heading 2"))
            if name in layout.PROFILES:
                self.assertEqual(tree.xpath('//template/article/@data-reader'),[name])
            self.assertNotIn("{{DESIGN_BODY}}",markup)
            self.assertIn("历史活动",doc.core_properties.keywords)

    def test_untrusted_article_text_stays_text(self):
        self.copy["body"] += "\n\n篇末 & \"留白\" {{DOCX_NAME}}"
        dest = self.root/"safe"
        studio.generate(self.facts, lambda _:self.copy, dest, theme={"layout":"journal"})
        tree = html.fromstring((dest/"Word导入预览.html").read_text(encoding="utf8"))
        self.assertIn('篇末 & "留白" {{DOCX_NAME}}', tree.get_element_by_id("designPayload").text_content())

    @staticmethod
    def raster(size,color):
        data=BytesIO()
        Image.new("RGB",size,color).save(data,"PNG")
        return base64.b64encode(data.getvalue()).decode()

    def test_group_keeps_both_edges_and_orientation(self):
        a,b=Image.new("RGB",(1600,900),"red"), Image.new("RGB",(900,1600),"blue")
        row,tail=gallery.spread([a,b,a])
        self.assertEqual(row.getpixel((0,0)),(255,0,0))
        self.assertEqual(row.getpixel((row.width-1,row.height-1)),(0,0,255))
        self.assertIs(tail,a)
        self.assertAlmostEqual((row.width-16)/row.height,1600/900+900/1600,places=2)
        with self.assertRaises(ValueError):
            gallery.open_photo(base64.b64encode(b"not an image").decode())

    def test_tall_photo_fits_in_word_without_cropping(self):
        sample = self.raster((240, 1680), "#188aa1")
        source = center.create(dict(facts=self.facts,theme="garden",layout="classic"))
        item = dict(photos=[sample], after=source["anchors"][0]["id"], caption="长幅练习")
        result = center.reflow(dict(id=source["id"],gallery=item,layout="field",articleOnly=True))
        doc = Document(self.root/result["id"]/"秀米带图稿.docx")
        photo = next(s for s in doc.inline_shapes if s.height > s.width * 5)
        self.assertAlmostEqual(photo.height / photo.width,7,places=4)
        self.assertLessEqual(photo.height.inches,7.31)
        self.assertEqual([p.text for p in doc.paragraphs].count("长幅练习"),1)

    def test_move_recaption_and_remove_are_scoped_to_new_version(self):
        source = center.create(dict(facts=self.facts,theme="garden",layout="classic"))
        item = dict(photos=[self.raster((320,480),"#188aa1")], after=source["anchors"][0]["id"],
                    caption="初稿图注")
        first = center.reflow(dict(id=source["id"],gallery=item,articleOnly=True))
        old = self.root/first["id"]
        old_bytes = (old/"秀米带图稿.docx").read_bytes()
        edit = dict(first["gallery"][0],after=first["anchors"][1]["id"],caption="改稿图注")
        for bad in ([],[dict(edit,asset="inline99")],[dict(edit,after="__invalid__")],
                    [dict(edit,caption="换行\n不合法")]):
            with self.assertRaises(ValueError):
                center.reflow(dict(id=first["id"],editPhotos=bad,articleOnly=True))
        second = center.reflow(dict(id=first["id"],editPhotos=[edit],articleOnly=True))
        # Moving a photo renumbers the surrounding blocks. Check the text, not the old id.
        placed=second["gallery"][0]
        self.assertEqual(placed["caption"],edit["caption"])
        self.assertEqual(placed["asset"],edit["asset"])
        original=gallery.places(read(old/"版式.json"))[edit["after"]]
        plan=read(self.root/second["id"]/"版式.json")
        row = next(i for i,b in enumerate(plan["blocks"]) if b.get("asset")=="inline01")
        self.assertEqual(plan["blocks"][row-1]["id"],placed["after"])
        self.assertEqual(layout.plain(plan["blocks"][row-1]),original)
        self.assertEqual(layout.plain(plan["blocks"][row+1]),edit["caption"])
        third = center.reflow(dict(id=second["id"],editPhotos=[dict(placed,remove=True)],articleOnly=True))
        self.assertEqual(third["gallery"],[])
        self.assertNotIn("改稿图注",(self.root/third["id"]/"秀米正文.md").read_text(encoding="utf8"))
        self.assertEqual((old/"秀米带图稿.docx").read_bytes(),old_bytes)
        self.assertEqual(first["copy"],third["copy"])

    def test_frontend_round_trip_preserves_original_and_caption(self):
        source = center.create(dict(facts=self.facts,theme="garden",layout="classic"))
        old = self.root/source["id"]
        before = (old/"秀米带图稿.docx").read_bytes()
        self.assertIn("proof",source["available"])
        key = source["anchors"][0]["id"]
        items = dict(photos=[self.raster((480,320),"#880d18"),self.raster((320,480),"#054733")],
                     caption="两片不同的叶子",after=key,pair=True)
        result = center.reflow(dict(id=source["id"],gallery=items,layout="record",articleOnly=True))
        self.assertEqual(result["inlineCount"],1)
        self.assertEqual((old/"秀米带图稿.docx").read_bytes(),before)
        self.assertNotIn("poster",result["available"])
        self.assertEqual(result["copy"],source["copy"])
        dest = self.root/result["id"]
        doc = Document(dest/"秀米带图稿.docx")
        self.assertEqual([p.text for p in doc.paragraphs].count(items["caption"]),1)
        self.assertIn(items["caption"],(dest/"秀米正文.md").read_text(encoding="utf8"))
        prior = dest/"素材/正文图-01.jpg"
        digest = hashlib.sha256(prior.read_bytes()).hexdigest()
        again=center.reflow(dict(id=result["id"],layout="club",articleOnly=True))
        self.assertEqual(again["inlineCount"],1)
        self.assertEqual(read(self.root/again["id"]/"版式.json")["assets"]["inline01"]["sha256"],digest)
        edit=center.create(dict(facts=self.facts,theme="garden",layout="record",
                                previous=result["id"],copy=result["copy"]))
        self.assertEqual(edit["inlineCount"],1)
        prior.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError,"配图"):
            center.reflow(dict(id=result["id"],articleOnly=True))
        for change in (dict(after="../bad"),dict(caption="<img>"),dict(photos=["!"])):
            with self.assertRaises(ValueError):
                center.reflow(dict(id=source["id"],gallery={**items,**change},articleOnly=True))
