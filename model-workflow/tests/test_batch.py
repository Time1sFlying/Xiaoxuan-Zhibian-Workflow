import tempfile
import unittest
from pathlib import Path

from model.collect import public_wx
from model.corpus import corpus, dump, read
from model.demo import SAMPLE
from model.reading import export
from model.review import check
from model.studio import package, request


class Batch(unittest.TestCase):
    @staticmethod
    def data(n):
        return dict(
            title="测试" + str(n),
            body=chr(0x4E00 + n) * 130,
            date="2025-09-01",
            id=str(n),
            account="某组织",
            url="",
        )

    def test_other_kept_apart(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            dump(p / "main" / "1.json", self.data(1))
            dump(
                p / "other" / "2.json",
                {**self.data(2), "wechat_url": "https://mp.weixin.qq.com/s/abcdefghijklm"},
            )
            dump(
                p / "other" / "3.json",
                {**self.data(1), "wechat_url": "https://mp.weixin.qq.com/s/zyxwvutsrqpon"},
            )
            result = corpus(p / "main", p / "lib", "某组织", other=p / "other")
            self.assertEqual(
                (
                    result["sources"]["primary"],
                    result["sources"]["comparison"],
                    result["sources"]["duplicates_or_short"],
                ),
                (1, 1, 1),
            )
            self.assertEqual(export(p / "lib", p / "reader"), (2, 1))
            self.assertIn("主样本", (p / "reader" / "001.md").read_text())
            self.assertIn("独立对照", (p / "reader" / "002.md").read_text())
            with self.assertRaises(FileExistsError):
                export(p / "lib", p / "reader")

    def test_no_mixed_biz(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            for n in (1, 2):
                dump(
                    p / "raw" / f"{n}.json",
                    {
                        **self.data(n),
                        "url": f"https://mp.weixin.qq.com/s?__biz=ID{n}&mid=123&idx=1&sn=abc",
                    },
                )
            with self.assertRaisesRegex(ValueError, "多个公众号"):
                corpus(p / "raw", p / "lib", "某组织")

    def test_shape_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "完整正文"):
                export(SAMPLE / "reference", Path(tmp) / "out")

    def test_no_session(self):
        self.assertEqual(
            public_wx("http://mp.weixin.qq.com/s/abcDEFG012345?sessionid=A&from=B#u"),
            "https://mp.weixin.qq.com/s/abcDEFG012345",
        )

    def test_stale_ref(self):
        f = read(SAMPLE / "preview.json")
        answer = read(SAMPLE / "preview.answer.json")
        req = request(f, SAMPLE / "reference")
        req["input"]["references"] = []
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "参考样本有变更"):
                package(f, answer, req, Path(tmp) / "out", SAMPLE / "reference")

    def test_scrambled_poster(self):
        f = read(SAMPLE / "preview.json")
        c = read(SAMPLE / "preview.answer.json")
        c["poster"] = c["poster"].replace("\n", " ")
        self.assertTrue(check(f, c)["errors"])
