"""Build balanced, fictional campus opening exercises. No account or user drafts."""
import argparse
import json
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from model import reader_line


def rows(path=HERE/"社团开场.tsv"):
    seen = [set(), set(), set()]
    for n, line in enumerate(path.read_text(encoding="utf8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        split, name, aim, fact, lead = line.split("\t")
        if split not in ("train", "valid", "test") or aim not in reader_line.AIMS:
            raise ValueError(f"第 {n} 条分组或意图无效")
        for checked, value in zip(seen, [name, fact, lead]):
            if not value.strip() or value in checked:
                raise ValueError(f"第 {n} 条是空白或重复内容")
            checked.add(value)
        prompt = reader_line.brief(fact, aim)
        answer = {"lead":lead}
        reader_line.read(answer, fact, aim)
        yield split, dict(name=name, aim=aim, source=fact, prompt=prompt,
                          answer=json.dumps(answer, ensure_ascii=False,separators=(",",":")))


def build(out):
    data = list(rows())
    groups = Counter((s, x["aim"]) for s,x in data)
    if any(len({groups[s,k] for k in reader_line.AIMS}) != 1 or
           min(groups[s,k] for k in reader_line.AIMS) == 0 for s in ("train","valid","test")):
        raise ValueError("每个分组需包含三种写法，且各占三分之一")
    out.mkdir(exist_ok=False, parents=True)
    for split in ("train","valid","test"):
        with (out/(split+".jsonl")).open("x",encoding="utf8") as f:
            for k,x in data:
                if k == split:
                    print(json.dumps(x,ensure_ascii=False),file=f)
    return dict(Counter(k for k,_ in data))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    print(build(p.parse_args().out))
