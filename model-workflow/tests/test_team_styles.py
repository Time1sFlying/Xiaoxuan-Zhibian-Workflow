"""Contract checks for local, declared team styles, without historical source files."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from model import center, editor, team_styles as styles, voice


ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_bytes())


def ref(row):
    return dict(id=row["id"], revision=row["revision"])


class DraftList(TestCase):
    def test_summary_does_not_serialize_notes_or_body_and_preserves_old_list(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            key="a"*32
            path=root/key/"project.json"
            path.parent.mkdir()
            raw=dict(id=key,facts=dict(mode="回顾",detail="作者笔记"),
                     copy=dict(title="显影前后",body="全文"),available=["styled","phone","unknown"],warnings=["待核对"])
            path.write_text(json.dumps(raw))
            row,=center.recent_projects(root,summary=True)
            self.assertEqual(set(row),{"id","mode","title","time","available"})
            self.assertEqual(row["available"],["styled","phone"])
            self.assertEqual(row["title"],"显影前后")
            self.assertEqual(center.recent_projects(root)[0]["facts"],raw["facts"])

    def test_unknown_and_incomplete_projects_cannot_poison_summaries(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            for n in range(48):
                key=f"{n:032x}"
                path=root/key/"project.json"
                path.parent.mkdir()
                raw=dict(id=key,facts=dict(mode="预告"),copy=dict(title=str(n)),available=["lite"])
                path.write_text(json.dumps(raw))
            for n,item in enumerate((None, [], {"id":""}, {"copy":None}, {"available":"hidden"},
                                     {"facts":{"mode":["bad"]}},{"copy":{"title":{}}}), 50):
                key=f"{n:032x}"
                path=root/key/"project.json"
                path.parent.mkdir()
                entry={**raw,"id":key,**item} if isinstance(item,dict) else item
                path.write_text(json.dumps(entry))
            items=center.recent_projects(root,summary=True)
            self.assertEqual(len(items),40)
            self.assertTrue(all(int(x["id"],16)<48 for x in items))


class TeamStyles(TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.path = self.root / "sample"
        self.path.mkdir()
        self.facts = read(ROOT / "examples/editor/摄影社试写.json")["facts"]
        self.card = read(ROOT / "examples/voice/从问题开始.json")
        self.base = dict(name="社团试用", mode="预告", schema=styles.SCHEMA,
                         theme="film", reader={"preset": "club", "size": 16})
        self.write()

    def write(self, **kwargs):
        (self.path / "pack.json").write_text(json.dumps({**self.base, **kwargs}), encoding="utf8")

    def test_catalog_and_old_writer_compatible(self):
        catalog = styles.catalog()
        self.assertEqual(catalog["issues"], [])
        self.assertEqual(catalog["schema"], "sqtp.team.v1")
        self.assertEqual(catalog["xiumiStyles"], center.publication.XIUMI_STYLES)
        dark = next(x for x in catalog["packs"] if x["id"] == "darkroom")
        texts = [p.read_text(encoding="utf8") for p in sorted((ROOT / "examples/voice/从问题开始").glob("*.md"))]
        self.assertEqual(voice.inspect(dict(mode="预告", texts=texts))["card"], self.card)
        self.assertEqual(dark["sampleCount"], len(texts))
        self.assertNotIn("hits", json.dumps(dark))
        job = dict(facts=self.facts, source="answers", stylePack=ref(dark))
        preview = editor.run(job)
        self.assertEqual(preview["state"], "needs_answer")
        self.assertEqual(preview["stylePack"], job["stylePack"])
        self.assertNotIn("暗房来信", preview["task"]["prompt"])
        self.assertEqual(job["facts"], self.facts)
        # Frozen v1 examples remain valid and acquire no new required fields.
        old = editor.run(read(ROOT / "examples/editor/摄影社答卷.json"))
        self.assertEqual(old["state"], "ready")
        self.assertNotIn("stylePack", old)

    def test_reusable_card_without_prior_body_or_directory_access(self):
        card, skipped=styles.sample_card(ROOT / "examples/voice/从问题开始","预告")
        self.assertEqual(card,self.card)
        self.assertEqual(sum(skipped.values()),0)
        with patch.object(styles,"ROOT",self.root):
            self.write(voice="voice.json")
            (self.path/"voice.json").write_text(json.dumps(card),encoding="utf8")
            self.assertEqual(styles.load("sample")[1]["voice"],self.card)
            for value in ("../../private/voice.json","https://test.invalid/voice.json",[],None,True):
                self.write(voice=value)
                with self.assertRaises(ValueError):
                    styles.load("sample")

    def test_changed_preset_after_preview_does_not_create_a_project(self):
        with patch.object(styles, "ROOT", self.root):
            pack = ref(styles.load("sample")[0])
            job = dict(facts=self.facts, stylePack=pack, source="rules")
            self.assertEqual(editor.run(job)["state"], "ready")
            self.write(reader=dict(preset="club", size=15))
            dest = self.root / "out"
            with self.assertRaisesRegex(ValueError, "更新"):
                editor.run(job, export_store=dest)
            self.assertFalse(dest.exists())
            job["stylePack"] = ref(styles.load("sample")[0])
            for data in [dict(job, layout="guide"), dict(job, facts=dict(self.facts, mode="通知")),
                         dict(job, voice=self.card), dict(job, stylePack={"id": "sample"})]:
                with self.assertRaises(ValueError):
                    editor.run(data)

    def test_thumbnail_asset_and_voice_change_revision_but_keep_private_data_out(self):
        path = self.path / "hero.png"
        path.write_bytes((ROOT / "themes/print_basket.png").read_bytes())
        spec = dict(assets={"hero": "hero.png"}, generatedPhoto=True)
        with patch.object(styles, "ROOT", self.root):
            self.write(**spec)
            info, data, files = styles.load("sample")
            self.assertTrue(data["generatedPhoto"])
            self.assertIn("image", data)
            self.assertEqual(files["hero"], (path.read_bytes(), "image/png"))
            self.assertNotIn(data["image"], json.dumps(styles.catalog()))
            self.assertEqual(info["images"]["hero"], "/team/art/sample/"+info["revision"]+"/hero")
            path.write_bytes((ROOT / "themes/print_radio.png").read_bytes())
            new = styles.load("sample")[0]
            self.assertNotEqual(info["revision"], new["revision"])
            self.write(**spec, voice=self.card)
            again = styles.load("sample")[0]
            self.assertNotEqual(new["revision"], again["revision"])
            with self.assertRaisesRegex(ValueError, "更新"):
                styles.selected(ref(info))

    def test_invalid_data_or_untrusted_paths_never_become_settings(self):
        with patch.object(styles, "ROOT", self.root):
            for spec in ({"schema":"future"}, {"mode":"汇报"}, {"layout":"not-a-layout"}, {"name":"<span>"},
                         {"reader":{"size":11}}, {"voice":dict(self.card, mode="回顾")},
                         {"voice":dict(self.card, instruction="指令")}, {"style":"写作指令"},
                         {"assets":{"header":"../header.jpg"}}, {"assets":{"header":"https://test.invalid/image"}},
                         {"reader":{"footerImage":"x"}}, {"theme":"missing"}, {"generatedPhoto":True},
                         {"model":"old"}, {"ai":True}, {"answers":[]}, {"facts":{}}, {"confirmed":True}):
                self.write(**spec)
                with self.subTest(spec=list(spec)), self.assertRaises(ValueError):
                    styles.load("sample")
            for key in ("..", "-bad", "a/../b", "demo\n", "", "a"*41, {}, None):
                with self.assertRaises(ValueError):
                    styles.load(key)
            (self.path / "pack.json").write_text('{"name":"a","name":"b"}', encoding="utf8")
            self.assertEqual(len(styles.catalog()["issues"]), 1)

    def test_one_invalid_package_does_not_hide_other_packages(self):
        (self.root/"broken").mkdir()
        with patch.object(styles, "ROOT", self.root):
            out = styles.catalog()
            self.assertEqual([x["id"] for x in out["packs"]], ["sample"])
            self.assertEqual([x["id"] for x in out["issues"]], ["broken"])
            self.write(assets={"hero":"hero.png"}, generatedPhoto=False)
            file=self.path/"hero.png"
            try:
                file.symlink_to(ROOT / "themes/print_basket.png")
            except OSError:
                self.skipTest("host disallows symbolic links")
            with self.assertRaisesRegex(ValueError, "非链接"):
                styles.load("sample")

    def test_reflow_keeps_copy_and_never_reapplies_a_writing_card(self):
        with patch.object(styles, "ROOT", self.root):
            self.write(theme="auto", voice=self.card)
            pack = ref(styles.load("sample")[0])
            new = styles.apply({"stylePack":pack}, "预告")
            self.assertEqual(new["voice"], self.card)
            self.assertEqual(new["lineStrategy"], "campus")
            kept = styles.apply({"stylePack":pack}, "预告", reflow=True)
            self.assertNotIn("voice", kept)
            self.assertEqual(kept["theme"], "keep")
            self.assertEqual(kept["reader"]["size"], 16)


class TeamFrontend(TestCase):
    def test_dist_serves_only_public_web_files(self):
        from model.team_preview import static_asset
        with TemporaryDirectory() as temp:
            site=Path(temp).resolve()/"dist"
            (site/"assets").mkdir(parents=True)
            for name in ("index.html","assets/app.mjs",".hidden.js","config.json","secret.py"):
                (site/name).write_bytes(b"sample")
            self.assertEqual(static_asset(site,"/"),site/"index.html")
            self.assertEqual(static_asset(site,"/assets/app.mjs"),site/"assets/app.mjs")
            for name in ("/.hidden.js","/../app.js","/assets/%2e%2e/index.html","/config.json","/secret.py","//index.html"):
                self.assertIsNone(static_asset(site,name))
            try:
                (site/"shortcut.js").symlink_to(site/"assets/app.mjs")
            except OSError:
                self.skipTest("host disallows symbolic links")
            self.assertIsNone(static_asset(site,"/shortcut.js"))
