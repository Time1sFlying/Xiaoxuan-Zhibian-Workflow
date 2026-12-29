"""The rehearsal artwork is a local, explicit example. A venue alone never selects it."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from docx import Document
from model import center, studio, visual, word

EXAMPLE = Path(__file__).parents[1]/"examples"/"stage"/"小剧场开放排练.md"


class Theatre(TestCase):
    def setUp(self):
        self.f = dict(center.extract(EXAMPLE.read_text(encoding="utf8"),False),
                      mode="预告",confirmed=True)

    def test_match_the_activity_not_the_venue(self):
        self.assertTrue(visual.theatre(self.f))
        self.assertTrue(visual.theatre({"name":"周二读剧会"}))
        for f in [dict(self.f,mode="通知"), dict(self.f,name="舞台排练取消"),
                  dict(self.f,name="戏剧电影放映"), dict(name="计算机讲座",place="小剧场"),
                  dict(account="南窗剧社",name="社团答辩",detail="观看社团总结视频。")]:
            self.assertFalse(visual.theatre(f))

    def test_require_one_literal_positive_anchor(self):
        s = "灯光师会在调光台演示混色。"
        def link(src, body):
            return visual.lighting_figure(dict(self.f, detail=src), body)
        self.assertEqual(link(s,"\n"+s+"\n")["after"],s)
        self.assertIsNone(link(s,s+"\n"+s))
        self.assertIsNone(link(s+s,s))
        self.assertIsNone(link(s,"现在上灯控台试试吧。"))
        self.assertIsNone(link("不开放调光台。",s))
        for bad in ("不开放调光台。","灯控台演示取消。","## 调光台演示","请勿触碰灯光控制台。"):
            self.assertIsNone(link(bad,bad))

    def test_demo_flag_only_comes_from_a_clear_notice(self):
        self.assertTrue(self.f["demo"])
        for phrase in ("请勿发布照片。","禁止在走道停留。","今天的戏里会讨论虚构活动，请勿发布。"):
            self.assertFalse(center.extract("读剧会\n"+phrase,False).get("demo"))

    def test_both_imports_include_both_images_and_the_original_facts(self):
        with TemporaryDirectory() as tmp:
            data = center.create(dict(facts=self.f, guided=True, localWriter=False,layout="letter",reader="club"),
                                 store=Path(tmp))
            self.assertEqual((data["theme"],data["inlineCount"]),("stage",1))
            self.assertIn("项目插画库",data["artSource"])
            self.assertIn("按材料拆分",data["paragraphSources"]["正文问答"])
            folder = Path(tmp)/data["id"]
            record = studio.read(folder/"审核.json")
            self.assertEqual(record["errors"],[])
            self.assertEqual(record["response_hash"],studio.checksum(data["copy"]))
            for filename in ("秀米带图稿.docx",studio.LIGHT_WORD):
                doc = Document(folder/filename)
                self.assertGreaterEqual(len(doc.inline_shapes),2)
                text = "".join(p.text for p in doc.paragraphs).replace("\n","")
                self.assertIn("请勿发布",text)
                self.assertIn("舞台监督现场示范",text)
                for key in ("name","date","place","account","signup"):
                    self.assertIn(self.f[key],text)
                self.assertEqual(text.count("推杆"),1)
                self.assertIn("一楼小剧场",text)
            for name in ("海报","秀米居中裁切封面","方封面","横封面"):
                self.assertTrue((folder/"海报与封面"/(name+".png")).is_file())

    def test_breaks_preserve_text_and_styles_across_runs(self):
        for row in [dict(type="fact",label="报名",runs=[dict(text=self.f["signup"],bold=False)]),
                    dict(type="paragraph",runs=[dict(text="灯光组的同学",bold=True),
                         dict(text="会在灯控台前示范两次切换，讲解每根推杆控制哪盏灯。",bold=False)])]:
            before = row["runs"]
            shown = word.phone_runs(row)
            self.assertTrue(any("\n" in r["text"] for r in shown))
            self.assertEqual([dict(r,text=r["text"].replace("\n","")) for r in shown],before)
