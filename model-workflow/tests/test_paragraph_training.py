"""No MLX or external service required for preparing and checking blinded passages."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from model import paragraph
from training.writing import assess_paragraphs as review, paragraphs, retest


class ParagraphTrial(TestCase):
    def test_equal_inputs_without_targets(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)/"public"
            manifest=paragraphs.export(folder)
            self.assertEqual({k:v['size'] for k,v in manifest["groups"].items()},paragraphs.EXPECTED)
            a,b=(review.read(folder/(s+".json")) for s in ("plain","guided"))
            for short,long in zip(a,b):
                self.assertEqual(short["id"],long["id"])
                self.assertLess(len(short["prompt"]),len(long["prompt"]))
                self.assertEqual(short["prompt"].splitlines()[-1],long["prompt"].splitlines()[-1])
                self.assertEqual(set(json.loads(short["prompt"].splitlines()[-1])),{"稿型","原文"})
            with self.assertRaises(FileExistsError):
                paragraphs.export(folder)

    def test_format_and_preparation(self):
        for obj in (None,"","{}","[]",'{"text":"写在一张纸上。","text":"多写一次。"}',
                    dict(text="有新的内容。",reason="省略其他说明"),dict(text="两段文字。\n另一段。"),
                    dict(text="不是完整句"),dict(text="一。二。三。四。")):
            self.assertFalse(paragraph.parse(obj))
        self.assertEqual(paragraph.parse(dict(text="听过朗读，翻一页。")),"听过朗读，翻一页。")
        for source in ("活动现场由负责人安排。下一位同学发言。","社员示范读法。手机号码 178 0000 0113。",
                       "活动暂时不举行。<b>请等候通知。</b>"):
            with self.assertRaises(ValueError):
                paragraph.brief("预告",source)

    def test_diagnostic_recovers_one_answer_only_and_counts_changing_nothing(self):
        for invalid in ('{}','{"正文":"一。","text":"二。"}','{"text":"一。","text":"一。"}',
                        '{"原文":"原文。"}','{"text":" "}','{"content":123}',None):
            self.assertFalse(retest.extract(invalid))
        self.assertEqual(retest.extract('{"原文":"不要选它。","正文":"只读这一句。"}'),"只读这一句。")
        with TemporaryDirectory() as tmp:
            out=Path(tmp)
            for name in ("adapters.safetensors","adapter_config.json"):
                (out/name).touch()
            jobs,forms,meta=retest.setup(out)
            for key,rows in dict(forms,setup=meta).items():
                retest.keep(out/(key+".json"),rows)
            self.assertTrue(forms["care"][0]["prompt"].endswith(paragraph.BOUNDARY))
            for group,form in retest.METHODS.items():
                with (out/(group+".jsonl")).open("w",encoding="utf8") as stream:
                    for job in forms[form]:
                        k=job["id"]
                        for seed in retest.SEEDS:
                            raw={"text" if seed==42 else "正文":jobs[k]["source"]}
                            row=dict(id=k,seed=seed,s=json.dumps(raw),prompt_hash=review.fingerprint(job["prompt"]))
                            stream.write(json.dumps(row)+"\n")
            groups,rows=retest.blind(out,out)
            self.assertEqual(len(rows),160)
            self.assertTrue(all(len(q["candidates"])==1 for q in groups))
            rates="\n".join(q["candidates"][0]["no"]+"\tA\t原文可用" for q in groups)
            stats=retest.score(rows,rates)["grades"]["wire"]
            self.assertEqual([stats[k] for k in ("A","ready","edited_ready","format_errors")],[32,16,0,16])
            with (out/"base.jsonl").open("a") as handle:
                handle.write(json.dumps(row)+"\n")
            with self.assertRaises(ValueError):
                retest.blind(out,out)

    def test_coverage_and_paired_scores(self):
        with TemporaryDirectory() as tmp:
            base=Path(tmp);data=base/"s";fit=base/"f";out=base/"o"
            meta=paragraphs.export(data)
            fit.mkdir()
            out.mkdir()
            for f in ("adapter_config.json","adapters.safetensors"):
                (fit/f).touch()
            (fit/"metrics.json").write_text(json.dumps(dict(best_epoch=1,exercise_sha256={k:m["sha256"] for k,m in meta["groups"].items()})))
            for method in review.METHODS:
                examples=review.read(data/("plain.json" if method=="plain" else "guided.json"))
                with (out/(method+".jsonl")).open("w",encoding="utf8") as file:
                    for ex in examples:
                        for seed in review.SEEDS:
                            raw="bad" if method=="plain" else '{"text":"一段原样的回答。"}'
                            file.write(json.dumps(dict(seed=seed,id=ex["id"],s=raw,prompt_hash=review.fingerprint(ex["prompt"])))+"\n")
            groups,rows=review.hide(*review.collect(data,fit,out))
            self.assertEqual(len(groups),16)
            self.assertEqual(len(rows),96)
            self.assertFalse(any(v in str(groups) for v in review.METHODS))
            marks="\n".join(x["no"]+"\t"+("C" if x["invalid"] else "B")+"\t可复核" for g in groups for x in g["candidates"])
            report=review.score(rows,marks)
            self.assertEqual(report["pairs"]["plain-base"]["better"],32)
            self.assertEqual(report["pairs"]["base-adapted"]["same"],32)
            self.assertEqual(report["grades"]["plain"]["rejected_cases"],16)
            self.assertEqual(report["unique"],32)
            for invalid in (marks.replace("\tC\t","\tA\t"),marks.split("\n",1)[1],marks+"\n"+marks):
                with self.assertRaises(ValueError):
                    review.score(rows,invalid)
            with (out/"plain.jsonl").open("a") as f:
                f.write((out/"plain.jsonl").read_text().splitlines()[0]+"\n")
            with self.assertRaises(ValueError):
                review.collect(data,fit,out)
