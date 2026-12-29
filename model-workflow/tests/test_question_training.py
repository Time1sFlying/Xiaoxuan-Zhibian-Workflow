from unittest import TestCase
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from training.writing import questions
from training.workshop.exercises import verify, ABSTAIN
from model import reader_question


class Training(TestCase):
    def test_exercise_counts_abstentions_and_training_guard(self):
        groups=questions.dataset()
        rows=sum(groups.values(),[])
        self.assertEqual(len(rows),100)
        with self.assertRaises(ValueError):
            verify(rows)
        verify(rows,question_task=True)
        for k in ("name","prompt","answer"):
            pair=[r for r in rows if r["answer"]!=ABSTAIN][:2]
            pair[1]=dict(pair[1],**{k:pair[0][k]})
            with self.assertRaises(ValueError):
                verify(pair,question_task=True)

    def test_never_send_author_proposal_or_private_details_to_inference(self):
        with TemporaryDirectory() as tmp:
            dest=Path(tmp)/"question"
            questions.export(dest)
            entries=json.loads((dest/"prompts.json").read_text())
            self.assertEqual(len(entries),16)
            for q in entries:
                self.assertEqual(set(q),{"prompt","id"})
                self.assertTrue(q["prompt"].startswith(reader_question.INSTRUCTION))
                self.assertEqual(set(json.loads(q['prompt'].splitlines()[-1])),{"上文","答复原文"})
        for bad in ("作品请发到name@abc.com。","地址请看 https://example.org。","内部备注。领队负责签到。","填 188 8888 6666。"):
            with self.assertRaises(ValueError):
                reader_question.brief("请看说明。",bad)
