"""Acceptance runner boundary tests. Only the ephemeral loopback server is used."""
from contextlib import redirect_stderr, redirect_stdout
from io import BytesIO, StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch, sentinel

from docx import Document

from model import center, team_check


def invoke(*args):
    with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
        code = team_check.main(args)
    if err.getvalue():
        raise AssertionError("stderr must not contain request logs or user data")
    return code, out.getvalue()


def sample(filename):
    return json.loads((team_check.CASES / filename).read_bytes())


def write_cases(folder, *cases):
    for n, case in enumerate(cases):
        (Path(folder) / f"{n:02d}.json").write_text(json.dumps(case), encoding="utf-8")


class TeamCheck(TestCase):
    def test_examples_real_downloads_once_and_no_writer_or_user_store(self):
        with (TemporaryDirectory() as tmp, patch.object(center, "OUT", Path(tmp)),
              patch.object(center, "TEXT_API", sentinel.writer),
              patch.object(center.bailian, "KEY", "never-print-me"),
              patch.object(center.local_writer, "available", return_value=True),
              patch.object(center.local_writer, "write") as local,
              patch.object(center, "ask") as cloud,
              patch.object(center.urllib.request, "urlopen") as remote,
              patch.object(center.webbrowser, "open") as browser,
              patch.object(team_check, "request", wraps=team_check.request) as http):
            code, output = invoke("--full", "--json")
            self.assertEqual(code, 0, output)
            report = json.loads(output)
            self.assertTrue(report["ok"])
            rows = {r["id"]: r for r in report["results"]}
            self.assertEqual(rows["darkroom-preview"]["state"], "ready")
            self.assertEqual(rows["pending-answer"]["state"], "needs_answer")
            self.assertEqual(rows["stale-answer"]["http"], 422)
            self.assertEqual(rows["missing-confirmation"]["http"], 422)
            self.assertEqual(rows["export"]["state"], "exported")
            self.assertIn("lite", rows["export"]["downloads"])
            calls = [c.args for c in http.call_args_list]
            self.assertEqual(sum(c[1] == "/editor/export" for c in calls), 1)
            ref = next(c[2]["stylePack"] for c in calls if c[1] == "/editor/export")
            self.assertEqual(ref["id"], "darkroom")
            self.assertRegex(ref["revision"], "^[0-9a-f]{64}$")
            self.assertEqual({c[1].split("/")[-1] for c in calls if c[1].startswith("/out/")},
                             set(rows["export"]["downloads"]))
            for fn in (local, cloud, remote, browser):
                fn.assert_not_called()
            self.assertIs(center.TEXT_API, sentinel.writer)
            self.assertEqual(center.bailian.KEY, "never-print-me")
            self.assertEqual(center.OUT, Path(tmp))
            self.assertFalse(list(center.OUT.iterdir()))
            for private in ("never-print-me", "松影楼", "远星摄影社", "搬运展架", ref["revision"]):
                self.assertNotIn(private, output)

    def test_mismatches_are_specific_and_no_raw_material_is_logged(self):
        base = sample("07-rules.json")
        base["input"]["facts"]["place"] = "never-print-private-text"
        changes = dict(http=422, state="needs_answer", fields={"answered": False},
                       contains=["never-print-this-expectation"], excludes=["到场登记"])
        cases = [dict(base, id=key, expect={**base["expect"], key: value})
                 for key, value in changes.items()]
        bad = sample("06-stale.json")
        bad["expect"]["errorContains"] = "never-print-this-error"
        with TemporaryDirectory() as tmp:
            write_cases(tmp, *cases, bad)
            code, output = invoke("--cases", tmp, "--json")
        self.assertEqual(code, 1)
        self.assertNotIn("never-print", output)
        report = json.loads(output)
        self.assertEqual(report["passed"], 0)
        self.assertEqual([r["failed"] for r in report["results"]], [*changes, "errorContains"])

    def test_negative_assertion_covers_all_publishable_text(self):
        for name in ("title","summary","body","poster"):
            result={"copy":{"body":"室内练习。",name:"工作群内部资料"}}
            with self.subTest(name=name),self.assertRaises(team_check.Failure):
                team_check.verify({},(200,json.dumps(result)),{"http":200,"excludes":["内部资料"]})
        result={"copy":{"body":"室内练习。"},"facts":{"detail":"工作群内部资料"}}
        team_check.verify({},(200,json.dumps(result)),{"http":200,"excludes":["内部资料"]})

    def test_no_arbitrary_targets_files_providers_or_duplicates(self):
        base = sample("04-selected.json")
        invalid = [dict(base, id=k, input={**base["input"], k: "secret"})
                   for k in ("url", "file", "path", "ai", "paint", "endpoint", "model", "key")]
        invalid.append(dict(base, id="external", action="https://secret.invalid/"))
        with TemporaryDirectory() as tmp, patch.object(team_check, "request", wraps=team_check.request) as http:
            write_cases(tmp, *invalid, base, base)
            (Path(tmp) / "secret.json").write_text('{"id":"secret","id":"duplicate"}', encoding="utf-8")
            code, output = invoke("--cases", tmp)
            self.assertEqual(code, 1)
            self.assertNotIn("secret", output)
            self.assertIn("PASS select-event", output)
            self.assertEqual([c.args[1] for c in http.call_args_list], ["/extract"])

    def test_empty_and_no_ready_cannot_silently_pass_full(self):
        with TemporaryDirectory() as tmp:
            self.assertEqual(invoke("--cases", tmp)[0], 1)
            write_cases(tmp, sample("03-split.json"))
            code, out = invoke("--cases", tmp, "--json", "--full")
            self.assertEqual(code, 1)
            self.assertEqual(json.loads(out)["results"][-1]["failed"], "ready")

    def test_word_only_and_damaged_download(self):
        stream = BytesIO()
        doc = Document()
        doc.add_paragraph("虚构稿件")
        doc.save(stream)
        result = dict(schema="sqtp.editor.v1", state="exported", id="f" * 32,
                      copy={"body": "虚构稿件"}, available=["word"])
        for raw, ok in ((stream.getvalue(), True), (b"broken", False)):
            rows = []
            replies = [(200, json.dumps(result).encode()), (200, raw)]
            with (patch.object(team_check, "request", side_effect=replies) as http,
                  team_check.record(rows, "export", "export") as row):
                team_check.export(None, row, {}, result)
            self.assertEqual(row["ok"], ok)
            self.assertEqual(http.call_args.args[1], f"/out/{result['id']}/word")
            if ok:
                self.assertEqual(row["downloads"], ["word"])
                self.assertEqual(row["skipped"], ["styled"])

    def test_cli_rejects_destination_and_never_echoes_it(self):
        with redirect_stderr(StringIO()) as errors, self.assertRaises(SystemExit) as exc:
            team_check.main(["--url", "https://secret.invalid/"])
        self.assertEqual(exc.exception.code, 2)
        self.assertNotIn("secret", errors.getvalue())
