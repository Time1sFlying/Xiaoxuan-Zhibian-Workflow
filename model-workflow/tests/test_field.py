"""The editorial task may change without silently changing the original comparison."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from collections import Counter

from model import reader_line as reader
from training.workshop import field, compare_readers, readers


class SampleExperiment(TestCase):
    def test_disjoint_reading_exercises_and_prompts(self):
        entries=list(readers.rows())
        self.assertEqual(Counter(k for k,_ in entries),dict(train=72,valid=12,test=12))
        tasks=compare_readers.build()
        self.assertEqual(len(tasks),18)
        older={x["source"] for _,x in entries}
        self.assertFalse(older & {e["text"] for e in tasks})
        batch=field.build()
        self.assertEqual(len(batch),36)
        self.assertEqual(Counter(t["aim"] for t in batch),{'选':12,'察':12,'邀':12})
        for front,back in zip(batch[:18],batch[18:]):
            self.assertNotIn(front['text'],older)
            self.assertEqual(front['text'],back['text'])
            self.assertNotEqual(front['prompt'],back['prompt'])
            self.assertNotIn('topic',back['prompt'])
        with TemporaryDirectory() as temp:
            p=Path(temp)/'cases'
            self.assertEqual(readers.build(p),dict(train=72,valid=12,test=12))
            self.assertRaises(FileExistsError,readers.build,p)

    def test_shuffled_comparison_retains_denominators(self):
        cases=field.build()
        with TemporaryDirectory() as d:
            a,b=(Path(d)/x for x in ("base","other"))
            rows=[dict(id=x['id'],seed=111,s='{"lead":""}',
                       prompt_hash=hashlib.sha256(x['prompt'].encode()).hexdigest()) for x in cases]
            def write(p,r):
                p.write_text('\n'.join(json.dumps(row,ensure_ascii=False) for row in r),encoding="utf8")
            write(a,rows)
            write(b,rows[::-1])
            answers=field.inspect(cases,[a,b],[111])
            self.assertEqual(len(answers),72)
            unique=field.blind(answers,151)
            self.assertEqual(len(unique),18)
            self.assertNotIn("model",unique[0])
            self.assertNotIn("issue",str(unique))
            self.assertFalse(any(x["admitted"] for x in answers))
            self.assertRaises(ValueError,field.ledger,answers,unique,{})
            scores=field.ledger(answers,unique,{x['id']:"D" for x in unique})
            self.assertTrue(all(x['total']==18 and x['rating']=={'D':18}
                                for x in field.summary(scores).values()))
            for bad in [rows[:-1], rows+[rows[1]], rows[1:]+[dict(rows[0],prompt_hash="wrong")]]:
                write(b,bad)
                self.assertRaises(ValueError,field.inspect,cases,[a,b],[111])

    def test_public_and_participation_boundary(self):
        self.assertRaises(ValueError, reader.direct, "负责人手机号 13999999999。")
        self.assertRaises(ValueError, reader.direct, "在走廊里和搭档交换画稿。","邀","负责人 13999999999。")
        self.assertEqual(reader.choose("来试试两种拍法。","不用问句"),"邀")
        self.assertEqual(reader.choose("自己挑一个封面，换换位置。"),"选")
        source="领队说明场地，和社员一起拍摄球场。"
        for bad in ("想听介绍，还是想去拍摄？","想在球场只看不动手吗？","球场为什么大不相同？"):
            self.assertTrue(reader.changes_choice(bad,source),bad)
        self.assertFalse(reader.changes_choice("你想听相声，还是看话剧？","相声或话剧任选一场。"))
        self.assertFalse(reader.changes_choice("换个角度，影子还是一样吗？","从教室两边观察影子。"))
        self.assertTrue(reader.validate_direct("来操场和老师敲敲鼓。","在活动室跟社员学一种鼓点。","邀"))
        self.assertFalse(reader.validate_direct("这段采访，你想留下哪一句？","和搭档把一段采访剪到 30 秒。","选"))
