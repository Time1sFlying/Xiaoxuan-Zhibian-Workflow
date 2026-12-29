"""Separate protocol compliance, editorial preference and retaining reader conditions."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from training.writing import selection_trial, retention, desk_checks, submissions


class ProtocolStudy(TestCase):
    def test_shared_pool_and_matching_gold(self):
        a="桌上只有一张报纸、一只杯子和半袋米。"
        b="试音时请用桌上的东西做一段脚步声。"
        fixture=dict(mode="预告",name="演示",rows=[a,b],answer=json.dumps(dict(lead=b)))
        calls=[]
        def request(prompt,seed):
            calls.append(prompt)
            self.assertIn(a,prompt)
            self.assertIn(b,prompt)
            answer='{"pick":2}' if "pick" in prompt else fixture["answer"]
            return dict(adapted=False,seed=seed,n=10,answer=answer,elapsed=1)
        rec=selection_trial.result(fixture,request,42)
        self.assertEqual(len(calls),2)
        self.assertNotIn(b,json.dumps(rec,ensure_ascii=False))
        self.assertTrue(rec["pick"]["reference"])
        self.assertTrue(rec["copy"]["reference"])
        for i in (0,1):
            selection_trial.result(dict(fixture,rows=[a][:i]),request,42)
        self.assertEqual(len(calls),2)

    def test_count_invalid_and_abstain_separately(self):
        def record(a,b):
            return dict(seed=93,count=4,copy=dict(index=a,elapsed=3),pick=dict(index=b,elapsed=1))
        rows=selection_trial.summarize([record(None,0),record(3,2),record(1,1)])
        self.assertEqual(rows[0]["copy"]["invalid"],1)
        self.assertEqual(rows[0]["pick"]["abstain"],1)
        self.assertEqual(rows[0]["pick"]["original"],2)
        self.assertNotIn("reference",rows[0]["pick"])

    def test_skip_history_already_used_and_remove_staff(self):
        with TemporaryDirectory() as tmp:
            earlier=Path(tmp)/"old.jsonl"
            target=Path(tmp)/"new.jsonl"
            orig=dict(title="上周的活动",blocks=["展板上多出了三十只素描的手。"])
            earlier.write_text(json.dumps(orig))
            records=[dict(orig,title="用过的内容"),dict(orig,blocks=["同一标题，不同内容。"]),
                     dict(title="取景记录",blocks=[None,"社员把相机固定在楼道尽头。",
                          "讲解员演示如何选择焦点。","内部安排：会前清点所有器材。"])]
            target.write_text("\n".join(map(json.dumps,records)))
            result=list(selection_trial.history([target],[earlier]))
            self.assertEqual(len(result),1)
            self.assertEqual(len(result[0]["rows"]),2)
            self.assertNotIn("器材",str(result))

    def test_audit_criteria_match_the_source(self):
        expected={s.article.key:(s.retain,s.internal) for s in desk_checks.CASES}
        expected.update({k:[v.split("|") for v in pair] for k,pair in retention.TRACK.items()})
        public=internal=0
        for key,data in {**submissions.requests(),**desk_checks.requests()}.items():
            required,staff=expected[key]
            src=data["facts"]["detail"]+data["facts"]["signup"]
            for phrase in [*required,*staff]:
                self.assertIn(phrase,src,key)
            public+=len(required)
            internal+=len(staff)
        self.assertEqual((public,internal),(155,47))
