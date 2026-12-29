"""Two-sentence drills. The input is a small set of fictional, local TSVs."""
import argparse
import csv
from collections import Counter
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from model import lead


def tsv(filename, width):
    with (HERE / filename).open(encoding="utf8", newline="") as handle:
        for i, row in enumerate(csv.reader(handle, delimiter="\t", quoting=csv.QUOTE_NONE), 1):
            if not row or row[0].startswith("#"):
                continue
            if len(row) != width or any(not value.strip() for value in row):
                raise ValueError(f"{filename} 第 {i} 行缺字段")
            yield row


def pairs():
    # The previous quote and its answer are deliberately excluded from the assignment.
    alternatives = list(tsv("两面开场.tsv", 4))
    replacements = {name: rest for name, *rest in alternatives}
    if len(alternatives) != len(replacements):
        raise ValueError("重复的传纸练习名")
    for split, name, _, first, last, *_ in tsv("传纸邀请.tsv", 9):
        n, opening, turn = replacements.pop(name)
        yield split, name, n, "－", first, last, opening, turn
    if replacements:
        raise ValueError("开场练习没有对应素材")
    for split, name, hook, first, last, opening, turn, *_ in tsv("动手邀请.tsv", 9):
        yield split, name, "－", hook, first, last, opening, turn
    yield from tsv("开场补充.tsv", 8)


def exercises(*, one=False):
    singles = dict(tsv("一句开场.tsv", 2)) if one else {}
    for split, name, n, hook, first, last, opening, turn in pairs():
        count = n if n != "－" else ""
        data = dict(kind="paper" if count else "craft", hook="" if count else hook, first=first, last=last)
        if not (split in {"train", "test", "valid"} and len(opening) <= 32 and len(turn) <= 36
                and opening.endswith(("。", "？")) and turn.endswith(("。", "？"))
                and (opening + turn).count("？") <= 1):
            raise ValueError("分组、标点或手机长度不合适 " + name)
        if count and count + "位同桌" not in turn:
            raise ValueError("图后必须有原题的留言人数 " + name)
        if one:
            first_line = singles.pop(name)
            if not 4 <= len(first_line) <= 30 or not first_line.endswith(("。", "？")):
                raise ValueError("手机句长或标点不合适 " + name)
            prompt = lead.one_prompt(data, count)
            answer = dict(opening=first_line)
        else:
            prompt = lead.prompt(data, count)
            answer = dict(opening=opening, turn=turn)
        yield split, dict(name=name, prompt=prompt,
                          answer=json.dumps(answer, ensure_ascii=False, separators=(",", ":")))
    if singles:
        raise ValueError("存在无对应素材的开场白")


def build(out, *, one=False):
    rows = list(exercises(one=one))
    for key in ("name", "prompt", "answer"):
        if len({r[key] for _, r in rows}) != len(rows):
            raise ValueError("导语练习的题名、提示和答案均需去重")
    sizes = Counter(s for s, _ in rows)
    if set(sizes) != {"train", "valid", "test"}:
        raise ValueError("缺少独立分组")
    out.mkdir(parents=True, exist_ok=False)
    for group in sizes:
        with (out / (group + ".jsonl")).open("x", encoding="utf8") as f:
            for split, item in rows:
                if split == group:
                    print(json.dumps(item, ensure_ascii=False), file=f)
    return dict(sizes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--one", action="store_true", help="保留下句，只练习第一句")
    args = parser.parse_args()
    print(build(args.out, one=args.one))
