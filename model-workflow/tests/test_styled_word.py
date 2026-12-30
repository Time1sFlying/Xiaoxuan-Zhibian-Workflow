"""Regression checks for editable facts in Xiumi editions."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from xml.etree import ElementTree as ET

from docx import Document
from PIL import Image

from model import publication, word, word_preview, xiumi, xiumi_art
from training.writing.edition_book import recover
import json


def row(kind,text,label="",bold=False):
    return dict(type=kind,runs=[dict(text=text,bold=bold)],label=label)


def data(**profile):
    return dict(edition="letter",reader=publication.resolve(dict(preset="club",**profile)),
                blocks=[dict(row("title","预览标题"),reading="metadata"),
                        row("paragraph","门口传来一段琴声。"),
                        row("section","另一把琴"),
                        row("paragraph","先听一人独奏，再听两人合奏。"),
                        row("fact","2031 年 6 月 7 日","时间"),
                        row("fact","学校北楼","地点"),
                        row("fact","社团群内预约","报名"),
                        dict(type="rule"),row("credit","编辑丨社团同学")])


def doc(plan):
    d=Document()
    for b in plan["blocks"]:
        if b.get("reading")=="metadata":
            continue
        d.add_paragraph("——" if b["type"]=="rule" else publication.plain(b))
    buf=BytesIO()
    d.save(buf)
    return buf.getvalue()


def raster(jobs):
    images={}
    for key,svg in jobs.items():
        element=ET.fromstring(svg)
        assert element.tag.endswith('svg') and int(element.get("width"))==1200
        out=BytesIO()
        Image.new("RGB",(120,6),xiumi_art.COLORS[key[0]][0]).save(out,"PNG")
        images[key]=out.getvalue()
    return images


class StyledWord(TestCase):
    def test_recipes_and_profile(self):
        p=data()
        for name,expected in (("观星夜","orbit"),("声乐演出","film"),("花艺体验","leaf"),
                              ("志愿者招新","press"),("散步","post")):
            self.assertEqual(xiumi.recommend(dict(name=name),p)[0],expected)
        for key in xiumi.NAMES:
            profile=data(xiumiStyle=key)
            self.assertEqual(xiumi.recommend(dict(name="观星夜"),profile)[0],key)
            for label in ("木桥怎么站稳？","纸 & 墨","在第二遍合奏里重新听见另一把琴"):
                svg=xiumi_art.heading(key,label,0,p["reader"])
                self.assertTrue(svg)
                self.assertIn(label,"".join(ET.fromstring(svg).itertext()).replace("\n",""))
            for rail in ("top","bottom","pause","end"):
                self.assertTrue(ET.fromstring(xiumi_art.rail(key,rail,p["reader"])).tag.endswith("svg"))
        with self.assertRaises(ValueError):
            data(xiumiStyle="invented")
        with self.assertRaises(ValueError):
            data(xiumiFrame="whole-paragraph-picture")

    def test_only_eligible_heading_can_be_turned_into_art(self):
        facts={"account":"文娱社","date":"明天下午","required":["普通会员"]}
        for s in ("明天下午见","参加者限普通会员","文娱社","请勿据此报名","只有 3 名","周日开场",
                  "报名须知","入口在这里","如果临时取消","现场收费","仅限校内同学","无需自备材料","不能现场报名","石桥上见 📷","开头\n换行"):
            p=data()
            p["blocks"][2]=row("section",s)
            self.assertFalse(any(m.role=="head" for m in xiumi.components(p,facts)),s)
        self.assertEqual([m.role for m in xiumi.components(data(),facts)],["head","top","bottom","end"])
        self.assertEqual([m.role for m in xiumi.components(data(titles="text",xiumiFrame="off"),facts)],["end"])
        p=data()
        p["blocks"][2]=row("paragraph","该从哪里听起？",bold=True)
        self.assertEqual(xiumi.components(p,facts)[0].role,"head")
        p["blocks"][2]["runs"].append(dict(text="开场。",bold=False))
        self.assertNotIn("head",{m.role for m in xiumi.components(p,facts)})

    def test_real_docx_clones_preserve_fields_and_offline_bytes(self):
        plan=data()
        raw=doc(plan)
        with TemporaryDirectory() as d, patch.object(xiumi_art,"rasterize",side_effect=raster):
            root=Path(d)
            source=root/"base.docx"
            source.write_bytes(raw)
            variants=xiumi.variants(root,plan,dict(name="走进音乐厅"),source,[])
            self.assertEqual(len(variants),8)
            self.assertEqual({v["key"] for v in variants}, set(xiumi.NAMES))
            self.assertEqual(variants[0]["key"],"film")
            self.assertEqual(source.read_bytes(),raw)
            self.assertEqual((root/xiumi.OUTPUT).read_bytes(),variants[0]["data"])
            payload=json.loads(word_preview._style_payload(raw,variants))
            for item,v in zip(payload,variants):
                file=recover(raw,item)
                self.assertEqual(file,v["data"])
                parsed=Document(BytesIO(file))
                self.assertEqual(len(parsed.inline_shapes),4)
                self.assertEqual([p.text for p in parsed.paragraphs if p.text],
                    ["门口传来一段琴声。","先听一人独奏，再听两人合奏。","2031 年 6 月 7 日","学校北楼","社团群内预约","编辑丨社团同学"])
                self.assertEqual(len(parsed._element.xpath(".//w:shd")),3)
                self.assertIn("插画题签 · 另一把琴",parsed._element.xml)
            with self.assertRaises(ValueError):
                recover(raw,dict(parts=[[0,len(raw)+1]]))

    def test_bad_companion_or_missing_artwork_preserves_source(self):
        with TemporaryDirectory() as d:
            folder=Path(d)
            src=folder/"plain.docx"
            for docbytes in (b"not a docx",doc(data()).strip()[:32]):
                src.write_bytes(docbytes)
                warnings=[]
                with patch.object(xiumi_art,"rasterize",side_effect=raster):
                    self.assertEqual(xiumi.variants(folder,data(),{},src,warnings),[])
                self.assertTrue(warnings)
                self.assertFalse((folder/xiumi.OUTPUT).exists())
                self.assertEqual(src.read_bytes(),docbytes)
            src.write_bytes(doc(data()))
            with patch.object(xiumi_art,"rasterize",side_effect=ValueError("missing")) as fn:
                self.assertFalse(xiumi.variants(folder,data(xiumiStyle="off"),{},src,[]))
                fn.assert_not_called()
                warnings=[]
                self.assertFalse(xiumi.variants(folder,data(),{},src,warnings))
                self.assertIn("原始 Word 可用",warnings[0])

    def test_soft_breaks_never_replace_a_character(self):
        from model import layout
        for s,field in (("青禾大学能源与材料学院全体本科生","对象"),
                        ("校区教学楼一层304心理活动室","地点"),
                        ("原通知提供链接和二维码报名。","报名"),
                        ("原方案由社团向公众号后台提交资料。","报名"),
                        ("参与互动有机会获得纸制小纪念品。",""),
                        ("听见小提琴也别意外，它也会给吉他弹唱伴奏。小提琴、电子琴和吉他还有各自的独奏。",""),
                        ("没报上名也可以参观纸艺文化展、参加文化沙龙。","")):
            r=row("fact" if field else "paragraph",s,field)
            r["runs"]=[dict(text=s[:3],bold=True),dict(text=s[3:],bold=False)]
            pieces=word.phone_runs(r)
            text="".join(part["text"] for part in pieces)
            self.assertIn("\n",text,s)
            self.assertEqual(text.replace("\n",""),s)
            self.assertEqual([p["bold"] for p in pieces],[True,False])
        s="组织名称丨图书馆、学生咖啡社、iLOUNGE咖啡吧"
        self.assertEqual(layout.credit_lines(s).replace("\n",""),s)
        self.assertIn("\n",layout.credit_lines(s))
        for v in ("见活动链接 https://example.invalid/credits/a", "请联系会长@社团。", "报名表“进入，下一步”。"):
            self.assertEqual(layout.narrow_lines(v),v)
