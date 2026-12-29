"""A photo-walk is a specific scene. Do not apply it to every photographer's announcement."""
from pathlib import Path
import json
from tempfile import TemporaryDirectory
from unittest import TestCase
from xml.etree import ElementTree as ET
from docx import Document

from model import center, decoration, excerpts, mobile, painting, poster, publication, reader_caption, reader_copy, section_art, studio, visual, word


ROOT=Path(__file__).parents[1]/"examples"/"voice"


class PhotoWalk(TestCase):
    def setUp(self):
        self.f=dict(center.extract((ROOT/"相册里的老地方.md").read_text(encoding="utf8"),False),
                    confirmed=True,mode="预告")

    def test_revisit_requires_a_real_return_to_the_photo(self):
        self.assertTrue(visual.revisit(self.f))
        for extra in (dict(mode="回顾"),dict(mode="通知"),dict(past_event=True),
                      dict(detail="校友来介绍旧相册。"),dict(detail="到原来的位置去拍照。"),
                      dict(detail="不用去拍摄地。线上对照老照片，看校园建筑。"),
                      dict(detail="不用去拍摄地，只需在教室对照老照片比较校园建筑。"),
                      dict(detail="社员在旧照片里找一找老地方。"),
                      dict(detail="对照老照片，辨认校园里的建筑，不必到旧址。"),
                      dict(detail="在教室里对照老照片里的教学楼和校园建筑。"),
                      dict(detail="如果有空，是否重返旧址仍待定。旧照片由社团提供。"),
                      dict(detail="重访当年拍照的地方。旧照片征集活动已取消。")):
            self.assertFalse(visual.revisit(dict(self.f,**extra)))
        self.assertFalse(visual.revisit(dict(mode="预告",name="旅行随拍",
            detail="带着老照片回到照片里的地方。")))

    def test_film_is_a_physical_object_in_the_public_material(self):
        row=dict(self.f,mode="通知",name="领取通知",detail="请在暗房领回底片。")
        self.assertTrue(visual.film_roll(row))
        for detail in ("相机使用分享会。", "做纯数码摄影。", "用透明胶片做卡片。", "学习医学影像胶片。",
                       "仅讨论胶片滤镜。", "学做仿胶片相框。", "摄影不使用胶卷。", "看一部胶片电影。",
                       "内部备注：底片要收起来。", "讲座结束。\n预算：胶卷一盒。"):
            with self.subTest(detail=detail):
                self.assertFalse(visual.film_roll(dict(row,detail=detail)))
        p=painting.prompt(dict(row,detail=row["detail"]+"\n内部备注：接待人在南门。"),"红褐色调。")
        self.assertIn("放大镜",p)
        self.assertIn("红褐色调",p)
        for key in ("name","place","account","signup"):
            self.assertNotIn(row[key],p)
        self.assertNotIn("南门",p)

    def test_photographic_cover_only_repeats_the_stock_illustration(self):
        one=poster.load_art(visual.LIBRARY/"film.png")
        stock=poster.center_art(one,656)
        self.assertIn("xMidYMid meet",stock)
        self.assertEqual(stock.count("<image "),1)
        self.assertEqual(stock.count("<use "),2)
        self.assertNotIn("<use ",poster.center_art(one+"A",656))

    def test_notice_keeps_exceptions_and_replacements_in_context(self):
        sentence="领回底片时请出示收据。"
        row=dict(self.f,name="领取通知",mode="通知",detail=sentence)
        self.assertEqual(reader_caption.notice_requirement(row,[sentence]),sentence[:-1])
        for more in ("也可凭短信。","遗失时另行补办。","只有第一批需要出示。","但新生不用带。",
                     "其他同学可免检。","部分同学需要。","不再查验。","签到时请带上学生证。"):
            self.assertFalse(reader_caption.notice_requirement(dict(row,detail=sentence+more),[sentence,more]))
        for field in (dict(mode="预告"), dict(past_event=True), dict(detail="没有此项要求。")):
            self.assertFalse(reader_caption.notice_requirement(dict(row,**field),[sentence]))

    def test_final_frame_keeps_its_subject_quantity_and_scope(self):
        a="前面三格都拍了球场。"
        b="最后一格只拍到了一角衣袖。"
        row=dict(self.f,name="最后一格底片",mode="回顾",detail=a+b)
        self.assertEqual(excerpts.recorded_detail(row,b),"只拍到了一角衣袖")
        self.assertEqual(reader_copy.overview(row,[a,b],{}),a+b)
        for field in (dict(mode="预告"),dict(name="另一卷胶片"),dict(name="第十一格底片"),
                      dict(detail=a),dict(detail=a+b+"请勿公开人脸。"),dict(detail="内部备注："+b)):
            self.assertFalse(excerpts.recorded_detail(dict(row,**field),b))

    def test_address_and_photo_pause_keep_editable_runs(self):
        for row in (
            dict(type="fact",label="地点",runs=[dict(text="青禾大学老图书馆",bold=False),dict(text="一楼借还台",bold=True)]),
            dict(type="paragraph",runs=[dict(text="收来的一卷胶片上，",bold=True),
                dict(text="前面三十五格都拍了操场。最后一格只拍到了一角深蓝色的衣袖。",bold=False)]),
        ):
            orig=publication.plain(row)
            after=word.phone_runs(row)
            self.assertEqual(after[1]["text"],"\n"+row["runs"][1]["text"])
            self.assertEqual([r["bold"] for r in after],[r["bold"] for r in row["runs"]])
            self.assertEqual(publication.plain(row),orig)
        for text in ("教学楼B305室","活动中心三楼","浙大北校区 6F-15 会议室","http://example.com/a/"):
            row=dict(type="fact",label="地点",runs=[dict(text=text,bold=False)])
            self.assertEqual(word.phone_runs(row),row["runs"])

    def test_photo_prompt_uses_the_scene_but_omits_private_details(self):
        f=dict(self.f,detail=self.f["detail"]+"\n内部备注：接待人在西门等候。")
        prompt=painting.prompt(f,"丝网版画，冬季。")
        for word in ("黑白","彩色","机位","冬季"):
            self.assertIn(word,prompt)
        for word in (f["name"],f["account"],f["place"],f["signup"],"接待人","西门"):
            self.assertNotIn(word,prompt)

    def test_output_image_and_compositions(self):
        profile=json.loads((ROOT/"摄影社试用格式.json").read_text(encoding="utf8"))
        with TemporaryDirectory() as d:
            out=center.create(dict(facts=self.f,guided=True,localWriter=False,layout="feature",
                                   reader=profile),store=Path(d))
            path=Path(d)/out["id"]
            self.assertEqual(out["theme"],"archive")
            self.assertIn("旧照重访",out["artSource"])
            self.assertTrue(out["bands"])
            self.assertEqual(out["inlineCount"],0)
            self.assertEqual(out["guidance"]["issues"],[])
            self.assertFalse(studio.read(path/"审核.json")["errors"])
            svg=ET.parse(path/"海报与封面"/"秀米居中裁切封面.svg").getroot()
            self.assertEqual(len(svg.findall(".//{*}use")),2)
            self.assertEqual(svg.find(".//{*}svg").get("x"),"675")
            for file in ("秀米带图稿.docx",studio.LIGHT_WORD):
                book=Document(path/file)
                text="\n".join(p.text for p in book.paragraphs)
                self.assertNotIn("丨待填",text)
                self.assertIn("你可以用手机拍一张今天的样子。\n也可以只来听故事。",text)
                self.assertEqual(text.count(self.f["signup"]),1)
                logistics=[p for p in book.paragraphs if p.text.startswith(("时间　","地点　","对象　"))]
                self.assertEqual(len(logistics),3)
                self.assertTrue(all(p.paragraph_format.keep_with_next for p in logistics[:2]))
                self.assertTrue(all(p.paragraph_format.keep_together for p in logistics))
                self.assertFalse(logistics[-1].paragraph_format.keep_with_next)
            screen=(path/"手机试读.html").read_text(encoding="utf8")
            content=screen.partition('<script id="data" type="application/json">')[2].split("</script>",1)[0]
            article=json.loads(content)["pages"][0]["article"]
            self.assertIn("你可以用手机拍一张今天的样子。<br>也可以只来听故事。",article)
            self.assertIn("补齐实际作者",str(out["submission"]))

    def test_bounded_fact_groups_never_bridge_an_image_or_a_long_signup(self):
        def fact(s):
            return dict(type="fact",label="报名",runs=[dict(text=s,bold=False)])
        short=fact("凭邮件入场。")
        rows=[short,short,dict(type="image"),short,short,short]
        self.assertEqual(word.compact_facts(rows),{0,3,4})
        self.assertFalse(word.compact_facts([short,fact("长"*212)]))
        self.assertFalse(word.compact_facts([short]*7))
        self.assertFalse(word.compact_facts([]))

    def test_paired_sentences_respect_emphasis_and_unknown_text(self):
        row=dict(type="paragraph",runs=[dict(text="你可以用手机拍一张今天的样子。",bold=False),
                                        dict(text="也可以只来听故事。",bold=True)])
        original=publication.plain(row)
        runs=word.phone_runs(row)
        self.assertEqual("".join(s["text"] for s in runs).replace("\n",""),original)
        self.assertIn("<strong><br>也可以只来听故事。</strong>",mobile.inline(dict(runs=runs)))
        self.assertEqual(publication.plain(row),original)
        self.assertIn("&lt;br&gt;",mobile.inline(dict(runs=[dict(text="<br>",bold=False)])))

    def test_long_signup_does_not_strand_the_admission_rule(self):
        first="线上报名。在微信公众号“小麦社团学生协会”发布的推文中，通过表单填写个人信息，"
        last="名额 16 人，报满为止；报名成功以邮件通知为准"
        row=dict(type="fact",label="报名",runs=[dict(text=first,bold=False),dict(text=last,bold=True)])
        parts=word.phone_runs(row)
        self.assertIn("\n“小麦社团学生协会”发布的\n推文中",parts[0]["text"])
        self.assertEqual(parts[1]["text"],"\n名额 16 人，报满为止；\n报名成功以邮件通知为准")
        self.assertEqual(mobile.short_passage(row)["runs"],parts)
        self.assertEqual([dict(r,text=r["text"].replace("\n","")) for r in parts],row["runs"])
        for opaque in ("https://example.org/","报名咨询@团委","“只在这句话里，名额仍有待核实”"):
            value=first.replace("小麦社团学生协会",opaque)+last
            item=dict(row,runs=[dict(text=value,bold=False)])
            if "“只在" in value:
                self.assertIn(opaque,"".join(r["text"] for r in word.phone_runs(item)))
            else:
                self.assertEqual(word.phone_runs(item),item["runs"])

    def test_phone_pauses_follow_word_even_with_counts_or_comma(self):
        for first,second in (("4 人坐一桌，纸逆时针传 3 轮。","请匿名留言。"),
                             ("如果朋友也遇上这件事，","你会怎么回？"),
                             ("先到旧馆门口等灯亮，","再到大厅翻一翻旧相册。")):
            row=dict(type="paragraph",runs=[dict(text=first,bold=False),dict(text=second,bold=True)])
            result=mobile.short_passage(row)
            self.assertEqual(result["runs"],word.phone_runs(row))
            self.assertIn("<strong><br>"+second+"</strong>",mobile.inline(result))
            self.assertEqual(publication.plain(row),first+second)
            for update in [dict(reading="notice"),dict(type="fact",label="地点"),dict(reading="lead")]:
                protected=dict(row,**update)
                self.assertIs(mobile.short_passage(protected),protected)

    def test_photography_illustrations_are_valid_both_as_blocks_and_markers(self):
        plan=dict(layout="club",blocks=[dict(type="section")]*3)
        selected=decoration.select("auto",self.f,plan)
        self.assertEqual(selected["subject"],"film")
        self.assertIsNone(decoration.select("auto",dict(self.f,mode="通知"),plan))
        for i in range(1,4):
            s=section_art.strip("第一眼看见什么",i,"film",dict(ink="#234446",accent="#A4422B"),18,"feature")
            doc=ET.fromstring(s)
            self.assertEqual(doc.find(".//{*}text").text,"第一眼看见什么")
        for style in ["scene","slim"]:
            assets=decoration.paint(dict(selected,style=style),dict(ink="#234446",accent="#A4422B"),word.ornament)
            self.assertEqual(len(set(assets.values())),4)
