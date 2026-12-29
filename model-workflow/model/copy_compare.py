"""A portable, offline reading comparison. Keep feedback separate from training."""
import argparse
import json
import os
import re
from pathlib import Path
from urllib.parse import quote

from . import editorial, studio

TEMPLATE = Path(__file__).with_suffix(".html")
SCHEMA = "sqtp.reading.v1"
MARKS = ("开场", "正文", "信息")
FILES = {"phone": "手机试读.html", "word": "秀米带图稿.docx"}
NOTICES = (editorial.ARCHIVE, "活动试排，请勿发布。", "虚构活动试排，请勿发布。")


def link(path, target):
    try:
        return quote(Path(os.path.relpath(path, target.parent)).as_posix(), safe="/.")
    except ValueError:  # Different Windows drives, still usable as a text comparison.
        return ""


def read_entry(folder, label, target, blind):
    """Read only exported copy. Project files may include unpublished logistics."""
    folder = Path(folder).resolve()
    draft = studio.read(folder / "稿件.json")
    digest = studio.checksum(draft)
    audit_file = folder / "审核.json"
    if audit_file.is_file():
        report = studio.read(audit_file)
        if report.get("errors") or report.get("response_hash") != digest:
            raise ValueError("稿件与审核记录不一致，或有未解决的错误，请先重新导出")
    rows = [row.strip() for row in draft["body"].splitlines() if row.strip()]
    notices = [s for s in rows if s.strip("* ") in NOTICES]
    rows = [s for s in rows if s not in notices]
    if not rows or len("".join(rows)) > 25000 or not isinstance(draft.get("title"), str):
        raise ValueError("需要带标题的非空成稿，每篇正文不超过 25000 字")
    entry = dict(title=draft["title"], body=rows, id=digest, notices=notices)
    if not blind:
        entry["label"] = label
        for key, name in FILES.items():
            if (folder/name).is_file():
                entry[key] = link(folder/name, target)
    return entry


def pack(entries, title, target, *, blind=False, companion=None):
    if not title.strip() or not 2 <= len(entries) <= 4:
        raise ValueError("请给出活动名和 2 至 4 个版本")
    if len({k for k, _ in entries}) != len(entries) or any(not k.strip() or k == "都想改" for k, _ in entries):
        raise ValueError("请输入不同的版本名")
    rows = [read_entry(p, label, target, blind) for label, p in entries]
    if len({(x["title"], *x["body"]) for x in rows}) != len(rows):
        raise ValueError("有版本标题和正文完全相同，无需重复比较")
    # The same words in different positions and the private/public files share a key.
    group = studio.checksum(sorted(x["id"] for x in rows))
    if blind:
        rows.sort(key=lambda x: x["id"])
    return dict(title=title, rows=rows, blind=blind, schema=SCHEMA, marks=MARKS, group=group,
                blindFile=link(companion, target) if companion and not blind else "")


def render(data):
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    raw = raw.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    return TEMPLATE.read_text(encoding="utf8").replace("{{DATA}}", raw)


def create(entries, title, out, blind_out=None):
    paths = [Path(out).resolve()]
    if blind_out:
        paths.append(Path(blind_out).resolve())
    if any(p.exists() or p.suffix.lower() != ".html" for p in paths) or len(set(paths)) != len(paths):
        raise ValueError("请用不同的新 HTML 文件名，原来的对照页不会覆盖")
    companion = paths[-1] if blind_out else None
    pages = [render(pack(entries, title, path, blind=i == 1, companion=companion))
             for i, path in enumerate(paths)]
    for path, page in zip(paths, pages):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf8") as stream:
            stream.write(page)


def served(root, ids, *, blind=False):
    """Compare distinct drafts of the same event. Only approved export keys leave the studio."""
    if not 2 <= len(ids) <= 4 or len(ids) != len(set(ids)):
        raise ValueError("请选择两到四份不同的文案")
    entries, projects, events = [], [], set()
    for i, uid in enumerate(ids):
        if not re.fullmatch("[0-9a-f]{32}", uid):
            raise ValueError("版本号无效")
        folder = root / uid
        if (folder.is_symlink() or folder.resolve().parent != root.resolve()
                or any((folder/f).is_symlink() or not (folder/f).is_file()
                       for f in ("稿件.json", "审核.json", "project.json"))):
            raise ValueError("请选择本机的完整稿件")
        p = studio.read(folder/"project.json")
        facts = p["facts"]
        event = tuple(facts.get(k, "") for k in ("account", "name", "date", "mode"))
        if (p["id"] != uid or not event[1] or not all(isinstance(s, str) for s in event)
                or p["copy"] != studio.read(folder/"稿件.json")):
            raise ValueError("原稿有变动，请重新导出")
        events.add(event)
        provider = p.get("provider", "")
        label = "当前稿" if i == 0 else f"对照 {i}"
        if isinstance(provider, str) and provider:
            label += " · " + provider[:36]
        entries.append((label, folder))
        projects.append(p)
    if len(events) != 1:
        raise ValueError("仅比较同一活动、稿型和日期的稿件")
    # A blind page is a standalone file. It never includes version labels, provider names or project URLs.
    data = pack(entries, event[1], root/"unused.html", blind=blind)
    if not blind:
        data["blindFile"] = "/reading/blind/" + ",".join(ids)
        for row, uid, project in zip(data["rows"], ids, projects):
            for kind in FILES:
                row.pop(kind, None)
                if kind in project.get("available", []):
                    row[kind] = f"/out/{uid}/{kind}"
    return render(data)


def summarize(entries, files):
    """Count each exported ballot once. No text or identifiers are needed for a tally."""
    group = pack(entries, "组内核对", Path.cwd()/"x.html")
    labels = {x["id"]: x["label"] for x in group["rows"]}
    labels["none"] = "都想改"
    seen = set()
    result = {mark: {name: 0 for name in labels.values()} for mark in MARKS}
    for path in files:
        raw = studio.read(Path(path))
        if (not isinstance(raw, dict) or raw.get("schema") != SCHEMA or raw.get("group") != group["group"]
                or not isinstance(raw.get("ballot"), str) or not raw["ballot"]
                or not isinstance(raw.get("picks"), dict) or not raw["picks"]):
            raise ValueError("反馈文件缺项或不属于本组稿件")
        if raw["ballot"] in seen:
            raise ValueError("同一次试读导出的反馈只能计一次")
        seen.add(raw["ballot"])
        for mark, choice in raw["picks"].items():
            if mark not in result or not isinstance(choice, str) or choice not in labels:
                raise ValueError("反馈包含无效的选项或稿件编号")
            result[mark][labels[choice]] += 1
    return dict(有效表单数=len(seen), 按项计票=result)


def main():
    parser = argparse.ArgumentParser(description="同场多稿离线对照。另存盲读页，收回反馈后按项汇总。")
    parser.add_argument("--entry", nargs=2, action="append", required=True, metavar=("标签", "输出目录"))
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out", type=Path)
    mode.add_argument("--tally", type=Path, nargs="+")
    parser.add_argument("--blind-out", type=Path)
    parser.add_argument("--title", default="同场读稿")
    args = parser.parse_args()
    if args.out:
        create(args.entry, args.title, args.out, args.blind_out)
    else:
        print(json.dumps(summarize(args.entry, args.tally), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
