"""Compare actual offline Word exports in a single local review book.

Run with python -m training.writing.edition_book selection.json book.html
With --replay, render each saved job locally in a disposable directory.
Paths are relative to the selection. Only selected text, images and editable
Word files are included. No raw plans, answer IDs, credentials or source paths.
"""
import argparse
from base64 import b64decode, b64encode
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from zipfile import ZipFile

from docx import Document
from docx.oxml.ns import qn

from model import scene_art, word_preview, xiumi


def _json(path):
    return path.read_text(encoding="utf-8")


def _read(path):
    return json.loads(_json(path))


def _payload(source, name):
    item = re.search(r'<script id="' + name + r'"[^>]*>([^<]+)</script>', source)
    if not item:
        raise ValueError("预览缺少排版稿或配套的轻量稿")
    return item[1]


def recover(lite, entry):
    """Decode the reader's lossless media ranges, matching File.slice()."""
    parts = []
    for part in entry["parts"]:
        if isinstance(part, str):
            parts.append(b64decode(part, validate=True))
        elif (isinstance(part, list) and len(part) == 2 and all(type(i) is int for i in part)
              and 0 <= part[0] < part[1] <= len(lite)):
            parts.append(lite[part[0]:part[1]])
        else:
            raise ValueError("图片引用范围有误")
    body = b"".join(parts)
    if len(body) > word_preview.MAX_COMPANION_BYTES:
        raise ValueError("版式文件过大")
    with ZipFile(BytesIO(body)) as package:
        if "word/document.xml" not in package.namelist() or package.testzip():
            raise ValueError("排版稿已损坏")
    return body


def _picture(data, index=None):
    doc = Document(BytesIO(data))
    for n, p in enumerate(doc.paragraphs):
        pictures = p._p.xpath(".//wp:docPr")
        if not pictures or (index is not None and index != n):
            continue
        if index is None and not pictures[0].get("descr", "").startswith(xiumi.LABEL):
            continue
        part = doc.part.related_parts[p._p.xpath(".//a:blip")[0].get(qn("r:embed"))]
        if part.content_type in ("image/png", "image/jpeg"):
            return "data:" + part.content_type + ";base64," + b64encode(part.blob).decode("ascii")
    return ""


def _version(root, kind, master, thumbs):
    project = _read(root / "project.json")
    if project["facts"] != master["facts"] or project["copy"] != master["copy"]:
        raise ValueError("同一活动需要用同一份已核对资料和文案切换配图。")
    actual = project.get("artStyle", "graphic")
    if actual != kind:
        raise ValueError("主图与记录的画风不符")
    edition = project["xiumi"]
    proof = _json(root / "Word导入预览.html")
    lite = (root / word_preview.LIGHT_WORD).read_bytes()
    if lite != b64decode(_payload(proof, "litePayload"), validate=True):
        raise ValueError("轻量稿已经改变，请重新导出。")
    blocks = [b for b in _read(root / "版式.json")["blocks"] if b.get("reading") != "metadata"]
    photo = next((n for n,b in enumerate(blocks) if b.get("asset") == "hero"), -1)
    styles = {}
    for spec in json.loads(_payload(proof, "stylePayload")):
        raw = recover(lite, spec)
        key = spec["key"]
        if key not in xiumi.NAMES or key in styles:
            raise ValueError("排版款式不明或重复")
        if key == edition["style"] and raw != (root / xiumi.OUTPUT).read_bytes():
            raise ValueError("预览里的推荐款与实际 Word 不同")
        if key not in thumbs:
            thumbs[key] = _picture(raw)
        styles[key] = dict(parts=spec["parts"], sha=sha256(raw).hexdigest(), name=xiumi.NAMES[key])
    if not styles or edition["style"] not in styles:
        raise ValueError("没有读到推荐款")
    return dict(medium=scene_art.MEDIA.get(kind,"图形底纹"), thumb=_picture(lite,photo),
                lite=b64encode(lite).decode("ascii"), sha=sha256(lite).hexdigest(),
                styles=styles, recommended=edition["style"], reason=edition["reason"])


def _link(value):
    if not value:
        return ""
    if not isinstance(value,str) or not urlsplit(value).netloc or urlsplit(value).scheme != "https":
        raise ValueError("资料来源需为 HTTPS 网页")
    return value


def public_proposal(row):
    """Only an explicitly reviewed excerpt may accompany a trial.

    Never infer sharing consent from a local answers job. Private tasks, raw
    replies, rejected fields and source documents stay out by default.
    """
    if "proposal" not in row:
        return None
    data = row["proposal"]
    keys = {"title", "summary", "body", "poster", "note"}
    if (not isinstance(data, dict) or set(data) - keys or not data.get("title")
            or not all(isinstance(s, str) and len(s) <= 5000 for s in data.values())):
        raise ValueError("对照用的首稿只接受已核对的标题、摘要、正文、海报短句和说明。")
    return data


def item(base, row, *, baseline=None):
    chosen = row["default"]
    if chosen not in row["folders"]:
        raise ValueError("需要指定默认展示的画风")
    root = base / row["folders"][chosen]
    master = _read(root / "project.json")
    copy = master["copy"]
    thumbs = {}
    versions = {look:_version(base / path, look, master, thumbs) for look,path in row["folders"].items()}
    headings = {key:dict(name=xiumi.NAMES[key], image=image) for key,image in thumbs.items()}
    if baseline is None:
        baseline = _read(base / row["rules"])["copy"] if row.get("rules") else {}
    options = {}
    if proposed := public_proposal(row):
        options["proposal"] = proposed
        banner = copy.get("poster", "").splitlines()
        options["posterLine"] = banner[1] if len(banner) == 5 else ""
    return dict(name=row["name"], school=row["school"], kind=row["kind"], source=_link(row.get("url")),
                title=copy["title"], summary=copy["summary"], author=master["facts"]["account"], tip=row["tip"],
                note=row["note"], baseline=baseline.get("body",""), original=copy["body"],
                baseTitle=baseline.get("title",""), default=chosen, versions=versions, headings=headings, **options)


def _job(base, name):
    relative = Path(name)
    path = (base / relative).resolve()
    if (relative.is_absolute() or ".." in relative.parts or not path.is_relative_to(base.resolve())
            or path.suffix.lower() != ".json" or not path.is_file()):
        raise ValueError("请使用清单所在目录内的试写任务 JSON")
    return _read(path)


def compare_length(previous, current, facts):
    """Accept only insertions into the exact same article, preserving the order."""
    if any(previous.get(k)!=current.get(k) for k in ("title","summary","poster","title_options")):
        raise ValueError("长短对照需使用相同的标题、摘要和海报文案")
    def rows(text):
        return [s.strip() for s in text.splitlines() if s.strip()]
    original=rows(previous["body"])
    revised=rows(current["body"])
    cursor=0
    additions=[]
    for s in revised:
        if cursor<len(original) and s==original[cursor]:
            cursor+=1
        elif s not in original and s not in additions and not s.startswith(("#","*","-",">")):
            additions.append(s)
        else:
            raise ValueError("原稿段落有变动或重复，请先核对原稿")
    if cursor!=len(original):
        raise ValueError("展开稿遗漏了原段落")
    def count(parts):
        return sum(len(s.replace("**","")) for s in parts
                   if not s.startswith(("##","**")) and s!=facts["name"])
    return dict(before=count(original),after=count(revised),additions=additions)


def replay_item(base, row):
    """Render the same approved job once, varying only its local scene art."""
    from model import center, editor

    job = _job(base,row["job"])
    if "shortJob" in row and "proposal" in row:
        raise ValueError("一次只对照原短稿或写手建议")
    with TemporaryDirectory(prefix="campus-review-") as directory:
        store = Path(directory)
        draft = editor.run(job, export_store=store)
        if not draft.get("xiumi"):
            raise ValueError("该稿没有排版版本，请检查投稿格式、题签或框线")
        first = draft.get("artStyle", "graphic")
        variants = draft.get("artVariants", {})
        choices = [key for key in ("photo", "anime", "illustration") if key in variants]
        if first not in choices:
            choices.append(first)
        chosen = row.get("default") or scene_art.preferred(variants.get("illustration"), job["facts"]["mode"])
        if chosen not in choices:
            if row.get("default"):
                raise ValueError("所选默认画风与本次主图不匹配")
            chosen = first
        folders = {}
        for medium in choices:
            version = draft if medium == first else center.reflow(
                dict(id=draft["id"], artStyle=medium, articleOnly=True), store=store)
            folders[medium] = version["id"]
        baseline = {}
        if draft["source"] == "answers" and job.get("lineStrategy") != "focus":
            baseline = editor.run(dict(job, source="rules", answers=[]))["copy"]
        result=item(store, dict(row, folders=folders, default=chosen), baseline=baseline)
        if "shortJob" in row:
            old=_job(base,row["shortJob"])
            if any(old.get(k)!=job.get(k) for k in ("facts","reader","layout","theme","artStyle","decoration","voice","style")):
                raise ValueError("请使用资料、画风和版式都相同的短稿任务")
            before=editor.run(old)["copy"]
            result["length"]=compare_length(before,draft["copy"],job["facts"])
            result["proposal"]=dict(title=before["title"],body=before["body"])
        return result


def build(selection, dest, *, replay=False):
    selection, dest = Path(selection), Path(dest)
    rows = _read(selection)
    if not isinstance(rows, list) or not 1 <= len(rows) <= 16 or dest.suffix.lower() != ".html":
        raise ValueError("请选 1–16 个活动，输出为 .html")
    collect = replay_item if replay else item
    items = []
    for number, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise ValueError(f"请检查清单第 {number} 项")
        try:
            items.append(collect(selection.parent, row))
        except (KeyError, TypeError, ValueError, OSError) as exc:
            raise ValueError(f"清单第 {number} 项　{exc}") from exc
    page = _json(Path(__file__).with_suffix(".html"))
    # The only executable reader comes from this checkout. Data from a
    # project stays in a JSON block and is displayed exclusively as text.
    data = json.dumps(dict(items=items, reader=word_preview.blank_page()),ensure_ascii=False,
                      separators=(",",":")).replace("<",r"\u003c")
    if page.count("{{BOOK}}") != 1 or page.count("{{COMPARE_ART}}") != 1:
        raise ValueError("试读模板不完整")
    if dest.resolve() in (Path(__file__).with_suffix(".html").resolve(), word_preview.TEMPLATE.resolve()):
        raise ValueError("请不要覆盖预览模板")
    page = page.replace("{{COMPARE_ART}}", _json(Path(word_preview.__file__).with_name("art_compare.js")))
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(page.replace("{{BOOK}}",data),encoding="utf-8")
    return sum(len(v["styles"]) for row in items for v in row["versions"].values())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description="把同一稿的多幅配图和多款排版装进一个离线试读页")
    cli.add_argument("selection",type=Path)
    cli.add_argument("dest",type=Path)
    cli.add_argument("--replay", action="store_true", help="从已核对的本地任务重建，自动销毁中间文件")
    args = cli.parse_args()
    try:
        total = build(args.selection, args.dest, replay=args.replay)
    except (OSError, ValueError) as exc:
        cli.error(str(exc))
    print(total, "个排版版本，另附各自的轻量稿。")
