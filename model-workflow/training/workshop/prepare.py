"""Build local SFT examples only from the fictional exercise files in this folder."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from model import guidance, publication, workshop_copy


def exercises():
    seen = set()
    for path in (HERE / "纸页.tsv", HERE / "活动.tsv"):
        paper = path.stem == "纸页"
        with path.open(encoding="utf8") as f:
            for row in csv.reader(f, delimiter="\t"):
                split, name, *fields = row
                if split not in ("train", "valid", "test") or name in seen:
                    raise ValueError("检查练习编号和数据划分")
                seen.add(name)
                if paper:
                    front, back, *lines = fields
                    data = dict(正面=front, 另排的动作="同桌传阅，贴贴纸，写留言，纸传回本人。", 背面=back)
                    purpose = "先交代时间和作品由谁传阅。按创作、传阅和翻面的次序讲。"
                    keys = workshop_copy.PAPER
                else:
                    intro, step, finish, *lines = fields
                    data = dict(起点=intro, 另排的动作=[step, finish])
                    purpose = "告诉同学能做什么、能否到场，再放完整参与办法。"
                    keys = workshop_copy.CRAFT
                if len(lines) != len(keys) or any(not s.endswith(("。", "？", "！")) for s in lines):
                    raise ValueError("练习段落不完整：" + name)
                if "".join(lines).count("？") > 1:
                    raise ValueError("练习出现连问：" + name)
                # Vary typography independently of wording. Nothing from actual projects is read.
                i = len(seen)
                guide = publication.guidance(("letter","feature","guide")[i%3], ("club","yunfeng","lantian")[i//3%3])
                prompt = "\n".join((guidance.directions("copy"), purpose, guide, workshop_copy.prompt(data)))
                answer = json.dumps(dict(zip(keys, lines)), ensure_ascii=False, separators=(",", ":"))
                yield split, name, prompt, answer


def frame_exercises():
    """Reuse only the three reader-facing lines. Keep every original split."""
    samples = []
    for split, name, prompt, answer in exercises():
        material = json.loads(prompt.splitlines()[-1])
        if "正面" in material:
            notes = dict(起点=material["正面"], 变化="同桌在纸上贴贴纸、留几句话", 落点=material["背面"])
        else:
            first, last = material["另排的动作"]
            notes = dict(起点=material["起点"], 变化=first, 落点=last)
        text = json.loads(answer)
        samples.append((split, name, notes, [text[k] for k in workshop_copy.CRAFT]))
    with (HERE/"三句话.tsv").open(encoding="utf8") as f:
        for split, name, first, change, last, opening, turn, ending in csv.reader(f, delimiter="\t"):
            samples.append((split, name, dict(起点=first, 变化=change, 落点=last), [opening, turn, ending]))
    for i, (split, name, points, lines) in enumerate(samples):
        if any(not s.endswith(("。", "？")) for s in lines) or "".join(lines).count("？") > 1:
            raise ValueError("请核对三句话练习：" + name)
        guide = publication.guidance(("letter","feature","guide")[i%3], ("club","yunfeng","lantian")[i//3%3])
        action = ("先交代时间和作品由谁传阅。按创作、传阅和翻面的次序讲。" if "同桌在纸上" in points["变化"] else
                  "告诉同学能做什么、能否到场，再放完整参与办法。")
        msg = "\n".join((guidance.directions("copy"), action, guide, workshop_copy.frame_prompt(points, training_v2=True)))
        answer = json.dumps(dict(zip(workshop_copy.CRAFT, lines)), ensure_ascii=False, separators=(",", ":"))
        yield split, name, msg, answer


def prepare(out, *, frames=False):
    out = Path(out)
    data = {"train": [], "valid": [], "test": []}
    for split, name, prompt, answer in (frame_exercises() if frames else exercises()):
        data[split].append(dict(name=name, prompt=prompt, answer=answer))
    out.mkdir(parents=True, exist_ok=False)
    for split, rows in data.items():
        raw = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows).encode()
        (out / (split + ".jsonl")).write_bytes(raw)
        print(split, len(rows), hashlib.sha256(raw).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out")
    parser.add_argument("--frames", action="store_true", help="只练开头、转折和收尾")
    args = parser.parse_args()
    prepare(args.out, frames=args.frames)
