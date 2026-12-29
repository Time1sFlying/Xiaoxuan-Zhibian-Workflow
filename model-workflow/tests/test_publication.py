"""Client-facing formats are versioned data, independent of a club's own account."""
import base64
import json
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from docx import Document
from docx.oxml.ns import qn
from lxml import html
from PIL import Image

from model import center, gallery, guided_proof, layout, publication as pub, studio
from model.corpus import read
from model.demo import SAMPLE


def image_data(color):
    stream=BytesIO()
    Image.new("RGB",(240,42),color).save(stream,"PNG")
    return base64.b64encode(stream.getvalue()).decode("ascii")


class PublicationTest(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.f=read(SAMPLE/"preview.json")
        self.copy=read(SAMPLE/"preview.answer.json")
        self.art=SAMPLE/"art.png"
        for name in ("model.center.ask","model.painting.generate","model.local_writer.write","urllib.request.urlopen"):
            stub=patch(name, side_effect=AssertionError("unexpected model or network call"))
            self.addCleanup(stub.stop)
            self.addCleanup(stub.start().assert_not_called)

    def generate(self, dest, style, profile, art=True, **kw):
        folder=self.root/dest
        studio.generate(self.f,lambda _:self.copy,folder,theme=dict(layout=style,reader=profile),
                        art=self.art if art else None,posters=False,**kw)
        return folder,read(folder/"版式.json")

    def test_cover_never_splits_a_reader_question_from_the_reply(self):
        for style in ("letter", "journal", "club", "invite"):
            for length in (15, 75, 81):
                title = dict(type="title", runs=[dict(text="摄影社开放日")])
                hero = dict(type="image", asset="hero")
                question = dict(type="paragraph", runs=layout.tokens("**我得自己带相机去吗？**"))
                reply = dict(type="paragraph", runs=layout.tokens("字" * length))
                lead = [] if style == "letter" else [dict(type="paragraph", runs=layout.tokens("先来看一张相片。"))]
                plan = dict(layout=style, mode="预告", blocks=[title, hero, *lead, question, reply])
                with self.subTest(style=style, length=length):
                    if style == "letter":
                        pub.prepare(plan, self.f, "club")
                    else:
                        layout.arrange(plan)
                    rows = plan["blocks"]
                    self.assertEqual(rows.index(reply), rows.index(question) + 1)
                    self.assertEqual(rows.index(hero) > rows.index(reply), length <= 80)

    def test_short_notice_prioritizes_the_complete_change_over_a_decorative_image(self):
        hero=dict(type="image",asset="hero")
        warning=dict(type="paragraph",runs=[dict(text="试排")])
        main=[warning,dict(type="fact",label="时间"),dict(type="fact",label="地点"),
              dict(type="paragraph",runs=[dict(text="变更。")]),dict(type="paragraph",runs=[dict(text="例外。")])]
        end=[dict(type="rule"),dict(type="credit")]
        plan=dict(layout="guide",mode="通知",blocks=[dict(type="title"),hero,*main,*end])
        pub.prepare(plan,self.f,"club")
        self.assertEqual(plan["blocks"][1:],main+[hero]+end)
        self.assertIn("原安排",pub.advice(plan))
        pub.add_ends(plan | {"assets":{}},{},dict(headerImage=image_data("blue"),footerImage=image_data("orange")))
        self.assertEqual(plan["blocks"][1]["reading"],"brand")
        self.assertEqual(plan["blocks"][-1]["reading"],"brand")
        self.assertEqual(plan["blocks"][2:-1],main+[hero]+end)
        for group in ([hero,dict(type="caption"),*main], [hero,*main,dict(type="image",asset="inline1")],
                      [hero,*main[2:]], [hero], [], [hero,*main,dict(type="paragraph",runs=[dict(text="字"*300)])]):
            saved=list(group)
            pub.notice_first(group)
            self.assertEqual(group,saved)

    def test_separate_profiles_not_account_or_prescribed_defaults(self):
        blue=pub.resolve("lantian")
        cloud=pub.resolve("yunfeng")
        self.assertEqual((blue["size"],blue["inset"],blue["before"],blue["after"]),(15,10,1,1))
        self.assertEqual((blue["creditSize"],blue["creditColor"],blue["creditAlign"],
                          blue["creditInset"],blue["creditTracking"]),(12,"#A0A0A0","left",10,1))
        self.assertEqual((cloud["size"],cloud["leading"],cloud["tracking"],cloud["inset"]),(14,2,2,20))
        self.assertEqual((cloud["creditAlign"],cloud["creditSize"],cloud["creditLeading"]),("right",12,1.5))
        self.assertNotIn("creditColor",pub.PRESETS["yunfeng"]["fixed"])
        self.assertNotIn("leading",pub.PRESETS["lantian"]["fixed"])
        self.assertNotIn("before",pub.PRESETS["lantian"]["fixed"])
        self.assertEqual(pub.resolve(dict(blue,size=16))["size"],16)
        self.assertEqual(pub.resolve("lantian"),blue)
        self.assertIn("2025",cloud["name"])

    def test_rejects_untrusted_profile_before_writing_or_model(self):
        called=[]
        for cfg in [[], "unknown",dict(size=True),dict(size=25),dict(tracking=0.01),dict(leading=float("nan")),
                    dict(creditColor="url(bad)"),dict(creditAlign="justify"),dict(name="<img>"),dict(reminders=3),dict(reminders="abc\n"*13),
                    dict(headerImage="not a PNG"),dict(path="/etc/hosts"),dict(ending="unknown")]:
            with self.subTest(cfg=cfg),self.assertRaises(ValueError):
                center.create(dict(facts=self.f, reader=cfg),store=self.root,model_write=called.append)
        self.assertEqual(called,[])
        self.assertEqual(list(self.root.iterdir()),[])

    def test_live_model_receives_style_before_first_response(self):
        calls=[]
        def writer(value):
            calls.append(value)
            return dict(self.copy)
        req=dict(reader=dict(preset="yunfeng",name="私有格式名",before=1.5,headerImage=image_data("blue"),
                             reminders="仅供人工核对的约定"),
                 layout="feature",facts=self.f,theme="garden",localWriter=False)
        info=center.create(req,store=self.root,model_write=writer)
        self.assertEqual(len(calls),1)
        for clue in ["图文专刊","正文 14px","全角标点","两句以内"]:
            self.assertIn(clue,calls[0])
        self.assertNotIn("私有格式名",calls[0])
        self.assertNotIn("仅供人工核对的约定",calls[0])
        self.assertTrue(any("仅供人工核对的约定" in s for s in info["submission"]["manual"]))
        self.assertNotIn("仅供人工核对的约定", (self.root/info["id"]/"秀米正文.md").read_text())
        self.assertNotIn("iVBOR",calls[0])
        self.assertNotIn("headerImage",info["palette"]["reader"])
        self.assertEqual(info["facts"]["account"],self.f["account"])

    def test_preserves_data_and_creates_real_word_and_fallback(self):
        folder,plan=self.generate("x","feature","yunfeng")
        self.assertEqual(read(folder/"稿件.json"),self.copy)
        self.assertEqual(plan["display_title"], self.f["display_title"])
        self.assertEqual(plan["blocks"][0]["reading"],"metadata")
        self.assertEqual(plan["blocks"][1]["asset"],"hero")
        self.assertFalse((folder/"秀米正文.md").read_text().startswith("# "))
        self.assertEqual(plan["account"],"蓝田学园")
        self.assertIn("组织名称丨蓝田学园学生会学业发展部",(folder/"秀米正文.md").read_text())
        self.assertTrue(any(b.get("band") for b in plan["blocks"]))
        primary=folder/"秀米带图稿.docx"
        doc=Document(primary)
        self.assertEqual(doc.core_properties.title, self.copy["title"])
        self.assertEqual(doc.core_properties.subject,self.copy["summary"])
        self.assertEqual(len(doc.paragraphs),len(plan["blocks"])-1)
        self.assertEqual(guided_proof.image_checks(primary,plan),[])
        self.assertEqual(guided_proof.word_checks(primary,self.f,{},""),[])
        self.assertTrue(doc.paragraphs[0]._p.xpath(".//w:drawing"))
        text='\n'.join(p.text for p in doc.paragraphs)
        self.assertNotIn(plan["display_title"],text)
        self.assertIn("图片丨待填",text)
        self.assertNotIn("审核丨待填",text)
        light=Document(folder/"秀米轻量稿.docx")
        self.assertTrue(all(layout.plain(b) in [p.text for p in light.paragraphs]
                            for b in plan["blocks"] if b["type"]=="section"))
        self.assertEqual(len(light.inline_shapes),1)
        proof=html.fromstring((folder/"Word导入预览.html").read_text())
        self.assertEqual(len(proof.xpath("//template//img")),len(doc.inline_shapes))
        tree=html.fromstring((folder/"图文预览.html").read_text())
        self.assertEqual(len(tree.xpath("//h1")),1)
        self.assertFalse(tree.xpath('//script|//iframe|//img[not(starts-with(@src,"data:image/"))]'))
        self.assertEqual(tree.xpath('//h1/text()'),[self.copy["title"]])
        form=read(folder/"投稿核对.json")
        self.assertTrue(any("头图" in x for x in form["pending"]))
        self.assertTrue(any("指导老师" in x for x in form["pending"]))
        self.assertEqual(form["overrides"],[])

    def test_half_pixel_tracking_matches_offline_writer(self):
        profile = dict(pub.resolve("lantian"), tracking=1.5, creditTracking=.5)
        folder,_ = self.generate("spacing", "letter", profile)
        for kind in ("带图", "轻量"):
            doc = Document(folder/f"秀米{kind}稿.docx")
            spacings = {t.get(qn("w:val")) for t in doc._element.xpath('.//w:rPr/w:spacing')}
            self.assertTrue({"23","8"}.issubset(spacings), spacings)

    def test_dense_reader_soft_keeps_with_no_hard_page_breaks(self):
        self.copy['body'] += "\n\n**接着动手**\n\n翻过来看一看。\n\n" + "\n\n".join(
            ["另一片叶子也值得看看。"]*19)
        folder,plan=self.generate("long","letter","yunfeng")
        self.assertGreater(len(plan["blocks"]),20)
        for filename in ("秀米带图稿.docx","秀米轻量稿.docx"):
            doc=Document(folder/filename)
            self.assertAlmostEqual(doc.sections[0].top_margin.inches,.50,places=2)
            sub=next(p for p in doc.paragraphs if "接着动手" in p.text)
            self.assertTrue(sub.paragraph_format.keep_with_next)
            self.assertFalse(doc._element.xpath('.//w:br[@w:type="page"]'))
            self.assertEqual(sub.paragraph_format.line_spacing,2.0)

    def test_independent_spacing_and_native_text_styles(self):
        cfg=dict(preset="lantian",name="蓝田手记",size=16,tracking=1.5,inset=12,leading=2.1,
                 before=0,after=1.5,creditSize=13,creditLeading=1.7,creditTracking=2,creditInset=8)
        folder,plan=self.generate("custom","letter",cfg)
        doc=Document(folder/"秀米带图稿.docx")
        self.assertEqual(read(folder/"投稿格式.json"),pub.resolve(cfg))
        self.assertTrue(read(folder/"投稿核对.json")["overrides"])
        image=next(p for p in doc.paragraphs if p._p.xpath(".//w:drawing"))
        self.assertEqual(image.paragraph_format.space_before.pt,0)
        self.assertAlmostEqual(image.paragraph_format.space_after.pt,16*.75*2.1*1.5,places=1)
        tail=doc.paragraphs[-1]
        self.assertEqual(tail.paragraph_format.left_indent.pt,6)
        self.assertEqual(tail.paragraph_format.right_indent.pt,6)
        self.assertEqual(tail.paragraph_format.line_spacing,1.7)
        self.assertEqual(tail.runs[0].font.color.rgb.__str__(),"A0A0A0")
        self.assertEqual(tail.runs[0]._r.xpath(".//w:spacing")[0].get(qn("w:val")),"30")
        self.assertEqual(tail.alignment,0)
        body=next(p for p in doc.paragraphs if "揭开纸" in p.text)
        self.assertEqual(body.paragraph_format.line_spacing,2.1)
        self.assertEqual(body.paragraph_format.left_indent.pt,9)
        self.assertEqual(body.runs[0].font.size.pt,12)
        self.assertEqual(plan["typography"]["image_after"],1.5)
        self.assertEqual(plan["typography"]["image_before"],0)

    def test_header_footer_and_gallery_survive_reuse_and_revision(self):
        cfg=dict(preset="yunfeng",headerImage=image_data("teal"),footerImage=image_data("gold"))
        info=center.create(dict(facts=self.f,copy=self.copy,reader=cfg,layout="letter",theme="garden",
                          credits={"摄影":"林同学","责任编辑":"指导老师待确认","审核":"审稿人"}),store=self.root)
        first=self.root/info["id"]
        before=read(first/"版式.json")
        self.assertEqual(before["blocks"][1]["asset"],"brandTop")
        self.assertEqual(before["blocks"][-1]["asset"],"brandBottom")
        self.assertEqual(pub.recover_profile(first,before),pub.resolve(cfg))
        self.assertNotIn("headerImage",(first/"project.json").read_text())
        actual=read(first/"投稿核对.json")
        self.assertFalse(any("固定头图" in s for s in actual["pending"]))
        self.assertTrue(any("指导老师" in s for s in actual["pending"]))
        anchor=gallery.outgoing(before)[0]["id"]
        follow=center.reflow(dict(id=info["id"],theme="lake",layout="album",articleOnly=True,
                            gallery=dict(photos=[image_data("orange")],caption="试排图",after=anchor)),store=self.root)
        again=center.reflow(dict(id=follow["id"],articleOnly=True),store=self.root)
        final=self.root/again["id"]
        plan=read(final/"版式.json")
        self.assertEqual(pub.recover_profile(final,plan),pub.resolve(cfg))
        self.assertEqual(follow["copy"],info["copy"])
        self.assertEqual(again["copy"],info["copy"])
        self.assertEqual(again["inlineCount"],1)
        self.assertEqual(guided_proof.image_checks(final/"秀米带图稿.docx",plan),[])
        self.assertEqual(read(first/"版式.json"),before)
        text=(final/"秀米正文.md").read_text()
        self.assertIn("图片丨林同学",text)
        self.assertIn("审核丨审稿人",text)
        revised=center.create(dict(facts=again["facts"],copy=again["copy"],theme="garden",layout="album",
                              previous=again["id"],credits=again["facts"]["credits"]),store=self.root)
        self.assertEqual(read(self.root/revised["id"]/"投稿格式.json"),pub.resolve(cfg))
        (final/"素材/固定头图.png").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError,"已改变"):
            center.reflow(dict(id=again["id"],articleOnly=True),store=self.root)

    def test_long_titles_and_logistics_are_not_baked_into_images(self):
        self.copy["body"]=self.copy["body"].replace("叶背才是印版", "这是一段超过题签可用空间的说明文字，需要完整保留原文").replace("## 怎么参加","## "+self.f["name"])
        folder,plan=self.generate("text","feature","club",art=False)
        self.assertFalse(any(b.get("band") for b in plan["blocks"]))
        doc=Document(folder/"秀米文字稿.docx")
        self.assertTrue(any("完整保留原文" in p.text for p in doc.paragraphs))
        self.assertTrue(any(p.text==self.f["name"] for p in doc.paragraphs))

    def test_script_looking_copy_is_never_executable(self):
        from model import mobile
        with self.assertRaisesRegex(ValueError,"正文含代码"):
            self.copy["body"]+="\n\n普通文字 </script><script>alert(1)</script>"
            self.generate("blocked","album","club")
        self.copy=read(SAMPLE/"preview.answer.json")
        folder,plan=self.generate("escape","album","club")
        plan["account"]="普通文字 </script><script>alert(1)</script>"
        mobile.write_studio(folder,plan,read(folder/"投稿核对.json"))
        page=(folder/"手机试读.html").read_text()
        self.assertNotIn("</script><script>alert(1)",page)
        tree=html.fromstring(page)
        data=json.loads(tree.get_element_by_id("data").text)
        self.assertNotIn("<script>", data["pages"][0]["article"])
        self.assertFalse(tree.xpath("//script[@src]|//iframe"))
        self.assertIn("connect-src 'none'",page)

    def test_feedback_is_specific_to_draft_and_keeps_manual_rules_out_of_the_copy(self):
        folder,plan=self.generate("album","album",dict(preset="lantian",after=0,reminders="提交前确认版权"))
        report=read(folder/"投稿核对.json")
        self.assertIn("正文尚无配图",report["advice"])
        self.assertTrue(any("留白" in row for row in report["pending"]))
        self.assertIn("自定义核对　提交前确认版权", report["manual"])
        self.assertNotIn("提交前确认版权",(folder/"图文预览.html").read_text())
        self.assertNotIn("提交前确认版权",(folder/"秀米正文.md").read_text())
        folder,_=self.generate("text","letter",dict(preset="yunfeng",creditColor="#FF0000"))
        self.assertTrue(any("灰色" in row for row in read(folder/"投稿核对.json")["pending"]))

    def test_render_failure_falls_back_to_editable_headings(self):
        with patch("model.section_art.subprocess.run",side_effect=OSError("no renderer")):
            plan=layout.build(self.f,self.copy,"# 测试\n\n"+self.copy["body"]+"\n\n---\n\n社团",{"layout":"feature"})
            notes=[]
            self.assertEqual(layout.section_art.bands(plan,self.f,notes),{})
        self.assertTrue(notes)
        self.assertFalse(any(b.get("band") for b in plan["blocks"]))
