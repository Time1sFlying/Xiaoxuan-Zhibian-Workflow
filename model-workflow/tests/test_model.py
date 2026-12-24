import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from model.collect import INTL, PAPER, WX, PublicReader, discover, parse, usable
from model.column import listings
from model.corpus import read, sanitize, unique
from model.demo import SAMPLE
from model.materials import intake
from model.poster import design, load_art
from model.review import check, validate
from model.studio import markdown, package, request
from model.style import bits, evaluate, fit, retrieve


class ImportTest(unittest.TestCase):
    def test_allowed(self):
        self.assertTrue(usable(WX + "/s/abcdefghijklmn"))
        for url in [
            WX + ".other.test/s/abcdefghijklmn",
            "https://127.0.0.1/",
            "file:///tmp/x",
            "https://www.intl.zju.edu.cn/zh-hans/news/12?callback=test",
            WX + "/s?token=private",
        ]:
            self.assertFalse(usable(url))

    def test_robots(self):
        reader = PublicReader(0)
        with patch.object(
            reader, "request", return_value=(200, "User-agent: *\nDisallow: /")
        ) as get:
            with self.assertRaisesRegex(ValueError, "未允许"):
                reader.read(WX + "/s/abcdefghijklmn")
            self.assertEqual(get.call_count, 1)

    def test_rate_stop(self):
        reader = PublicReader(0)
        with patch.object(
            reader, "request", side_effect=[(200, "User-agent: *\nAllow: /"), (429, "stop")]
        ) as get:
            for _ in range(2):
                with self.assertRaisesRegex(ValueError, "暂停"):
                    reader.read(INTL + "/zh-hans/news/199")
            self.assertEqual(get.call_count, 2)

    def test_wechat_verification(self):
        with self.assertRaisesRegex(ValueError, "验证"):
            parse("<p>当前环境异常</p>", WX + "/s/abcdefghijklmn")

    def test_wechat_article(self):
        s = (
            '<h1 id="activity-name">小叶</h1><div id="js_name">甲</div><div id="js_content"><p>'
            + "叶脉印在纸上" * 30
            + "</p><script>ignored</script><img></div>"
        )
        item = parse(s, WX + "/s/abcdefghijklmn")
        self.assertEqual((item["title"], item["account"], item["image_count"]), ("小叶", "甲", 1))
        self.assertNotIn("ignored", item["body"])

    def test_links(self):
        s = '<a href="/zh-hans/news/123">甲</a><a href="http://bad.test/">乙</a>' * 2
        self.assertEqual(discover(s, INTL), [INTL + "/zh-hans/news/123"])

    def test_old_wechat(self):
        s = (
            '<h1>示例</h1><div class="cententWrap__demo"><p>'
            + "正文示例" * 35
            + '</p><p><a href="http://mp.weixin.qq.com/s?__biz=example&amp;mid=7&amp;idx=1&amp;sn=abc">阅读原文</a></p></div><script>{"authorInfo":{"userId":6899414,"sname":"浙江大学"}}</script>'
        )
        page = parse(s, PAPER + "/newsDetail_forward_111")
        self.assertTrue(page["wechat_url"].startswith("https://"))
        with self.assertRaises(ValueError):
            parse(s.replace("6899414", "123"), PAPER + "/newsDetail_forward_111")

    def test_no_guess_source(self):
        s = (
            '<h1><span class="field--name-title">新闻</span></h1><div class="field--name-body"><p>'
            + "浙江大学微信公众号可预约" * 15
            + "</p></div>"
        )
        with self.assertRaises(ValueError):
            parse(s, INTL + "/zh-hans/news/100")

    def test_feed(self):
        s = '<title>甲 - 公众号</title><span class="item_title"> 秋　天 </span><a href="?page=2">下一页</a>'
        self.assertEqual(listings(s, "甲"), (["秋 天"], {"?page=2"}))
        with self.assertRaises(ValueError):
            listings(s, "乙")

    def test_dedup(self):
        a = dict(title="出发！", url="a", body="第一篇" * 60)
        b = dict(title="出发!", url="b", body="第一篇" * 59)
        kept, removed = unique([a, b])
        self.assertEqual((len(kept), len(removed)), (1, 1))

    def test_no_contact(self):
        text = sanitize("报名人员\n请联系13812345678\n文案：某人")
        self.assertNotIn("13812345678", text)
        self.assertNotIn("某人", text)

    def test_conflict(self):
        res = intake([SAMPLE / "策划摘要.md", SAMPLE / "未核实的群聊摘录.txt"])
        self.assertFalse(res["facts"]["confirmed"])
        self.assertNotIn("date", res["facts"])
        self.assertEqual(len(res["conflicts"]["date"]), 2)

    def test_docx(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "in.docx"
            with ZipFile(p, "w") as z:
                z.writestr(
                    "word/document.xml",
                    '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:tbl><w:tr><w:tc><w:p><w:t>地点</w:t></w:p></w:tc><w:tc><w:p><w:t>教室</w:t></w:p></w:tc></w:tr></w:tbl></w:body></w:document>',
                )
            self.assertEqual(intake([p])["facts"]["place"], "教室")

    def test_photo(self):
        self.assertTrue(intake([SAMPLE / "art.png"])["warnings"])


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        self.f = read(SAMPLE / "preview.json")
        self.c = read(SAMPLE / "preview.answer.json")
        self.library = SAMPLE / "reference"

    def test_all(self):
        for mode in ["preview", "recap", "notice"]:
            self.assertEqual(
                check(read(SAMPLE / (mode + ".json")), read(SAMPLE / (mode + ".answer.json")))[
                    "errors"
                ],
                [],
            )

    def test_invalid(self):
        for patch_data in [
            dict(date="2月30日"),
            dict(date="2月9日 25:70"),
            dict(confirmed=False),
            dict(signup=""),
            dict(name="待核实"),
        ]:
            with self.assertRaises(ValueError):
                validate({**self.f, **patch_data})

    def test_fact_checks(self):
        for term in [
            "11月2日",
            "14:30",
            "28 人",
            "88人",
            "300室",
            "2029年",
            "https://example.org/b",
            '<img src="x">',
            "\n审核意见：内部",
        ]:
            with self.subTest(term):
                self.assertTrue(
                    check(self.f, {**self.c, "body": self.c["body"] + "\n" + term})["errors"]
                )

    def test_natural_intro_and_explicit_counts(self):
        for key in ("title", "summary", "body"):
            draft = {**self.c, key: "赴一场春日之约｜" + self.c[key]}
            self.assertFalse(check(self.f, draft)["errors"])
        for claim in ("共一场", "仅此一场", "十一场", "两场", "1场", "一人", "88元"):
            self.assertTrue(check(self.f, {**self.c, "summary": claim})["errors"], claim)

    def test_conversational_classifiers(self):
        for phrase in ("做一件有趣的事", "一件作品", "带着一份好奇", "欣赏一组照片", "一张作品背后的故事"):
            self.assertFalse(check(self.f, {**self.c, "body": self.c["body"] + phrase})["errors"], phrase)
        for phrase in ("每人限领一件", "共发放十件", "一件有趣的事，每人限领一件", "每人一份", "提交一张作品", "一件起售"):
            self.assertTrue(check(self.f, {**self.c, "summary": phrase})["errors"], phrase)

    def test_short_date_in_summary(self):
        facts = {**self.f, "detail": self.f["detail"] + "准备时间：2026年12月06日"}
        for date_text in ("12月6日", "12月6号", "2026/12/06"):
            self.assertFalse(check(facts, {**self.c, "summary": date_text})["errors"])
        for date_text in ("12月7日", "2027/12/06"):
            self.assertTrue(check(facts, {**self.c, "summary": date_text})["errors"])

    def test_poster_date(self):
        self.assertTrue(
            check(self.f, {**self.c, "poster": self.c["poster"].replace("24日", "25日")})["errors"]
        )

    def test_summary_and_options(self):
        self.assertTrue(check(self.f, {**self.c, "summary": ""})["errors"])
        self.assertTrue(check(self.f, {**self.c, "title_options": ["11月2日报名"]})["errors"])

    def test_no_recruiting(self):
        f = read(SAMPLE / "recap.json")
        c = read(SAMPLE / "recap.answer.json")
        c["body"] += "欢迎报名"
        self.assertTrue(check(f, c)["errors"])

    def test_cross_account(self):
        with self.assertRaises(ValueError):
            request({**self.f, "account": "另一社团"}, self.library)

    def test_no_source_leak(self):
        data = request({**self.f, "credits": {"审核": "私有签名"}}, self.library)
        self.assertTrue(data["input"]["references"])
        self.assertNotIn("私有签名", json.dumps(data, ensure_ascii=False))
        self.assertFalse(any("body" in row for row in data["input"]["references"]))

    def test_retrieve(self):
        ref = dict(
            account=self.f["account"], title="落叶", body="活动" * 50, category="预告", id="abc"
        )
        self.assertEqual(
            retrieve(
                [{**ref, "event_id": self.f["event_id"]}, {**ref, "account": "其他"}],
                self.f["account"],
                self.f,
            ),
            [],
        )

    def test_locked(self):
        req = request(self.f, self.library, previous=self.c, feedback="改正文", only=["body"])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "v2"
            with self.assertRaisesRegex(ValueError, "未授权"):
                package(self.f, {**self.c, "title": "新标题"}, req, path)
            self.assertFalse(path.exists())

    def test_stale(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "资料发生变化"):
                package({**self.f, "name": "新活动"}, self.c, request(self.f), Path(folder) / "old")

    def test_export(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "v1"
            req = request(self.f, self.library)
            package(self.f, self.c, req, out, self.library)
            md = (out / "秀米正文.md").read_text()
            self.assertNotIn(self.c["summary"], md)
            self.assertIn("责任编辑丨待填", md)
            self.assertNotIn("来源索引", md)
            with self.assertRaises(ValueError):
                package(self.f, self.c, req, out)

    def test_footer(self):
        text = markdown({**self.f, "departments": ["测试协会"]}, self.c)
        self.assertIn("测试协会", text)
        self.assertNotIn("蓝田学园", text)

    def test_figure(self):
        art = load_art(SAMPLE / "art.png")
        labels = design(self.f, self.c, art, {"series": "Art & Print"})
        xml = ET.fromstring(labels["海报"])
        self.assertEqual(xml.get("width"), "1200")
        self.assertIn(self.f["place"], "".join(xml.itertext()))
        self.assertIn(self.f["date"], "".join(xml.itertext()))
        self.assertEqual(len(xml.findall(".//{http://www.w3.org/2000/svg}image")), 1)

    def test_shape(self):
        model = fit(["春游", "春游", "植树活动丨周五一起出发"])
        self.assertEqual(model["n_titles"], 2)
        self.assertNotIn("植树", json.dumps(model, ensure_ascii=False))
        self.assertGreater(bits(model, "别的标题！"), 0)
        self.assertNotIn("unigram_bits", evaluate(["文章"]))

    def test_corrupt_answer(self):
        for value in [[], None, {}, dict(self.c, poster=None)]:
            self.assertTrue(check(self.f, value)["errors"])


if __name__ == "__main__":
    unittest.main()
