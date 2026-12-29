"""Contract tests for no-key trials, stale answers, and the actual DOCX exporter."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from model import center, editor, guided_proof, reader_question


ROOT = Path(__file__).resolve().parents[1] / "examples"


def example(name="摄影社试写"):
    return json.loads((ROOT / "editor" / (name + ".json")).read_text(encoding="utf-8"))


def answer(job, reply):
    result = editor.run(job)
    assert result["state"] == "needs_answer", result["state"]
    return dict(job, answers=[*job.get("answers", []), dict(id=result["task"]["id"], reply=reply)])


class Editor(TestCase):
    def test_local_copy_then_answer_with_no_provider_or_render(self):
        job = example()
        with (patch.object(center, "ask") as remote, patch.object(center.local_writer, "write") as local,
              patch.object(center.studio, "generate") as render):
            rules = editor.run(dict(job, source="rules"))
            self.assertEqual((rules["state"], rules["answered"]), ("ready", 0))
            task = editor.run(job)
            self.assertEqual(task["schema"], "sqtp.editor.v1")
            self.assertEqual(task["task"]["number"], 1)
            self.assertNotIn(job["facts"]["signup"], task["task"]["prompt"])
            self.assertIn("相机由社团提供", task["task"]["prompt"])
            reply = '```json\n{"question":"我得自己带相机去吗？"}\n```'
            saved = editor.run(answer(job, reply))
            self.assertEqual(saved["copy"], editor.run(example("摄影社答卷"))["copy"])
            self.assertTrue(saved["guidance"]["reader_question"]["adopted"])
            for fn in (remote, local, render):
                fn.assert_not_called()

    def test_versioned_examples_repeat_and_export_once(self):
        self.assertIn("第二遍停在一个逗号前", editor.run(example("读剧回顾答卷"))["copy"]["body"])
        job = example("摄影社答卷")
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaisesRegex(ValueError, "未答"):
                editor.run(example(), export_store=root)
            self.assertFalse(list(root.iterdir()))
            expected = editor.run(job)
            result = editor.run(job, export_store=root)
            self.assertEqual(result["state"], "exported")
            self.assertEqual(result["copy"], expected["copy"])
            self.assertEqual([p.name for p in root.iterdir()], [result["id"]])
            self.assertIn("phone", result["available"])
            with ZipFile(root / result["id"] / center.DOWNLOADS["lite"]) as archive:
                self.assertIn("自己带相机去吗", archive.read("word/document.xml").decode())

    def test_reject_stale_extra_and_malformed_jobs(self):
        job = example("摄影社答卷")
        for change in ({"style":"新要求"}, {"facts":dict(job["facts"], place="别处")},
                       {"reader":"yunfeng"}, {"answers":job["answers"] * 2},
                       {"answers":[dict(job["answers"][0], reply='{"a":1,"a":2}')]},
                       {"answers":[{}]}, {"source":"rules"}, {"source":"api"}, {"lineStrategy":42},
                       {"readerQuestion":"yes"}, {"ai":True}, {"paint":True}, {"model":"x"},
                       {"facts":dict(job["facts"], confirmed=False)}, {"facts":dict(job["facts"], detail=1)}):
            with self.subTest(change=list(change)), self.assertRaises(ValueError):
                editor.run(dict(job, **change))

    def test_consecutive_prompts_and_prior_replies_are_bound(self):
        job = dict(example(), lineStrategy="joint")
        ids = []
        for _ in range(editor.MAX_CALLS + 1):
            result = editor.run(job)
            if result["state"] != "needs_answer":
                break
            ids.append(result["task"]["id"])
            self.assertEqual(result["task"]["number"], len(ids))
            job = answer(job, {})
        self.assertEqual(result["state"], "ready")
        self.assertGreaterEqual(len(ids), 2)
        self.assertEqual(len(ids), len(set(ids)))
        job["answers"][0]["reply"] = {"title":"另一个回复"}
        with self.assertRaisesRegex(ValueError, "过期"):
            editor.run(job)

    def test_reader_request_keeps_answer_and_notice_together(self):
        source = (ROOT / "folio" / "纸上工作坊.md").read_text(encoding="utf-8")
        facts = dict(center.extract(source, False), confirmed=True, mode="预告", demo=True)
        job = dict(facts=facts, style="开头用一个问题引入，回应同学在分享时要不要发言的顾虑。",
                   readerQuestion=True, layout="letter", reader="yunfeng")
        response = {"question":"小组分享时，我也得说两句吗？"}
        completed = answer(job, response)
        result = editor.run(completed)
        text = result["copy"]["body"]
        self.assertRegex(text, r"^\*\*(?:往期活动试稿，请勿据此报名|活动试排，请勿发布)。\*\*\n\n"
                               r"\*\*小组分享时，我也得说两句吗？\*\*\n\n大家先约好，不打分，不外传。小组分享时，你可以只听。")
        self.assertEqual(text.count("小组分享时，你可以只听。"), 1)
        self.assertIn("最近想不通", text)
        self.assertIn("贴纸", text)
        with TemporaryDirectory() as tmp:
            full = editor.run(completed, export_store=tmp)
            root = Path(tmp) / full["id"]
            self.assertEqual(full["guidance"]["issues"], [])
            for key in ("word", "lite"):
                issues = guided_proof.word_checks(root / center.DOWNLOADS[key], full["facts"],
                                                  full["guidance"], "")
                self.assertEqual(issues, [])
            rows = json.loads((root / "版式.json").read_text(encoding="utf-8"))["blocks"]
            self.assertEqual([b.get("reading") for b in rows[1:4]], ["notice", "lead", "lead"])
            self.assertEqual(rows[4]["asset"], "hero")

    def test_no_topic_substitution_and_no_moving_conditions(self):
        result = editor.run(dict(example(), style="开头用一个问题引入，回应是否必须发言的顾虑。"))
        audit = result["guidance"]["reader_question"]
        self.assertFalse(audit["adopted"])
        self.assertIn("发言", audit["reason"])
        for lead in ("## 第二场", "仅限已报名的成员。", "图片所在段。"):
            rows = [lead, "", "相机由社团提供，不用自己带。"]
            self.assertEqual(reader_question.intro_position(rows, 2, {}, "图片所在段。"), 2)

    def test_broadcast_consent_is_not_submission(self):
        job = example()
        job["facts"]["detail"] = "同学们在话筒前读两遍稿子。\n只有本人另行同意的录音才会播出。\n读稿时可以不署名。"
        job["style"] = "开头用一个问题引入，回应录音是否会播出的顾虑。"
        for question, accepted in (("我交的录音会直接播出去吗？", False), ("我录的这段会播出吗？", True)):
            g = editor.run(answer(job, dict(question=question)))["guidance"]["reader_question"]
            self.assertEqual(g["adopted"], accepted, g)
