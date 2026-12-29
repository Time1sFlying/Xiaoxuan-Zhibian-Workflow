"""The group page contains fictional copy only. Review choices stay separate."""
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

from training.writing import selection_book as book
from model import opening


class SelectionBook(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.item = dict(key="demo",id="d"*64,rows=["A","B","C"],picks=[2,1,2])
        self.vote = dict(id=self.item["id"],index=2,before=True)

    def group(self, *picks, tag="a"):
        file = self.base/(tag+".json")
        file.write_text(json.dumps(dict(schema=book.SCHEMA,round=tag*24,picks=picks)),encoding="utf8")
        return file

    def test_counts_sessions_not_people_or_exclusive_arms(self):
        a = self.group(self.vote)
        b = self.group(dict(self.vote,before=False,index=-1),tag="b")
        report = book.score([self.item],[a,b])
        self.assertEqual(report["文件数"],2)
        self.assertEqual(report["分组"][book.VISIBLE]["都不选"],1)
        before = report["分组"][book.HIDDEN]
        self.assertEqual([before[k+"一致"] for k in book.LABELS],[1,0,1])
        self.assertEqual(report["明细"][0]["候选序号"],0)
        self.assertNotIn(self.item["id"],json.dumps(report))
        with self.assertRaises(ValueError):
            book.score([self.item],[a,b,a])

    def test_reject_other_questions_duplicates_identifiers_and_malformed_types(self):
        for bad in (dict(index=True), dict(index=3), dict(before=1), dict(index=-2),
                    dict(id="x"*64), dict(id=[]), dict(name="不应出现姓名")):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                book.score([self.item],[self.group(dict(self.vote,**bad))])
        for picks in ([self.vote,self.vote],["bad"],[]):
            with self.assertRaises(ValueError):
                book.score([self.item],[self.group(*picks)])

    def test_matching_office_contents_including_images_and_relationships(self):
        def word(data):
            buf=BytesIO()
            with ZipFile(buf,"w") as z:
                for name,value in data.items():
                    z.writestr(name,value)
            return buf
        parts={"word/document.xml":"同一段","word/media/image1.png":b"pixels"}
        book.same_word(word(parts),word(parts))
        for extra in ({"word/media/image1.png":b"change"},{"other":"extra"},{"word/document.xml":"还有一句"}):
            with self.assertRaises(ValueError):
                book.same_word(word(parts),word({**parts,**extra}))

    def test_only_vetted_prompts_and_exact_fictional_source(self):
        case=book.both()["c02"]
        rows=["戴上耳机，试着在听到自己的上一句话时念下一句。","社员会放一遍正常速度的录音。"]
        prompt=opening.brief("预告",rows)
        op=dict(line=rows[1],version=opening.VERSION,accepted=True,reason="测试")
        rec=dict(source=case,guidance=dict(scene_opening=op),
                 calls=[dict(prompt=prompt,answer=dict(lead=rows[1]),sha256=book.digest(prompt),adapted=False)],
                 copy=dict(summary=rows[1],poster="第一行\n第二行"))
        def create():
            (self.base/"c02.json").write_text(json.dumps(rec))
            return book.question(self.base,"c02")
        self.assertEqual(create()["picks"],[1])
        self.assertNotIn("转接头",create()["material"])
        op.update(version=opening.NUMBERED,pick=2)
        prompt=opening.number_brief("预告",rows)
        rec["calls"][0].update(prompt=prompt,answer={"pick":2},sha256=book.digest(prompt))
        self.assertEqual(create()["rows"],rows)
        op.update(pick=1)
        with self.assertRaises(ValueError):
            create()
        op.update(pick=2)
        rec["calls"][0]["sha256"]="0"*64
        with self.assertRaises(ValueError):
            create()
        rec["calls"][0]["sha256"]=book.digest(prompt)
        rec["source"]["facts"]["name"]="换成其他活动"
        with self.assertRaises(ValueError):
            create()
