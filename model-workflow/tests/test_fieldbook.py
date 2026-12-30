"""Offline trials with actual DOCX bytes and tiny synthetic illustrations."""
from base64 import b64decode, b64encode
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from docx import Document
from PIL import Image

from model import scene_art, studio, word, word_preview, xiumi
from training.writing import edition_book, fieldbook, fieldbook_cli as cli


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def png(color, size=(48, 32)):
    stream = BytesIO()
    Image.new("RGB", size, color).save(stream, "PNG")
    return stream.getvalue()


def snapshot(root):
    return {p.relative_to(root): fieldbook.identity(p.read_bytes()) for p in root.rglob("*") if p.is_file()}


class Fieldbook(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.out = self.root / "图册"
        self.manifest = self.root / "清单.json"
        for table in (scene_art.ART, scene_art.BY_HASH):
            mocked = patch.dict(table)
            mocked.start()
            self.addCleanup(mocked.stop)

    def project(self, name, *, kind="graphic", body="把木条搭起来。", poster=True, legacy=False,
                date="周六", subtitle="搭一座桥", wrong_word=False, credit="编辑丨木桥社"):
        root = self.root / name
        (root / "素材").mkdir(parents=True)
        color = {"graphic":"grey", "anime":"red", "photo":"blue"}[kind]
        hero = png(color)
        sha = fieldbook.identity(hero)
        asset = "素材/主视觉.png"
        (root / asset).write_bytes(hero)
        plan = dict(assets=dict(hero=dict(path=asset, sha256=sha)), blocks=[
            dict(type="image", asset="hero"), dict(type="section", runs=[dict(text="动手试试")]),
            dict(type="paragraph", runs=[dict(text=body)]), dict(type="credit", runs=[dict(text=credit)])])
        if kind == "photo":
            plan["blocks"].insert(1, dict(type="caption", reading="generated", runs=[dict(text=scene_art.PHOTO_NOTE)]))
        facts = dict(name="木桥", account="模型社", mode="预告", date=date, detail="仅供审核的底稿")
        copy = dict(title="一座桥", summary="一起搭桥", body="## 动手试试\n"+body, poster=subtitle)
        spec = dict(style="joint", reason="木工", choices=["joint", "post"])
        project = dict(facts=facts, copy=copy, theme="garden", xiumi=spec, artSource="不公开的素材路径",
                       available=["poster"] if poster else [])
        if kind != "graphic":
            key = "test_" + kind
            scene_art.ART[key] = dict(medium=kind, parent="test")
            scene_art.BY_HASH[sha] = key
            project.update(artStyle=kind, artKey=key)
        report = dict(facts_hash=studio.checksum(facts), response_hash=studio.checksum(copy),
                      layout=dict(hash=studio.checksum(plan)), xiumi=spec, poster_status="png" if poster else "skipped")
        if poster:
            folder = root / "海报与封面"
            folder.mkdir()
            raw = png(color, (1200, 1800))
            (folder / "海报.png").write_bytes(raw)
            if legacy:
                (folder / "海报.svg").write_text(
                    '<svg xmlns:xlink="http://www.w3.org/1999/xlink"><text id="event">木桥</text>'
                    '<image xlink:href="data:image/png;base64,'+b64encode(hero).decode()+'"/></svg>', encoding="utf-8")
            else:
                project["posterHash"] = report["poster_sha256"] = fieldbook.identity(raw)
        for filename, data in (("project.json",project), ("审核.json",report), ("版式.json",plan)):
            write(root / filename, data)

        def doc(style=None):
            d = Document()
            word.picture(d.add_paragraph(), hero, 2, "木桥")
            if kind == "photo":
                d.add_paragraph(scene_art.PHOTO_NOTE)
            if style:
                word.picture(d.add_paragraph(), png("gold"), 2, xiumi.LABEL+"动手试试")
            else:
                d.add_paragraph("动手试试")
            d.add_paragraph("错稿" if wrong_word and style == "post" else body)
            d.add_paragraph(credit)
            d.core_properties.title = style or "轻量"
            buf = BytesIO()
            d.save(buf)
            return buf.getvalue()

        lite = root / word_preview.LIGHT_WORD
        lite.write_bytes(doc())
        styles = [dict(key=k, name=xiumi.NAMES[k], reason="", ink="", accent="", paper="", marks=[], desc="",
                       data=doc(k)) for k in spec["choices"]]
        (root / xiumi.OUTPUT).write_bytes(styles[0]["data"])
        proof = root / "Word导入预览.html"
        word_preview.write_preview(root / xiumi.OUTPUT, proof, light=lite, styles=styles)
        with proof.open("a", encoding="utf-8") as stream:
            stream.write("<script>untrustedProjectCode()</script>")
        return root

    def select(self, *choices, **metadata):
        write(self.manifest, [dict(metadata, editions=[dict(title=f"稿{i}", folders=list(paths))
                                                      for i,paths in enumerate(choices,1)])])
        return cli.build([], self.out, manifest=self.manifest)

    def test_review_points_are_explicit_and_links_stay_inside_the_book(self):
        point=dict(point="十位同学到场",selected="full",written="partial",note="缺少人数")
        record={"points":[point],"related":["x"],"scope":"一场活动"}
        fieldbook.validate_audit(record,{"x","y"})
        for other in (dict(record,related=["x","x"]),dict(record,related=["z"]),
                      dict(record,original="字"*6501),dict(record,points=[]),
                      dict(record,points=[dict(point,written="pass")]),dict(record,points=[dict(point,link="file")])):
            with self.assertRaises(ValueError):
                fieldbook.validate_audit(other,{"x","y"})

    def test_offline_command_and_repeat_refuses_to_overwrite(self):
        project = self.project("社团样稿")
        cmd = [sys.executable, "-B", "-m", "training.writing.fieldbook_cli", str(project),
               "--recommended-only", "-o", str(self.out)]
        cwd = Path(__file__).resolve().parents[1]
        run = subprocess.run(cmd, cwd=cwd, capture_output=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        page = (self.out / "index.html").read_text(encoding="utf-8")
        row = json.loads(edition_book._payload(page, "payload"))["items"][0]
        self.assertEqual(list(row["editions"][0]["media"][0]["styles"]), ["joint"])
        before = snapshot(self.out)
        self.assertNotEqual(subprocess.run(cmd, cwd=cwd, capture_output=True).returncode, 0)
        self.assertEqual(snapshot(self.out), before)

    def test_multiple_projects_exact_downloads_escaped_text_and_no_source_files(self):
        attack = '</script><img src="x" onerror="run()">'
        a = self.project("一", body=attack)
        b = self.project("二", poster=False)
        before = snapshot(self.root)
        index, files, posters, old = cli.build([a,b], self.out, title=attack)
        self.assertEqual((files, posters, old), (6,1,0))
        self.assertEqual(set(snapshot(self.out)), {Path("index.html"), Path("配套海报/01-1-1.png")})
        page = index.read_text(encoding="utf-8")
        for hidden in (attack, "untrustedProjectCode", str(self.root), "仅供审核的底稿", "不公开的素材路径"):
            self.assertNotIn(hidden, page)
        payload = json.loads(edition_book._payload(page,"payload"))
        self.assertEqual(payload["title"], attack)
        first, second = [row["editions"][0] for row in payload["items"]]
        self.assertTrue(first["copy"]["body"].endswith(attack))
        m = first["media"][0]
        self.assertNotIn("poster", second["media"][0])
        self.assertEqual((self.out / m["poster"]).read_bytes(), (a / "海报与封面/海报.png").read_bytes())
        lite = b64decode(m["lite"])
        self.assertEqual(lite, (a / word_preview.LIGHT_WORD).read_bytes())
        self.assertEqual(edition_book.recover(lite,m["styles"]["joint"]), (a / xiumi.OUTPUT).read_bytes())
        self.assertEqual(before, {p:h for p,h in snapshot(self.root).items() if p.parts[0] != self.out.name})

    def test_versions_and_paired_art_in_manifest_order(self):
        self.project("初稿", body="先看木条。", poster=False)
        self.project("动画", kind="anime")
        self.project("摄影", kind="photo", legacy=True)
        index, count, posters, old = self.select(["初稿"], ["动画", "摄影"], note="先读第二稿")
        self.assertEqual((count,posters,old), (9,2,1))
        row = json.loads(edition_book._payload(index.read_text(encoding="utf-8"),"payload"))["items"][0]
        self.assertEqual(row["note"], "先读第二稿")
        self.assertEqual([ed["title"] for ed in row["editions"]], ["稿1","稿2"])
        media = row["editions"][1]["media"]
        self.assertEqual([m["kind"] for m in media], ["anime","photo"])
        self.assertNotEqual(media[0]["posterHash"], media[1]["posterHash"])

    def test_reject_changed_prose_poster_copy_duplicate_style_and_other_event(self):
        self.project("原稿", kind="anime")
        self.project("换文案", kind="photo", body="看看木桥。")
        self.project("换短句", kind="photo", subtitle="另一句")
        self.project("换署名", kind="photo", credit="编辑丨另一位同学")
        self.project("换日期", kind="photo", date="周五")
        for item in ("换文案", "换短句", "换署名", "换日期", "原稿"):
            with self.subTest(item=item), self.assertRaises(ValueError):
                self.select(["原稿", item])
            self.assertFalse(self.out.exists())
        with self.assertRaises(ValueError):
            self.select(["原稿"], ["换日期"])

    def test_reject_swapped_png_word_and_source_image(self):
        a = self.project("错图")
        target = a / "海报与封面/海报.png"
        original = target.read_bytes()
        target.write_bytes(png("white", (1200, 1800)))
        with self.assertRaisesRegex(ValueError, "海报已改变"):
            cli.build([a], self.out)
        target.write_bytes(original)
        (a / "素材/主视觉.png").write_bytes(png("white"))
        with self.assertRaisesRegex(ValueError, "原图与版式"):
            cli.build([a], self.out)
        b = self.project("错稿", wrong_word=True)
        with self.assertRaisesRegex(ValueError, "Word 的文字"):
            cli.build([b], self.out)
        self.assertFalse(self.out.exists())

    def test_audit_and_legacy_svg_must_match_project(self):
        root = self.project("旧工程", legacy=True)
        svg = root / "海报与封面/海报.svg"
        svg.write_text(svg.read_text(encoding="utf-8").replace("木桥", "另一场"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "旧版海报"):
            cli.build([root], self.out)
        data = cli._json(root / "project.json")
        data["copy"]["body"] = "另一篇稿件"
        write(root / "project.json", data)
        with self.assertRaisesRegex(ValueError, "审核记录"):
            cli.build([root], self.out)
        self.assertFalse(self.out.exists())

    def test_no_overwrite_or_path_escape(self):
        a = self.project("原始作品")
        before = snapshot(a)
        for path in (a, a / "project.json", a / "新目录" / "图册"):
            with self.assertRaises(ValueError):
                cli.build([a], path)
        self.assertFalse((a / "新目录").exists())
        self.assertEqual(snapshot(a), before)
        for name in ("../原始作品", str(a), "C:\\原始作品", "", 1):
            with self.assertRaises(ValueError):
                self.select([name])
        with self.assertRaises(ValueError):
            self.select(["原始作品"], reader="<script>run()</script>")
        self.manifest.write_text('[{"editions":[],"editions":[]}]', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "重复字段"):
            cli.build([], self.out, manifest=self.manifest)
        self.assertFalse(self.out.exists())

    def test_symlinks_cannot_replace_input_or_output(self):
        a = self.project("作品")
        file = a / "project.json"
        saved = self.root / "原件.json"
        file.rename(saved)
        try:
            file.symlink_to(saved)
        except OSError as exc:
            self.skipTest(str(exc))
        with self.assertRaisesRegex(ValueError, "符号链接"):
            cli.build([a], self.out)
        self.out.symlink_to(self.root / "不存在")
        with self.assertRaisesRegex(ValueError, "新目录"):
            cli.build([a], self.out)
