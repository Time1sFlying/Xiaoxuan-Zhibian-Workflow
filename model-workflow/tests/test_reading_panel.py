"""Two matched rounds share the exact article but not its ordinal or source labels."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from training.writing import panel,blind


def sample(title="社团试读",body="同学们把纸样描在薄纸上。"):
    return dict(copy=dict(title=title,body=body,summary="在薄纸上画一片瓦。",
                          poster="瓦片\n一片瓦\n周六\n图书馆\n现场参加",title_options=[]))


class Paired(TestCase):
    def setUp(self):
        d=TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root=Path(d.name)
        self.b=self.root/"b"
        self.f=self.root/"f"
        self.jobs={"job":dict(facts={"name":"瓦片","mode":"预告","detail":"照着纸样描一描。","unpublic":"后台编号"})}
        groups={"hidden-alpha":{"job":sample()},"hidden-beta":{"job":sample("瓦片上看见什么")},
                "hidden-gamma":{"job":sample()},"hidden-nil":{"job":{}}}
        self.assertEqual(blind.prepare(groups,self.jobs,6,self.b,body_only=True),2)
        self.assertEqual(blind.prepare(groups,self.jobs,19,self.f),3)
        for src in (self.b,self.f):
            codes=json.loads(blind.read(src/'mapping.json'))["table"]
            (src/"ratings.tsv").write_text("".join(k+"\tB\t审读记录\n" for k in codes),encoding="utf8")
        self.sheet,self.index=panel.pack(self.b,self.f,self.jobs,graded=True)
        self.id=self.index["byCase"]["q01"]["body"]["hidden-alpha"]["id"]
        self.vote=dict(schema=panel.SCHEMA,set=self.sheet["set"],ballot="a1"*16,
                       votes=[dict(case="q01",part="body",choices=[self.id],tags=[panel.TAGS[0]])])

    def test_no_versions_grades_or_private_notes_in_the_portable_reader(self):
        content=panel.render(self.sheet)
        for word in ("hidden-alpha","hidden-beta","hidden-gamma","后台编号","审读记录","@@PAYLOAD@@"):
            self.assertNotIn(word,content)
        self.assertIn("审读记录",panel.render(self.sheet,self.index))
        self.assertNotIn("社团试读",blind.read(self.b/"read.jsonl"))
        for s in self.sheet["cases"][0]["body"]:
            self.assertIn(s["copy"] and set(s["copy"]),(None,{"body"}))
        src=deepcopy(self.sheet)
        src["cases"][0]["facts"]["name"]="</script><img src=x>"
        self.assertNotIn("<img src=x>",panel.render(src))
        self.assertEqual(panel.pack(self.b,self.f,self.jobs)[0],self.sheet)

    def test_only_identical_bodies_share_one_vote_and_none_is_explicit(self):
        none=deepcopy(self.vote)
        none["ballot"]="32"*16
        none["votes"][0]["choices"]=[]
        blank=panel.tally(self.sheet,self.index,[])
        self.assertEqual(blank["ballots"],0)
        tally=panel.tally(self.sheet,self.index,[self.vote,none])
        self.assertEqual(tally["ballots"],2)
        self.assertEqual(tally["parts"]["body"]["answers"],2)
        self.assertEqual(tally["parts"]["body"]["none"],1)
        self.assertEqual(tally["parts"]["full"]["answers"],0)
        self.assertEqual(tally["parts"]["body"]["picked"],dict(zip(
            ("hidden-alpha","hidden-beta","hidden-gamma","hidden-nil"),(1,1,1,0))))

    def test_do_not_silently_merge_invalid_missing_or_duplicate_responses(self):
        vote=self.vote
        row=vote["votes"][0]
        missing=self.index["byCase"]["q01"]["body"]["hidden-nil"]["id"]
        with self.assertRaises(ValueError):
            panel.tally(self.sheet,self.index,[vote,vote])
        for item in (None,[],dict(vote,private="姓名"),dict(vote,votes=[]),dict(vote,ballot=56),
                     dict(vote,set="other"),dict(vote,votes=[row,row]),dict(vote,schema="old")):
            with self.assertRaises(ValueError):
                panel.verify(self.sheet,item)
        for bad in (None,{},dict(row,case="q02"),dict(row,part="title"),
                    dict(row,choices=[self.id]*2),dict(row,tags=[False]),dict(row,extra="号码"),
                    dict(row,choices=[[1]]),dict(row,choices=[missing]),dict(row,tags=[panel.TAGS[1]]*2)):
            with self.assertRaises(ValueError):
                panel.verify(self.sheet,dict(vote,votes=[bad]))

    def test_bad_key_and_mismatched_body_stop_before_unmasking(self):
        changed=deepcopy(self.jobs)
        changed["job"]["facts"]["detail"]="另一活动。"
        with self.assertRaises(ValueError):
            panel.pack(self.b,self.f,changed)
        p=self.f/"read.jsonl"
        text=p.read_text()
        p.write_text(text.replace("薄纸上","画布上"),encoding="utf8")
        with self.assertRaises(ValueError):
            panel.pack(self.b,self.f,self.jobs)
        p.write_text(text,encoding="utf8")
        table=json.loads((self.b/"mapping.json").read_text())
        table["table"][self.id]["methods"].append("hidden-alpha")
        (self.b/"mapping.json").write_text(json.dumps(table),encoding="utf8")
        with self.assertRaises(ValueError):
            panel.pack(self.b,self.f,self.jobs)
