import json
import subprocess
import sys
import tempfile
import unittest
from email.message import EmailMessage
from pathlib import Path
from unittest.mock import patch

from model.collect import WX, article_links, main, parse, saved_page

URL = WX + "/s/ABCDEFGHIJKLMN"
NEXT = WX + "/s/ZYXWVU1234567"
HTML = (
    '<html><head><meta property="og:url" content="' + URL + '?sessionid=private"></head>'
    '<body><h1 id="activity-name">活动记</h1><span id="js_name">示例学园</span>'
    '<div id="js_content"><section>开始<section><p>'
    + "叶脉拓印，覆纸后压一压。"
    * 15
    + "</p></section>"
    '结束<br>收拾桌面</section><a href="' + NEXT + '?sessionid=private">推荐阅读</a>'
    '<a href="https://other.test/abc">另一页</a></div></body></html>'
)


def archive(source, body):
    msg = EmailMessage()
    msg.make_related()
    msg["Snapshot-Content-Location"] = source
    part = EmailMessage()
    part.set_content(body, subtype="html", charset="utf-8", cte="quoted-printable")
    part["Content-Location"] = source
    msg.attach(part)
    return msg.as_bytes()


class Archive(unittest.TestCase):
    def test_markup(self):
        item = parse(HTML, URL)
        self.assertTrue(item["body"].startswith("开始\n\n叶脉"))
        self.assertIn("结束\n\n收拾桌面", item["body"])
        self.assertEqual(article_links(HTML), [NEXT])

    def test_reject_other_domain(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "test.mhtml"
            p.write_bytes(archive("https://other.test/page", HTML))
            with self.assertRaisesRegex(ValueError, "原文地址"):
                saved_page(p)

    def test_offline_batch(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            src = folder / "in"
            src.mkdir()
            (src / "a.mhtml").write_bytes(archive(URL + "?sessionid=123", HTML))
            (src / "b.html").write_text(HTML)
            (src / "c.html").write_text(
                HTML.replace("示例学园", "其他账号").replace("ZYXWVU", "YYYYYY")
            )
            (src / "d.html").write_text("<div>当前环境异常</div>")
            (src / "e.html").write_text("")
            args = [
                "collect",
                "--saved",
                str(src),
                "--account",
                "示例学园",
                "--out",
                str(folder / "out"),
            ]
            with (
                patch.object(sys, "argv", args),
                patch.object(subprocess, "run", side_effect=AssertionError("本地导入不应联网")),
                patch("sys.stdout"),
            ):
                main()
            dest = folder / "out" / "示例学园"
            log = [json.loads(x) for x in (dest / "log.jsonl").read_text().splitlines()]
            self.assertEqual(
                [r["status"] for r in log],
                ["新增", "重复正文", "非目标账号", "需要人工验证", "空页面"],
            )
            items = list((dest / "articles").glob("*.json"))
            self.assertEqual(len(items), 1)
            self.assertEqual(json.loads(items[0].read_text())["url"], URL)
            self.assertEqual((dest / "待核实链接.txt").read_text(), NEXT + "\n")
            self.assertNotIn("sessionid", items[0].read_text())
