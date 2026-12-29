"""Only generated documents. Actual five-width rendering has a separate offline test."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from docx import Document
from model import balance_word
from model.demo import SAMPLE


class BalanceWord(TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.source=self.root/'秀米带图稿.docx'
        self.out=self.root/'new'
        self.text="这是一场面向同学的交流。先看 GitHub 上的记录，再填写表格。"
        self.change=dict(block=1,original=self.text,
                         pieces=["这是一场面向同学的交流。","先看 GitHub 上的记录，\n再填写表格。"])
        doc=Document()
        p=doc.add_paragraph()
        p.add_run(self.text[:8]).bold=True
        p.add_run(self.text[8:])
        doc.add_picture(str(SAMPLE/'art.png'))
        doc.add_paragraph("原始尾标")
        doc.save(self.source)

    def test_relative_paths_are_resolved_before_switching_to_the_node_directory(self):
        import json
        with patch.object(balance_word.subprocess,"run") as run:
            run.return_value.stdout=json.dumps([dict(widths=[{}]*5)])
            balance_word.inspect(["来稿/轻量稿.docx"],True)
            self.assertEqual(Path(run.call_args.args[0][-1]),Path("来稿/轻量稿.docx").resolve())

    def test_split_retains_styled_words_media_and_order(self):
        target=self.root/'new.docx'
        self.assertEqual(balance_word.revise(self.source,target,[self.change]),[1])
        doc=Document(target)
        self.assertEqual([p.text for p in doc.paragraphs[:2]],self.change["pieces"])
        self.assertEqual(doc.paragraphs[0].runs[0].text,self.text[:8])
        self.assertTrue(doc.paragraphs[0].runs[0].bold)
        self.assertEqual(balance_word._signature(target),balance_word._signature(self.source))
        self.assertEqual(len(doc.inline_shapes),1)
        with self.assertRaises(ValueError):
            balance_word.revise(self.source,target,[])

    def test_reject_changed_text_or_unverified_paragraphs(self):
        for change in (dict(self.change,original="别的稿子"),dict(self.change,pieces=["改了一个字。"]),
                       dict(self.change,pieces=[self.text[:6],self.text[6:]])):
            doc=Document(self.source)
            self.assertFalse(balance_word.apply_breaks(doc.paragraphs[0],change))
            self.assertEqual(doc.paragraphs[0].text,self.text)

    def test_deterioration_in_any_width_rolls_back(self):
        before=dict(images=1,widths=[dict(width=i,issues=[]) for i in range(5)],changes=[self.change])
        after=dict(images=1,widths=[dict(width=i,issues=["new"] if i==4 else []) for i in range(5)])
        with patch.object(balance_word,'inspect',side_effect=[[before],[after]]):
            results=balance_word.run(self.root,self.out)
        self.assertFalse(results[0]["changed"])
        self.assertEqual(self.source.read_bytes(),(self.out/self.source.name).read_bytes())
        self.assertTrue((self.out/'Word导入预览.html').is_file())
        with self.assertRaises(ValueError):
            balance_word.run(self.root,self.out)

    def test_no_suggestions_preserve_exact_file(self):
        dest=self.root/'same.docx'
        self.assertFalse(balance_word.revise(self.source,dest,[]))
        self.assertEqual(self.source.read_bytes(),dest.read_bytes())
