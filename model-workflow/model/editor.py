"""Step through the real writing prompts without sending, rendering or installing a model."""
import argparse
import json
from pathlib import Path
import tempfile

from . import studio, text_api

VERSION = "sqtp.editor.v1"
OPTIONS = {"facts", "theme", "layout", "reader", "style", "voice", "decoration",
           "lineStrategy", "readerQuestion", "answers", "source", "artStyle", "stylePack"}
MAX_CALLS = 5  # one draft, two layout decisions, one repair and one optional question


def prepare(job):
    if not isinstance(job, dict) or set(job) - OPTIONS:
        raise ValueError("文字试读只接受活动资料、写作与排版选项、source 和 answers。")
    facts = job.get("facts")
    if not isinstance(facts, dict) or facts.get("confirmed") is not True:
        raise ValueError("请先核实 facts，确认后将 confirmed 设为 true。")
    if facts.get("mode") not in ("预告", "回顾", "通知"):
        raise ValueError("facts.mode 请选择预告、回顾或通知。")
    for name in ("name", "account", "date", "place", "detail", "signup", "audience", "deadline", "relatedClub"):
        if not isinstance(facts.get(name, ""), str):
            raise ValueError(f"facts.{name} 须为文本。")
    if not all(isinstance(job.get(k, ""), str) for k in ("theme", "layout", "style", "decoration", "lineStrategy", "artStyle")):
        raise ValueError("版式与写作选项应为文本。")
    for flag in ("demo", "credit_check", "past_event"):
        if type(facts.get(flag, False)) is not bool:
            raise ValueError(f"facts.{flag} 须为布尔值。")
    if type(job.get("readerQuestion", False)) is not bool:
        raise ValueError("readerQuestion 须为布尔值。")
    source = job.get("source", "answers")
    answers = job.get("answers", [])
    if source not in ("rules", "answers") or not isinstance(answers, list) or len(answers) > MAX_CALLS:
        raise ValueError("source 请选择 rules 或 answers，answers 最多五项。")
    if source == "rules" and (answers or job.get("lineStrategy") == "focus"):
        raise ValueError("本地资料稿不使用答卷，也不启用模型起题。")
    checked = []
    for a in answers:
        if (not isinstance(a, dict) or set(a) != {"id", "reply"} or not isinstance(a["id"], str)
                or not isinstance(a["reply"], (dict, str))):
            raise ValueError("每项答卷只含任务 id 和 JSON 对象 reply。")
        reply = a["reply"]
        checked.append(dict(id=a["id"], reply=text_api.decode(reply) if isinstance(reply, str) else reply))
    data = {k: v for k, v in job.items() if k not in ("source", "answers")}
    if "stylePack" not in data:
        data.setdefault("layout", "mobile")
    data.setdefault("lineStrategy", "campus" if "stylePack" in data else "scene")
    data.update(guided=True, ai=False, localWriter=False, paint=False)
    return data, checked, source


class Answers:
    """A pure callback. Never send a request while looking up an answer."""
    def __init__(self, data, answers):
        self.prefix = studio.checksum([VERSION, data])
        self.answers = answers
        self.index = 0
        self.pending = None
        self.stale = False

    def __call__(self, prompt):
        task = studio.checksum([self.prefix, self.index, prompt])
        if self.index == len(self.answers):
            if self.pending is None:
                self.pending = {"id": task, "prompt": prompt, "number": self.index + 1}
            # The normal editor catches unavailable providers. The caller handles
            # the recorded pending request instead of displaying the temporary fallback.
            raise ValueError("待写作答卷")
        answer = self.answers[self.index]
        if answer["id"] != task:
            self.stale = True
            raise ValueError("答卷与本次写作任务不一致。")
        self.index += 1
        self.prefix = studio.checksum([task, answer["reply"]])
        return answer["reply"]

    def validate(self):
        if self.stale or self.index != len(self.answers):
            raise ValueError("答卷已过期、顺序不符或有多余答卷。请保留未变化的前几轮，重新取题。")


def run(job, *, create=None, export_store=None):
    """No network. No persistent state until an explicitly requested, complete export."""
    if create is None:
        from .center import create
    data, answers, source = prepare(job)
    with tempfile.TemporaryDirectory() as tmp:
        script = Answers(data, answers) if source == "answers" else None
        draft = create(data, model_write=script, store=Path(tmp), text_only=True, replay=True)
    base = dict(schema=VERSION, source=source, answered=len(answers))
    if "stylePack" in data and export_store is None:
        base["stylePack"] = data["stylePack"]
    if script:
        script.validate()
        if script.pending:
            if export_store is not None:
                raise ValueError("仍有任务未答，请先完成文字试读。未生成文件。")
            return dict(base, state="needs_answer", task=script.pending)
    if export_store is None:
        return dict(base, state="check" if draft["errors"] else "ready", **draft)
    if draft["errors"]:
        raise ValueError("请先核对文字试读中的错误。未生成文件。")
    # Render in isolation. A local reference or the date can change between passes.
    # Do not publish a different version into the user's project list.
    root = Path(export_store)
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        script = Answers(data, answers) if source == "answers" else None
        result = create(data, model_write=script, store=Path(tmp), replay=True)
        if script:
            script.validate()
        if (script and script.pending) or result["copy"] != draft["copy"]:
            raise ValueError("导出时材料或答卷发生变化，请重新试读。")
        (Path(tmp) / result["id"]).rename(root / result["id"])
    return dict(base, state="exported", **result)


def main():
    parser = argparse.ArgumentParser(description="只用本地规则或已有答卷试读，默认不生成 Word 与图片。")
    parser.add_argument("job", type=Path, help="包含 facts 和可选 answers 的 JSON 文件")
    parser.add_argument("--out", type=Path, help="主动导出到此试稿库下的新编号目录")
    args = parser.parse_args()
    try:
        result = run(text_api.loads(args.job.read_text(encoding="utf-8-sig")), export_store=args.out)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
