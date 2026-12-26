"""Round-trip the local article, including the two file imports tested in Xiumi."""

import base64
import hashlib
import json
import socket
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import unquote
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from docx import Document
from lxml import html

from model.corpus import load_docs, read
from model.demo import SAMPLE
from model.layout import build, html_page, markdown
from model.poster import design
from model.review import check
from model.studio import checksum, generate, package, request
from model.studio import markdown as source_md
from model.word import ornament


class Layout(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)
        self.facts = read(SAMPLE / "preview.json")
        self.answer = read(SAMPLE / "preview.answer.json")
        self.library = SAMPLE / "current"
        self.req = request(self.facts, self.library)
        self.theme = read(SAMPLE / "theme.json")

    def test_no_browser_and_local_round_trip(self):
        original = subprocess.run
        called = []

        def safe(args, *a, **kw):
            self.assertEqual(args[0], "node")
            name = Path(args[1]).name
            self.assertIn(name, {"-e", "render.cjs", "ornament.cjs"})
            if name == "-e":
                self.assertIn("xiumiMarkdown", args[2])
                self.assertNotIn("child_process", args[2])
            called.append(name)
            return original(args, *a, **kw)

        out = self.root / "bundle"
        ornament.cache_clear()
        with (
            patch.object(socket.socket, "connect", side_effect=AssertionError),
            patch("subprocess.run", side_effect=safe),
        ):
            report = package(
                self.facts,
                self.answer,
                self.req,
                out,
                self.library,
                art=SAMPLE / "art.png",
                theme=self.theme,
                posters=True,
                png=False,
            )
        self.assertEqual(called, ["-e", "ornament.cjs"])
        plan = read(out / "版式.json")
        self.assertEqual(report["layout"]["hash"], checksum(plan))
        self.assertEqual(report["state"], "待人工审核")
        self.assertEqual(len(report["sources"]), 3)
        self.assertTrue((out / "海报与封面" / "海报.svg").is_file())
        self.assertEqual(plan["divider"], "ginkgo")
        for asset in plan["assets"].values():
            data = (out / asset["path"]).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), asset["sha256"])
        md = (out / "秀米正文.md").read_text()
        self.assertTrue(md.startswith("# **给下一本书，印一片叶**"))
        self.assertIn("## **叶背才是印版**", md)
        self.assertNotIn("data:image", md)
        self.assertEqual(md.count("文案丨"), 1)
        self.assertEqual(md.count("责任编辑丨"), 1)
        self.assertNotIn(self.answer["summary"], md)
        tree = html.fromstring((out / "图文预览.html").read_text())
        self.assertEqual(
            tree.xpath("//article//*[@data-kind]/@id"), [b["id"] for b in plan["blocks"]]
        )
        self.assertFalse(tree.xpath("//script|//iframe|//link|//*[@href]"))
        self.assertTrue(
            all(url.startswith("data:image/png;base64,") for url in tree.xpath("//img/@src"))
        )
        path = out / "秀米带图稿.docx"
        doc = Document(path)
        self.assertEqual(len(doc.inline_shapes), len(plan["assets"]))
        sections = [p for p in doc.paragraphs if p.style.name == "Heading 2"]
        self.assertEqual([p.text for p in sections], ["01　叶背才是印版", "02　怎么参加"])
        self.assertTrue(all(len(p.runs) == 1 for p in sections))
        rendered = "\n".join(p.text for p in doc.paragraphs)
        for key in ("date", "place", "signup", "name"):
            value = self.facts[key]
            self.assertIn(value, rendered)
            self.assertIn(value, md)
            self.assertIn(value, tree.text_content())
        self.assertEqual(doc.paragraphs[-1].runs[0].font.size.pt, 9)
        with ZipFile(path) as z:
            self.assertIsNone(z.testzip())
            self.assertNotIn(b'TargetMode="External"', z.read("word/_rels/document.xml.rels"))
            self.assertIn(
                (SAMPLE / "art.png").read_bytes(),
                [z.read(n) for n in z.namelist() if n.startswith("word/media/")],
            )

    def test_simple_fallback_and_notice(self):
        facts = read(SAMPLE / "notice.json")
        copy = read(SAMPLE / "notice.answer.json")
        target = self.root / "notice"
        with patch("model.word.ornament", return_value=None):
            report = package(facts, copy, request(facts, self.library), target, self.library)
        plan = read(target / "版式.json")
        self.assertEqual(len(report["sources"]), 2)
        self.assertEqual(plan["divider"], "line")
        self.assertEqual(plan["assets"], {})
        self.assertIn("普通分隔线", str(report["warnings"]))
        self.assertEqual(len(Document(target / "秀米文字稿.docx").inline_shapes), 0)
        self.assertNotIn("报名", (target / "秀米正文.md").read_text())
        self.assertFalse((target / "海报与封面").exists())

    def test_reject_incompatible_input(self):
        for bad in [
            "|列名|正文|",
            "\nA | B\n---|---",
            "![样例](data:image/png;base64,ZQ==)",
            "# 又一个主标题",
            "## **缺标记",
            "<iframe>外链</iframe>",
        ]:
            copy = {**self.answer, "body": self.answer["body"] + "\n\n" + bad}
            self.assertTrue(check(self.facts, copy)["errors"], bad)
        self.assertTrue(
            check(self.facts, {**self.answer, "title": "[显示](file:///demo)"})["errors"]
        )
        with self.assertRaises(ValueError):
            request({**self.facts, "credits": {"摄影": "[图](https://example.invalid/)"}})

    def test_plain_text_and_escaping(self):
        copy = {**self.answer, "body": self.answer["body"] + "\n\n### A & B\n\n- 纸张\n- 油墨"}
        src = source_md(self.facts, copy)
        plan = build(self.facts, copy, src)
        self.assertIn("A &amp; B", html_page(plan, None))
        self.assertIn("### **A & B**", markdown(plan))
        self.assertEqual(
            [b.get("label") for b in plan["blocks"] if b["type"] == "fact"],
            ["时间", "地点", "报名"],
        )
        self.assertEqual(sum(b["type"] == "bullet" for b in plan["blocks"]), 2)
        for theme in [{"ink": "red;position:fixed"}, {"divider": "unknown"}, []]:
            with self.assertRaises(ValueError):
                build(self.facts, copy, src, theme)

    def test_mismatched_library_and_failed_render_leave_no_files(self):
        target = self.root / "out"
        with self.assertRaisesRegex(ValueError, "样例库"):
            package(self.facts, self.answer, self.req, target)
        self.assertFalse(target.exists())
        with self.assertRaisesRegex(ValueError, "主视觉"):
            package(self.facts, self.answer, self.req, target, self.library, posters=True)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_reference_only_and_no_private_material(self):
        docs = load_docs(self.library / "primary.jsonl")
        self.assertEqual(len(docs), read(self.library / "profile.json")["stats"]["n_structure"])
        self.assertTrue(
            all(set(d) == {"account", "outline", "title_shape", "category", "id"} for d in docs)
        )
        serialized = json.dumps(self.req, ensure_ascii=False)
        self.assertNotIn("mp.weixin.qq.com", serialized)
        self.assertTrue(all(r["category"] == "预告" for r in self.req["input"]["references"]))

    def test_long_event_titles(self):
        name = '浙江大学第十二届大学生科技创新与人工智能应用成果交流展示暨优秀作品颁奖典礼'
        facts = dict(self.facts, name=name)
        answer = dict(self.answer, body=self.answer["body"].replace(self.facts["name"], name), poster=name+'\n'+self.answer['poster'].split('\n',1)[1])
        for svg in design(facts, answer, "data:image/png;base64,", self.theme).values():
            rows = [n for n in ET.fromstring(svg).iter() if n.get('id','').startswith('event')]
            self.assertGreater(len(rows),1)
            self.assertEqual(''.join(n.text for n in rows),name)
            for n in rows:
                self.assertLessEqual(int(n.get('font-size'))*len(n.text),1090)

    def test_very_long_titles(self):
        for length in (12, 22, 60, 120, 180, 500):
            name = ("夏日摄影交流会暨成果展示" * 50)[:length]
            facts = dict(self.facts, name=name)
            answer = dict(self.answer, body=self.answer["body"].replace(self.facts["name"], name),
                          poster=name+"\n"+self.answer["poster"].split("\n",1)[1])
            for svg in design(facts, answer, "data:image/png;base64,", self.theme).values():
                rows = [n for n in ET.fromstring(svg).iter() if n.get("id","").startswith("event")]
                self.assertEqual("".join(n.text for n in rows), name if length<=180 else name[:179]+"…")
                self.assertTrue(all(int(n.get("font-size"))>=18 for n in rows))

    def test_long_poster_rows(self):
        from model.poster import info_lines
        for key in ("date", "location", "access"):
            for length in (29, 55, 90, 105, 150):
                warnings = []
                value = "图" * length
                svg = info_lines(key, "说明", 1676, value, "#000000", warnings)
                rows = ET.fromstring("<svg>"+svg+"</svg>")
                if length <= 105:
                    self.assertEqual("".join(row.text for row in rows), value)
                    self.assertFalse(warnings)
                else:
                    self.assertTrue(warnings)
                    self.assertIn("推文", svg)

    def test_cover_safe_area(self):
        drawings = design(self.facts, self.answer, "data:image/png;base64,", self.theme)
        doc = ET.fromstring(drawings["秀米居中裁切封面"])
        self.assertEqual((doc.get("width"), doc.get("height")), ("2350", "1000"))
        for identifier in ("event", "organization", "mark"):
            node = doc.find('.//*[@id="' + identifier + '"]')
            x = int(node.get("x"))
            w = int(node.get("font-size")) * len(node.text) + (len(node.text) - 1) * int(
                node.get("letter-spacing")
            )
            left = x - {"start": 0, "middle": 0.5, "end": 1}[node.get("text-anchor")] * w
            self.assertGreaterEqual(left, 675)
            self.assertLessEqual(left + w, 1675)

    def test_single_call_accepts_provider_results_in_memory(self):
        calls = []

        def writer(prompt):
            self.assertIn("叶脉拓印工坊", prompt)
            self.assertNotIn("私有署名", prompt)
            calls.append("write")
            return json.dumps(self.answer, ensure_ascii=False)

        def illustration():
            calls.append("art")
            return SAMPLE / "art.png"

        out = self.root / "product"
        report = generate(
            {**self.facts, "credits": {"审核": "私有署名"}},
            writer,
            out,
            library=self.library,
            art=illustration,
            png=False,
            theme=self.theme,
        )
        self.assertTrue(report["layout"]["posters"])
        self.assertTrue((out / "海报与封面" / "横封面.svg").is_file())
        self.assertIn("审核丨私有署名", (out / "秀米正文.md").read_text())
        with self.assertRaisesRegex(ValueError, "已存在"):
            generate(self.facts, writer, out, art=illustration)
        self.assertEqual(calls, ["write", "art"])

    def test_skip_art_if_writer_changed_a_fact(self):
        bad = {**self.answer, "body": self.answer["body"].replace("102 室", "301 室")}
        out = self.root / "bad"
        with self.assertRaisesRegex(ValueError, "正文"):
            generate(self.facts, lambda _: bad, out, art=lambda: self.fail("无效稿不应生成插图"))
        self.assertFalse(out.exists())
        f = {**self.facts, "display_title": "10月25日去拓印"}
        self.assertTrue(check(f, self.answer)["errors"])

    def test_local_downloads_match_the_selected_draft(self):
        out = self.root / "handoff"
        generate(self.facts, lambda _: self.answer, out, library=self.library)
        page = html.fromstring((out / "打开预览.html").read_text())
        self.assertFalse(page.xpath("//script"))
        self.assertEqual(page.xpath("//h1/text()"), [self.answer["title"]])
        downloads = page.xpath("//a[@download]/@href")
        self.assertEqual(len(downloads), 3)
        self.assertEqual([unquote(x) for x in downloads[:2]], ["秀米文字稿.docx", "秀米轻量稿.docx"])
        self.assertTrue(downloads[2].startswith("data:text/markdown;charset=utf-8;base64,"))
        self.assertEqual(
            base64.b64decode(downloads[2].split(",")[1]), (out / "秀米正文.md").read_bytes()
        )
        for uri in page.xpath("//@href|//@src"):
            if uri.startswith("data:"):
                continue
            self.assertTrue((out / unquote(uri)).is_file())
