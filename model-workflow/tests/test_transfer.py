import tempfile
import unittest
from pathlib import Path

from model.collect import local_markdown, public_wx
from model.corpus import corpus, dump, read
from model.dataset import pairs
from model.demo import SAMPLE
from model.studio import request
from model.style import evaluate, profile, rank


class Transfer(unittest.TestCase):
    def test_private_query(self):
        raw = "http://mp.weixin.qq.com/s?__biz=ping&mid=12&sn=abc&idx=1&sessionid=123"
        self.assertNotIn("sessionid", public_wx(raw))
        self.assertIn("__biz=ping", public_wx(raw))
        self.assertEqual(public_wx("https://other.test/s?id=123"), "")

    def test_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            file = folder / "doc.md"
            file.write_text(
                "---\naccount: 甲\ntitle: 小叶\ncategory: 回顾\nevent_id: demo-leaf-1024\n---\n"
                + ("活动内容已核实。\n" * 22),
                encoding="utf8",
            )
            item = local_markdown(file)
            self.assertEqual(item["account"], "甲")
            dump(folder / "docs" / "a.json", item)
            result = corpus(folder / "docs", folder / "ready", "甲")
            self.assertEqual(result["stats"]["n_structure"], 1)
            f = {**read(SAMPLE / "preview.json"), "account": "甲"}
            with self.assertRaisesRegex(ValueError, "本次活动"):
                request(f, folder / "ready")
            with self.assertRaisesRegex(ValueError, "组织"):
                corpus(folder / "docs", folder / "ready", "乙")

    def test_no_misattribution(self):
        with tempfile.TemporaryDirectory() as folder:
            f = Path(folder) / "a.md"
            f.write_text("没有来源的正文" * 50)
            with self.assertRaises(ValueError):
                local_markdown(f)

    def test_exclude(self):
        row = dict(facts=read(SAMPLE / "preview.json"), final=read(SAMPLE / "preview.answer.json"))
        self.assertFalse(pairs([row], "蓝田学园")[2]["ready"])
        row.update(training_allowed=True, approved=True, deidentified=True, source_id="test")
        self.assertFalse(pairs([row], "蓝田学园")[2]["ready"])

    def test_no_event_leak(self):
        rows = []
        for mode, event in [("preview", "A"), ("recap", "A"), ("notice", "B")]:
            f = read(SAMPLE / (mode + ".json"))
            f.update(demo=False, event_id=event)
            rows.append(
                dict(
                    facts=f,
                    final=read(SAMPLE / (mode + ".answer.json")),
                    source_id=mode,
                    approved=True,
                    training_allowed=True,
                    deidentified=True,
                )
            )
        train, val, report = pairs([*rows, rows[0]], "蓝田学园")
        self.assertEqual(len(train) + len(val), 3)
        self.assertEqual(len(report["excluded"]), 1)
        self.assertFalse(set(report["train_events"]) & set(report["valid_events"]))
        self.assertEqual(len(report["valid_events"]), 1)

    def test_title_eval(self):
        data = ["新生季" + str(i) for i in range(20)]
        self.assertEqual(evaluate([*data, *data])["held_out_titles"], 4)
        p = profile("甲", data, [])
        self.assertEqual(len(rank(data, p["model"])), 20)

    def test_change_style(self):
        f = read(SAMPLE / "preview.json")
        self.assertEqual(request(f, SAMPLE / "reference", "rules")["input"]["references"], [])
        self.assertTrue(request(f, SAMPLE / "reference")["input"]["style_suggestions"])
