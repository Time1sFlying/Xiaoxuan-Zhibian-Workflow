"""Optional second pass for long Studio Word articles. No model calls, network or login."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import ZipFile

from docx import Document
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from lxml import etree as ET

from . import word_preview

ROOT = Path(__file__).resolve().parents[1]


def _signature(path):
    """Text interleaved with drawing positions and every embedded image byte."""
    with ZipFile(path) as z:
        root = ET.fromstring(z.read("word/document.xml"), ET.XMLParser(resolve_entities=False, no_network=True))
        text = []
        marks = []
        offset = 0
        for node in root.iter():
            if node.tag == qn("w:t"):
                value = node.text or ""
                offset += len(value)
                text.append(value)
            elif node.tag == qn("a:blip"):
                marks.append((offset, node.get(qn("r:embed"))))
        assets = {k: hashlib.sha256(z.read(k)).hexdigest() for k in z.namelist()
                  if k.startswith("word/media/") or k == "word/_rels/document.xml.rels"}
        return "".join(text), marks, assets


def apply_breaks(p, change):
    """Replace one plain paragraph with the same styled text, in source order."""
    text, pieces = change["original"], change["pieces"]
    if (not pieces or not text or p.text != text or "\n" in text or "\t" in text
            or "".join(pieces).replace("\n","") != text or any(not s.strip() for s in pieces)
            or any(not s.endswith(("。","！","？")) for s in pieces[:-1])):
        return False
    if (any(n.tag not in (qn("w:pPr"),qn("w:r")) for n in p._p)
            or any(n.tag not in (qn("w:rPr"),qn("w:t")) for r in p.runs for n in r._r)
            or p._p.xpath(".//w:numPr | .//w:sectPr")):
        return False
    a = 0
    for piece in pieces:
        b = a + len(piece.replace("\n",""))
        # Offsets refer to Unicode code points in the original, not JS UTF-16.
        cuts = set()
        at = a
        for char in piece:
            if char == "\n":
                cuts.add(at)
            else:
                at += 1
        row = Paragraph(deepcopy(p._p), p._parent)
        for k in list(row._p.attrib):
            if k.endswith(("}paraId","}textId")):
                del row._p.attrib[k]
        pos = 0
        for run in row.runs:
            source = run.text
            lo, hi = max(a,pos), min(b, pos + len(source))
            if lo >= hi:
                row._p.remove(run._r)
            else:
                run.text = "".join(("\n" if j in cuts else "") + source[j-pos] for j in range(lo,hi))
            pos += len(source)
        p._p.addprevious(row._p)
        a = b
    p._p.getparent().remove(p._p)
    return True


def revise(src, dest, changes):
    if dest.exists():
        raise ValueError("请用新的输出路径")
    if not changes:
        shutil.copyfile(src,dest)
        return []
    doc = Document(src)
    rows = doc.paragraphs
    changed = []
    for c in sorted(changes,key=lambda item:item["block"],reverse=True):
        idx = c["block"]-1
        if 0 <= idx < len(rows) and apply_breaks(rows[idx], c):
            changed.append(c["block"])
    # Preserve all other package parts including relationships, metadata and assets.
    with ZipFile(src) as original, ZipFile(dest,"x") as result:
        for part in original.infolist():
            result.writestr(part, doc.part.blob if part.filename=="word/document.xml" else original.read(part))
    if _signature(src) != _signature(dest):
        raise ValueError("分行后文字或图片位置变化，停止导出")
    return sorted(changed)


def inspect(files, suggest=False):
    files = [Path(file).resolve() for file in files]
    cmd = ["balance-word.cjs"] if suggest else ["check-word.cjs","--json"]
    try:
        result = subprocess.run(["node", *cmd, *map(str, files)], cwd=ROOT,text=True,
                                capture_output=True,timeout=120,check=True)
        data = json.loads(result.stdout)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise ValueError("无法完成五档试排，请检查 Node、playwright-core、Edge 和 Word 文件") from exc
    if len(data)!=len(files) or any(len(r.get("widths",[]))!=5 for r in data):
        raise ValueError("未能完整读出五档试排结果")
    return data


def checked_copies(files, targets):
    """Trial all source documents together. Restore each copy that gets worse."""
    if (not files or len(targets)!=len(files) or len(set(targets))!=len(targets)
            or any(f.exists() for f in targets)):
        raise ValueError("请为每份原稿准备单独的新文件名")
    before = inspect(files, True)
    applied = [revise(src, dst, r["changes"]) for src, dst, r in zip(files, targets, before)]
    after = inspect(targets)
    report = []
    for src, dst, old, new, edits in zip(files, targets, before, after, applied):
        a, b = old["widths"], new["widths"]
        if old["images"] != new["images"] or any(
                x["width"] != y["width"] or len(y["issues"]) > len(x["issues"])
                for x, y in zip(a, b)):
            shutil.copyfile(src, dst)
            edits, b = [], a
        report.append(dict(file=src.name, changed=edits, before=a, after=b, images=old["images"]))
    return report


def run(source, out):
    source, out = Path(source).resolve(),Path(out).resolve()
    main = source/"秀米带图稿.docx"
    if not main.exists():
        main = source/"秀米文字稿.docx"
    if not main.is_file() or out.exists():
        raise ValueError("请选择项目导出文件夹和一个全新的输出目录")
    files = [main]
    for name in (word_preview.LIGHT_WORD,word_preview.OTHER_WORD):
        if (source/name).is_file():
            files.append(source/name)
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage=Path(tmp)/"word"
        stage.mkdir()
        report = checked_copies(files,[stage/f.name for f in files])
        (stage/"分行复核.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
        light=stage/word_preview.LIGHT_WORD
        cover=source/"海报与封面"/"双图封面.png"
        word_preview.write_preview(stage/main.name, stage/"Word导入预览.html",
            cover=cover if cover.is_file() and cover.stat().st_size<=16*1024*1024 else None,
            light=light if light.is_file() and light.stat().st_size<=word_preview.MAX_COMPANION_BYTES else None)
        stage.rename(out)
    return report


if __name__ == "__main__":
    cli=argparse.ArgumentParser(description="用本机 Edge 的离线试排结果分行，另存 Word 和预览，不改原文件")
    cli.add_argument("source", type=Path)
    cli.add_argument("--out",type=Path,required=True)
    args=cli.parse_args()
    try:
        for record in run(args.source,args.out):
            counts=[sum(len(i["issues"]) for i in record[k]) for k in ("before","after")]
            print(record["file"], "五档提示", counts[0], "→", counts[1], "调整", len(record["changed"]), "段")
    except ValueError as e:
        cli.error(str(e))
