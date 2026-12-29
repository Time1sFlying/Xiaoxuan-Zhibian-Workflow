"""Small fixtures for the comparison tools. Neither model weights nor a network are needed."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
from contextlib import nullcontext
from io import StringIO

from training.writing import blind, evaluate, focus, prepare


def dump(p, rows):
    p.write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rows),encoding="utf8")


class Comparison(TestCase):
    def test_focus_option_reaches_real_cli_loop_and_fails_closed_on_a_misrouted_task(self):
        from training.writing import run
        from model import writing_lesson
        call=dict(prompt=writing_lesson.INSTRUCTION+"改这一句",focus=True,adapted=True)
        plain=dict(prompt="复核海报",focus=False,adapted=False)
        row=dict(focus=True,guidance=dict(line_edit={}),calls=[call,plain])
        self.assertEqual(run.verify_route(row,focus=True,weights=True),1)
        self.assertEqual(run.verify_route(dict(focus=True,calls=[]),focus=True,weights=True),0)
        for wrong in (dict(row,focus=False),dict(row,calls=[plain]),dict(row,calls=[dict(call,adapted=False)]),
                      dict(row,calls=[call,dict(plain,adapted=True)]),dict(row,calls=[call,call])):
            with self.assertRaises(ValueError):
                run.verify_route(wrong,focus=True,weights=True)
        with TemporaryDirectory() as folder:
            root=Path(folder)
            for name in ("Qwen3.5-9B-4bit/config.json",".venv/bin/python","weights/adapter_config.json","weights/adapters.safetensors"):
                p=root/name
                p.parent.mkdir(exist_ok=True,parents=True)
                p.touch()
            child=Mock(stdout=StringIO('{"ready":true}\n'))
            child.poll.return_value=None
            args=["run",str(root/"out"),"--mode","adapter","--root",str(root),"--focus","--focus-weights",str(root/"weights")]
            with patch.object(run,"requests_for",return_value={"one":{}}),patch.object(run,"trial",return_value=row) as trial, \
                    patch("sys.argv",args),patch("sys.stdout",StringIO()), \
                    patch.object(run.subprocess,"Popen",return_value=nullcontext(child)) as process:
                run.run()
            self.assertTrue(trial.call_args.kwargs["focus"])
            self.assertEqual(process.call_args.args[0][-1],str((root/"weights").resolve()))

    def test_authored_split_and_private_instruction(self):
        parts=prepare.dataset()
        for key,n in prepare.SIZES.items():
            self.assertEqual(len(parts[key]),n)
            for item in parts[key]:
                self.assertNotIn(item["checks"],item["prompt"])
                self.assertIn("\n材料\n",item["prompt"])
        self.assertEqual(sum(not json.loads(r["answer"])["body"] for r in parts["train"]),11)

    def test_focus_has_an_independent_test_and_no_poster(self):
        parts=focus.dataset()
        self.assertEqual({k:len(v) for k,v in parts.items()},focus.EXPECTED)
        self.assertEqual(sum(not json.loads(r["answer"])["body"] for r in parts["train"]),23)
        previous={i["name"] for i in prepare.dataset()["test"]}
        for elems in parts.values():
            for row in elems:
                self.assertNotIn(row["name"],previous)
                self.assertNotIn(row["checks"],row["prompt"])
                self.assertEqual(set(json.loads(row["answer"])),{"title","body"})
        target=parts["test"][0]
        with TemporaryDirectory() as folder:
            root=Path(folder)
            digest=hashlib.sha256(target["prompt"].encode()).hexdigest()
            for name in ("base","adapted"):
                dump(root/(name+".jsonl"),[dict(id="x",seed=3,prompt_hash=digest,s=target["answer"])])
            g,_,stats=evaluate.pair({"x":target},root,[3],focus_only=True)
            self.assertEqual(set(g["base.3"]["x"]["copy"]),{"title","body"})
            self.assertNotIn("poster_length",stats["adapted"])
            self.assertEqual(stats["adapted"]["full_match"],1)

    def test_model_gets_no_answer_or_comments(self):
        with TemporaryDirectory() as folder:
            root=Path(folder)
            path=root/"test.jsonl"
            dump(path,[dict(prompt="p",answer="a",checks="c")])
            blind.put(root/"manifest.json",dict(test={"rows":1,"sha256":hashlib.sha256(path.read_bytes()).hexdigest()}))
            self.assertEqual(evaluate.cases(root)["x01"]["prompt"],"p")
            dump(path,[dict(prompt="q",answer="a",checks="c")])
            with self.assertRaises(ValueError):
                evaluate.cases(root)

    def test_hashes_seeds_merge_and_votes(self):
        src={"材料":{"1":"放映同一段镜头。"},"可提改句的编号":[1]}
        prompt="改稿\n材料\n"+json.dumps(src,ensure_ascii=False)
        wanted=dict(title="看第二遍",poster="同一段镜头",body=[])
        data={"x":dict(prompt=prompt,answer=json.dumps(wanted))}
        first=dict(id="x",seed=42,prompt_hash=hashlib.sha256(prompt.encode()).hexdigest(),s=json.dumps(wanted))
        other=dict(first,seed=93,s="broken")
        with TemporaryDirectory() as folder:
            root=Path(folder)
            for name in ("base","adapted"):
                dump(root/(name+".jsonl"),[first,other])
            g,j,r=evaluate.pair(data,root,[42,93])
            for stats in r.values():
                self.assertEqual(stats["outputs"],2)
                self.assertEqual(stats["full_match"],1)
                self.assertEqual(stats["valid_edits"],1)
            dest=root/"masked"
            self.assertEqual(blind.prepare(g,j,73,dest,rubric=evaluate.RUBRIC),2)
            page=blind.read(dest/"read.jsonl")
            self.assertNotIn("adapted",page)
            self.assertNotIn("prompt_hash",page)
            with self.assertRaises(ValueError):
                blind.score(dest,dest/"ratings.tsv")
            path=dest/"votes.tsv"
            path.write_text("001\tA\t具体\n001\tC\t缺句\n",encoding="utf8")
            with self.assertRaises(ValueError):
                blind.score(dest,path)
            path.write_text("001\tA\t具体\n002\tC\t缺句\n",encoding="utf8")
            self.assertEqual(len(blind.score(dest,path)["ledger"]),4)
            for rows in ([first,first],[first],[first,dict(other,prompt_hash="x")],[first,dict(other,seed=921)]):
                dump(root/"base.jsonl",rows)
                with self.assertRaises(ValueError):
                    evaluate.pair(data,root,[42,93])

    def test_content_errors_and_fences(self):
        self.assertEqual(evaluate.parse("\x60\x60\x60json\n{\"body\":[]}\n\x60\x60\x60"),dict(body=[]))
        for bad in ("[false]", "先说两句\n{}", "", "null","{'body':[]}"):
            self.assertIsNone(evaluate.parse(bad))
