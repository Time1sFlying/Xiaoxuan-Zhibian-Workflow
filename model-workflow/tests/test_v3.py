import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from model import center, visual


class PresetTest(unittest.TestCase):
    def test_three_presets_and_reflow(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(center, "OUT", Path(tmp)), \
                patch.object(center, "ask", side_effect=AssertionError), \
                patch.object(center.painting, "generate", side_effect=AssertionError):
            original = None
            for key in ("radar", "folio", "pulse"):
                self.assertTrue((visual.THEME_DIR / (key + ".png")).is_file())
                if original is None:
                    facts = dict(confirmed=True, account="实验室", mode="预告", name="机器人开放日",
                                 date="4月18日", place="工学楼", detail="观看小车绕行。", signup="现场登记")
                    result = original = center.create(dict(theme=key, facts=facts))
                else:
                    result = center.reflow(dict(id=original["id"], theme=key))
                self.assertEqual(result["copy"], original["copy"])
                self.assertEqual(result["palette"], visual.PRESETS[key])
                folder = Path(tmp) / result["id"]
                poster = (folder / "海报与封面/海报.svg").read_text(encoding="utf8")
                self.assertIn("机器人开放日", poster)
                self.assertIn({"radar":'y="0" width="1200"', "folio":'x="70" y="495"',
                               "pulse":'y="535"'}[key], poster)
                self.assertTrue((folder / "图文预览.html").is_file())
