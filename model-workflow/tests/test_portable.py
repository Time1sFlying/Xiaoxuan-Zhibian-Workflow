"""Handoff HTML includes editable article text and images, not the private project."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from lxml import html
from model import portable, studio, word
from model.demo import SAMPLE


class Portable(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.dest=self.root/"稿件"
        self.f=studio.read(SAMPLE/"preview.json")
        self.copy=studio.read(SAMPLE/"preview.answer.json")
        studio.generate(self.f, lambda _:self.copy,self.dest,theme=dict(
            layout="feature",reader=dict(preset="club",reminders="工作区私有记录")),
            art=SAMPLE/"art.png",posters=False)
        (self.dest/"project.json").write_text("内部策划记录，不可转发",encoding="utf8")

    def test_separate_handoff_from_raw_documents(self):
        with patch("urllib.request.urlopen",side_effect=AssertionError("offline")):
            book=portable.bundle([("一份试读", self.dest),("副本",self.dest)])
        tree=html.fromstring(book)
        data=json.loads(tree.get_element_by_id("data").text)
        self.assertEqual(len(data["pages"]),2)
        self.assertEqual(data["pages"][0]["media"],data["pages"][1]["media"])
        self.assertEqual(len(data["assets"]),len(set(data["pages"][0]["media"].values())))
        self.assertIn("离线存 Word",book)
        self.assertIn("connect-src 'none'",book)
        for private in ("内部策划记录","工作区私有记录",str(self.root),'project.json'):
            self.assertNotIn(private,book)
        page=data["pages"][0]
        self.assertFalse(page["links"])
        self.assertFalse(page["profile"].get("reminders"))
        self.assertEqual(page["wordFields"]["summary"],self.copy["summary"])
        self.assertEqual(page["wordFields"]["title"],self.copy["title"])
        self.assertNotIn("querySelector",page["article"])
        for row in studio.read(self.dest/"版式.json")["blocks"]:
            if row["id"] in page["wordFields"]["rows"]:
                current=page["wordFields"]["rows"][row["id"]]
                self.assertEqual("".join(x["text"] for x in current["runs"]).replace("\n",""),
                                 "".join(x["text"] for x in row["runs"]).replace("\n",""))

    def test_stale_files_do_not_make_a_new_reading(self):
        for name,key in (("稿件.json","body"),("版式.json","title")):
            target=self.dest/name
            blob=target.read_bytes()
            payload=studio.read(target)
            payload[key]="别的内容"
            target.write_text(json.dumps(payload),encoding="utf8")
            with self.assertRaisesRegex(ValueError,"文稿已变化"):
                portable.bundle([("",self.dest)])
            target.write_bytes(blob)
        plan=studio.read(self.dest/"版式.json")
        (self.dest/plan["assets"]["hero"]["path"]).write_bytes(b"not the original")
        with self.assertRaisesRegex(ValueError,"图片已变动"):
            portable.bundle([("",self.dest)])

    def test_count_labels_and_script_like_input(self):
        for rows in [[],[("",self.dest)]*9,[("a"*61,self.dest)]]:
            with self.assertRaises(ValueError):
                portable.bundle(rows)
        page=portable.bundle([("标题</script><script>unexpected()</script>",self.dest)])
        self.assertNotIn("<script>unexpected()",page)
        self.assertIn('id="proofSource"',page)

    def test_quote_options_keep_every_mark_and_emphasis(self):
        runs=[dict(text="请在纸上写下",bold=False),dict(text="“明年的自己”",bold=True),
              dict(text="或“十年以后的家乡”。",bold=False)]
        out=word.phone_runs(dict(type="paragraph",runs=runs))
        self.assertTrue(out[-1]["text"].startswith("\n或"))
        self.assertEqual([dict(s,text=s["text"].replace("\n","")) for s in out],runs)
