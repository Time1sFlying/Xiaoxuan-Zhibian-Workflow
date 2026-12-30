"""Replay the bundled examples without calling any AI service."""
from pathlib import Path
import json
import sys

here = Path(__file__).resolve().parent
root = Path(sys.argv[1]).resolve() if len(sys.argv)>1 else here.parent.parent / "model-workflow"
if not (root / "themes/v3.json").is_file():
    raise SystemExit("请指定模板分支的 model-workflow 目录")
sys.path.insert(0, str(root))
from model import center

for key in ("radar", "folio", "pulse"):
    data = json.loads((here / "cases" / key / "input.json").read_text(encoding="utf8"))
    result = center.create(dict(theme=key, facts=data["facts"], copy=data["copy"],
                                credits=data["credits"], ai=False, paint=False))
    print(key, center.OUT / result["id"], result["available"], result["warnings"])
