"""Training data and unweighted reading tests run on an ordinary Python install."""
from collections import Counter
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from model import reader_pair
from training.workshop import assess_passages as paired, connected


class ConnectedWriting(TestCase):
    def test_new_material_and_no_training_text_at_inference(self):
        with TemporaryDirectory() as d:
            folder=Path(d)/"pages"
            counts=connected.build(folder)
            self.assertEqual(counts,dict(train=60,valid=9,test=9))
            self.assertRaises(FileExistsError,connected.build,folder)
        source=list(connected.rows())
        training={x["source"] for _,x in source}
        self.assertEqual(len(training),78)
        for split,row in source:
            self.assertTrue(reader_pair.decode(row["answer"]))
            self.assertNotIn("我很失败",row["source"])
        tasks=paired.build()
        self.assertEqual(len(tasks),18)
        self.assertEqual(Counter(x["aim"] for x in tasks),{"选":6,"察":6,"邀":6})
        for row in tasks:
            self.assertNotIn(row["source"],training)
            self.assertNotIn(row["id"]+'/',row['prompt'])
            self.assertNotIn("评分",row['prompt'])
            self.assertEqual(row['prompt'],reader_pair.brief(row['source'],row['aim']))

    def test_only_short_public_sources(self):
        for text in ["这是一个小测试。","一个很大的故事。"*12,"工作人员分工：领队联系 13900000000。",
                     "大家在活动中心看一场电影，报名名额有限。","画画的时候请勿发出声音，画完交还画笔。"]:
            self.assertRaises(ValueError,reader_pair.brief,text)
        self.assertIn("舍不得",reader_pair.brief("带一张你舍不得扔的海报，讲讲它的来历。"))
        self.assertRaises(ValueError,reader_pair.brief,"大家不得自行离开教室，等老师回来。")
        for invalid in (None,{},'{"missing":true}',{"opening":"x","next":1},{"opening":"x","next":" "},
                        {"opening":"abc","next":"next","code":"x"}):
            self.assertIsNone(reader_pair.decode(invalid))

    def test_review_rejects_missing_and_duplicate_answers(self):
        batch=paired.build()
        with TemporaryDirectory() as temp:
            folder=Path(temp)
            rows=[json.dumps(dict(id=t["id"],seed=42,s="{}",
                                  prompt_hash=hashlib.sha256(t["prompt"].encode()).hexdigest())) for t in batch]
            for name in ("base","adapted"):
                (folder/(name+".jsonl")).write_text('\n'.join(rows),encoding="utf8")
            replies=paired.answers(batch,folder,[42])
            blind=paired.blind(replies)
            self.assertEqual(len(blind),18)
            self.assertFalse(any("model" in b or "seed" in b for b in blind))
            marks=[dict(x,rating="D") for x in blind]
            summary=paired.summary(paired.score(replies,marks))
            self.assertEqual(summary["adapted"]["rating"],dict(D=18))
            for invalid in (marks[:-1],marks+marks[:1],marks[:-1]+[dict(marks[-1],rating="A")]):
                self.assertRaises(ValueError,paired.score,replies,invalid)
            for invalid in (rows[:-1],rows+rows[:1]):
                (folder/"adapted.jsonl").write_text('\n'.join(invalid),encoding="utf8")
                self.assertRaises(ValueError,paired.answers,batch,folder,[42])
