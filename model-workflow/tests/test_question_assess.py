import json
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from training.writing import assess_questions as assess, questions
from model import reader_question as task


class Assessment(TestCase):
    def test_strict_format_and_distinct_missing(self):
        self.assertEqual(task.parse(' {"question": ""} '),"")
        self.assertIsNone(task.parse(' {"question":"","question":""} '))
        for bad in (None, False,"[]","这段可以留空","{}",'{"question": null}','{"q":"","question":""}'):
            self.assertIsNone(task.parse(bad))
        self.assertTrue(task.shape("每人要带几张纸？"))
        self.assertFalse(task.shape("集合吗？"))
        self.assertFalse(task.shape("每人要带几张纸？？"))

    def test_pairing_cannot_hide_malformed_or_repeated_answers(self):
        with TemporaryDirectory() as tmp:
            d = Path(tmp)
            meta = questions.export(d/"exercises")
            stats = dict(best_epoch=2,allowed_repeat='{"question":""}',
                         exercise_sha256={k:v["sha256"] for k,v in meta["groups"].items()})
            (d/"metrics.json").write_text(json.dumps(stats))
            cases = json.loads((d/"exercises/prompts.json").read_text())
            lines = [json.dumps(dict(id=r["id"],seed=z,prompt_hash=hashlib.sha256(r["prompt"].encode()).hexdigest(),
                                     s='{"question":""}')) for r in cases for z in (42,93)]
            for m in ("base","adapted"):
                (d/(m+".jsonl")).write_text("\n".join(lines))
            jobs, samples = assess.collect(d/"exercises",d,d)
            cards, answers = assess.prepare(jobs,samples)
            self.assertEqual(len(cards),16)
            self.assertTrue(all("method" not in r and "seed" not in r for r in cards))
            tsv = "\n".join(r["no"]+"\tB\t核对" for r in cards)
            self.assertEqual(assess.score(answers,tsv)["counts"]["adapted"],
                             dict(n=32,format=32,keep=8,ask=0,A=0,B=32,C=0))
            for bad in (tsv.replace("\tB","\tA"), tsv+"\n"+tsv,tsv.split("\n")[0]):
                with self.assertRaises(ValueError):
                    assess.score(answers,bad)
            for new in (lines[:-1],lines+[lines[0]],[lines[0]]+lines[:-1],[lines[0].replace("q01","q16")]+lines[1:]):
                (d/"base.jsonl").write_text("\n".join(new))
                with self.assertRaises(ValueError):
                    assess.collect(d/"exercises",d,d)
