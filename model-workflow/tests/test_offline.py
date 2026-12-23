"""Synthetic pages exercise the public catalogue and offline parser without a user account."""

import base64
import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from model.corpus import dump, load_docs, read
from model.lantian import allowed, catalog, inspect_notice, links
from model.offline import inspect_file, run

INDEX = "http://lantian.zju.edu.cn/ltoffice/14459/list.htm"
WX = "https://mp.weixin.qq.com/s/test00000001"
OTHER = "https://mp.weixin.qq.com/s/test00000002"
MORE = "https://mp.weixin.qq.com/s/test00000003"
PAGE = """<!doctype html><html><head><meta charset="utf-8"><meta property="og:url" content="{url}"></head>
<body><h1 id="activity-name">测试招募丨一枚书签</h1><span id="js_name">{account}</span>
<span id="publish_time">{date}</span><div id="js_content">{body}</div></body></html>"""
BODY = (
    '<section style="font-size:15px;letter-spacing:2px">'
    + "<p>让叶脉的线条在纸上留下不同的图案。</p>" * 8
    + '<p hidden>隐藏块</p><p style="display:none!important">隐藏的链接</p>'
    '<script>throw("不执行")</script><a href="' + MORE + '?token=test">相关阅读材料</a>'
    '<p>联系电话 13800001234</p><p style="font-size:12px;color:rgb(160,160,160)">排版丨虚拟编辑</p></section>'
)


def page(body=BODY, account="蓝田学园", date="2026年10月8日 16:30", url=WX):
    return PAGE.format(body=body, account=account, date=date, url=url)


def mhtml(raw, loc=WX):
    # Edge declares the charset inside the document, not necessarily in the MIME header.
    return (
        (
            f"Snapshot-Content-Location: {WX}\r\nMIME-Version: 1.0\r\n"
            'Content-Type: multipart/related; boundary="EDGE"\r\n\r\n--EDGE\r\n'
            f"Content-Type: text/html\r\nContent-Location: {loc}\r\n"
            "Content-Transfer-Encoding: base64\r\n\r\n"
        ).encode()
        + base64.b64encode(raw)
        + b"\r\n--EDGE--\r\n"
    )


class Archive(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)

    def write(self, name, content):
        path = self.root / name
        path.write_bytes(content if isinstance(content, bytes) else content.encode("utf8"))
        return path

    def test_edge_visible_only(self):
        p = self.write("a.mhtml", mhtml(page().encode("utf8")))
        obs, item, ocr = inspect_file(p, "蓝田学园")
        self.assertEqual(
            (obs["date"], obs["category"], obs["related"]), ("2026-10-08", "预告", [MORE])
        )
        self.assertEqual(obs["styles"]["body"]["letter-spacing"], "2px")
        self.assertEqual(obs["styles"]["credits"]["color"], "#A0A0A0")
        self.assertIn("叶脉", item["body"])
        for excluded in ["隐藏", "不执行", "编辑", "13800001234", "token"]:
            self.assertNotIn(excluded, item["body"])
        self.assertEqual(ocr, [])

    def test_archive_invalid_locations_and_encoding(self):
        for data in [mhtml(b"\xff\xfe"), mhtml(page().encode(), OTHER)]:
            with self.assertRaises(ValueError):
                inspect_file(self.write("bad.mht", data), "蓝田学园")

    def test_source_check(self):
        for raw in [
            page(account="别的社团"),
            page(date="2026年2月30日"),
            page(date="昨天"),
            page(url=""),
            page() + '<div id="js_content"></div>',
            page(body="<p>当前环境异常</p>"),
        ]:
            with self.assertRaises(ValueError):
                inspect_file(self.write("bad.htm", raw), "蓝田学园")

    def test_no_images_fetched_and_no_ocr_without_archive(self):
        path = self.write("short.html", page(body='<img src="https://example.invalid/a.jpg">'))
        with patch("subprocess.run", side_effect=AssertionError):
            obs, article, ocr = inspect_file(path, "蓝田学园", self.root / "test")
        self.assertEqual(
            (obs["picture_count"], obs["kind"], article, ocr), (1, "图片或短稿", None, [])
        )

    def test_batch_demotes_unverified_material(self):
        dest = self.root / "data"
        files = [
            self.write("ok.mht", mhtml(page().encode())),
            self.write("same.html", page()),
            self.write("other.html", page(account="其他组织")),
            self.write("art.html", page(body="<img>", url=OTHER)),
        ]
        with patch("subprocess.run", side_effect=AssertionError):
            stats = run(files, "蓝田学园", dest, labels={WX: "通知"})
        self.assertEqual(stats, dict(verified=2, with_text=1, pending=2, related=1))
        ref = load_docs(dest / "reference" / "primary.jsonl")
        self.assertEqual(len(ref), 1)
        self.assertEqual(set(ref[0]), {"id", "category", "account", "outline", "title_shape"})
        self.assertEqual(ref[0]["category"], "通知")
        self.assertEqual((dest / "关联候选.txt").read_text().strip(), MORE)
        self.assertNotIn("虚拟编辑", str(read(dest / "来源与格式.json")))
        with self.assertRaisesRegex(ValueError, "已存在"):
            run(files, "蓝田学园", dest)

    def test_join_keeps_two_dates_and_all_sources(self):
        raw = (
            '<html><title>蓝田学园</title><body><li class="news n1">'
            '<span class="news_title"><a href="' + WX + '?session=off">栏目别名</a></span>'
            '<span class="news_meta">2025-10-11</span></li></body></html>'
        )
        item = catalog(raw, INDEX, "学园新闻")[0]
        self.assertEqual(item["url"], WX)
        dump(
            self.root / "lists" / "1.json",
            [item, dict(item, url=OTHER), dict(item, url=MORE, date="2024-12-09")],
        )
        dump(
            self.root / "lists" / "2.json",
            [dict(item, section="学生事务", source=INDEX.replace("14459", "14381"))],
        )
        v = self.root / "verified.json"
        dump(
            v,
            [
                dict(
                    account="蓝田学园",
                    title="已核验原名",
                    date="2025-03-15",
                    url=WX,
                    kind="文字达标",
                    category="预告",
                )
            ],
        )
        seeds = self.write("urls", WX + "?a=1\n")
        with patch("model.lantian.fetch", side_effect=AssertionError):
            counts = links(self.root, self.root / "out", "2025-01-01", v, seeds)
        self.assertEqual(
            counts,
            dict(cached_pages=2, listed=3, recent=2, verified=1, pending=1, older=1, related=0),
        )
        with (self.root / "out" / "蓝田学园推文索引.csv").open(encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        good = next(x for x in rows if x["公众号原文"] == WX)
        self.assertEqual(
            (good["标题"], good["原文日期"], good["官网列出日期"]),
            ("已核验原名", "2025-03-15", "2025-10-11"),
        )
        self.assertIn("学生事务", good["来源栏目"])
        self.assertIn("学园新闻", good["来源栏目"])
        self.assertEqual(next(x for x in rows if x["公众号原文"] == OTHER)["原文日期"], "")
        dump(v, [dict(account="其他组织", title="误收", url=WX)])
        with self.assertRaisesRegex(ValueError, "账号"):
            links(self.root, self.root / "out", "2025-01-01", v)

    def test_notice_is_not_a_post(self):
        for url in [
            INDEX + "?offset=3",
            INDEX.replace("14459", "unlisted"),
            INDEX.replace(".cn/", ".cn.invalid/"),
        ]:
            self.assertFalse(allowed(url))
        row = dict(id="1", title="校园活动", date="2026-10-08", section="学园新闻", url=INDEX)
        raw = (
            '<h1 class="arti_title">校园活动</h1><span class="arti_update">2026-10-08</span>'
            '<div class="wp_articlecontent"><p>扫码</p><a href="' + WX + '?foo=0">推文</a></div>'
        )
        item = inspect_notice(raw, row)
        self.assertTrue(item["qr_hint"])
        self.assertEqual(item["links"], [WX])
        self.assertEqual(item["kind"], "蓝田学园官方网站")
        self.assertNotIn("body", item)
        with self.assertRaisesRegex(ValueError, "标题"):
            inspect_notice(raw.replace("校园活动", "获奖名单"), dict(row, title="获奖名单"))
