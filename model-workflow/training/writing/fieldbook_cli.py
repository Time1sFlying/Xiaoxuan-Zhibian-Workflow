"""Pack selected Studio projects into a new, movable, offline fieldbook."""
import argparse
from base64 import b64decode
from io import BytesIO
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

from docx import Document
from docx.oxml.ns import qn
from PIL import Image

from model import publication, scene_art, studio, text_api, word, word_preview, xiumi
from . import edition_book, fieldbook


def _child(root, name):
    """Resolve a manifest or project reference before opening any of its contents."""
    if not isinstance(name, str) or not name.strip() or re.search(r"[\\:\x00]", name):
        raise ValueError("请使用目录内的相对路径，分隔符用 /")
    relative = Path(name)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("路径不得越出所在目录")
    path = root
    for part in relative.parts:
        path = path / part
        if path.is_symlink():
            raise ValueError("请使用原始目录和文件，不接受符号链接")
    if not path.resolve().is_relative_to(root):
        raise ValueError("路径不得越出所在目录")
    return path


def _json(path):
    return text_api.loads(path.read_text(encoding="utf-8-sig"))


def _spec(data, fields, group, limit):
    if (not isinstance(data, dict) or set(data) - fields - {group}
            or any(not isinstance(data[k], str) or not data[k].strip() for k in fields & data.keys())
            or not isinstance(data.get(group), list) or not 1 <= len(data[group]) <= limit):
        raise ValueError(f"请检查清单字段，{group} 应含 1–{limit} 项")


def _selection(projects, manifest):
    if bool(projects) == bool(manifest):
        raise ValueError("请提供作品目录，或单独使用 --manifest 指定清单")
    if manifest:
        if Path(manifest).is_symlink():
            raise ValueError("请使用原始清单文件")
        path = Path(manifest).resolve(strict=True)
        rows = _json(path)
    else:
        rows = [dict(editions=[dict(title="试读稿", folders=[folder])]) for folder in projects]
    if not isinstance(rows, list) or not 1 <= len(rows) <= 48:
        raise ValueError("请选择 1–48 个活动")
    for row in rows:
        _spec(row, {"name", "school", "context", "note"}, "editions", 4)
        titles = set()
        for ed in row["editions"]:
            _spec(ed, {"title", "direction"}, "folders", 1 + len(scene_art.MEDIA))
            if not ed.get("title") or ed["title"].strip() in titles:
                raise ValueError("请为同题的每个版本填写不同的 title")
            titles.add(ed["title"].strip())
            roots = []
            for name in ed["folders"]:
                root = _child(path.parent, name) if manifest else Path(name)
                if root.is_symlink() or not root.is_dir():
                    raise ValueError(f"请提供含 project.json 的原始作品目录：{root}")
                roots.append(root.resolve())
            ed["folders"] = roots
    return rows


def _plan_content(root, plan):
    """The light DOCX keeps pictures compact and headings editable."""
    parts, shared = [], []
    for block in plan["blocks"]:
        if block.get("reading") == "metadata":
            continue
        kind = block["type"]
        if kind == "image":
            asset = plan["assets"][block["asset"]]
            path = _child(root, asset["path"])
            if path.parent != root / "素材" or not path.is_file():
                raise ValueError("请检查作品中的图片路径")
            raw = path.read_bytes()
            if fieldbook.identity(raw) != asset["sha256"]:
                raise ValueError("原图与版式记录不符")
            parts.append("\0" + fieldbook.identity(word.compact_picture(raw)) + "\0")
        elif kind in ("rule", "ornament"):
            parts.append("——" if kind == "rule" else "·　·　·")
        else:
            prefix = block["label"] + "　" if kind == "fact" else "•　" if kind == "bullet" else ""
            parts.append(prefix + publication.plain(block))
        # The photography disclosure belongs to its illustration. Captions,
        # author credits and other inline pictures must still agree.
        if block.get("reading") != "generated" or parts[-1] != scene_art.PHOTO_NOTE:
            shared.append((kind, "" if block.get("asset") == "hero" else parts[-1]))
    return "".join(parts).replace("\n", ""), shared


def _word_content(raw, styled):
    """Ignore decorative frames and soft wraps. Keep every heading and picture in order."""
    doc = Document(BytesIO(raw))
    parts = []
    for p in doc.paragraphs:
        parts.append(p.text.replace("\n", ""))
        for image, info in zip(p._p.xpath(".//a:blip"), p._p.xpath(".//wp:docPr"), strict=True):
            label = info.get("descr", "")
            if styled and label.startswith(xiumi.LABEL):
                parts.append(label[len(xiumi.LABEL):])
            elif styled and label in ("信息框上沿", "信息框下沿", "章节分隔", "分隔线"):
                if label == "分隔线":
                    parts.append("——")
            else:
                data = doc.part.related_parts[image.get(qn("r:embed"))].blob
                parts.append("\0" + fieldbook.identity(data) + "\0")
    return "".join(parts)


def _poster(root, project, audit, hero, media, stage, label):
    path = _child(root, "海报与封面/海报.png")
    hashes = [obj[key] for obj, key in ((project, "posterHash"), (audit, "poster_sha256")) if key in obj]
    if "poster" not in project["available"]:
        if hashes or path.exists() or audit.get("poster_status") == "png":
            raise ValueError("海报与作品记录不符")
        return False
    if not path.is_file() or audit.get("poster_status") != "png":
        raise ValueError("缺少记录中的配套海报")
    raw = path.read_bytes()
    digest = fieldbook.identity(raw)
    if any(expected != digest for expected in hashes):
        raise ValueError("海报已改变，请重新导出作品")
    with Image.open(BytesIO(raw), formats=["PNG"]) as im:
        if im.size != (1200, 1800) or im.is_animated:
            raise ValueError("海报尺寸或格式与创作中心不符")
        im.verify()
    if not hashes:
        # Old exports have no PNG digest. Check the source artwork and event
        # without re-rendering with a possibly different machine's fonts.
        svg = ET.parse(_child(root, "海报与封面/海报.svg"))
        title = "".join(n.text or "" for n in svg.findall(".//{*}text")
                        if re.fullmatch(r"event(?:-\d+)?", n.get("id", "")))
        img = svg.find(".//{*}image")
        href = img.get("{http://www.w3.org/1999/xlink}href", "") if img is not None else ""
        if (title != project["facts"]["name"] or not href.startswith("data:image/")
                or fieldbook.identity(b64decode(href.partition(",")[2], validate=True)) != hero):
            raise ValueError("旧版海报的活动或插图与作品不符")
    target = stage / "配套海报" / (label + ".png")
    target.parent.mkdir(exist_ok=True)
    target.write_bytes(raw)
    media.update(poster=target.relative_to(stage).as_posix(), posterHash=digest)
    return not hashes


def _capture(root, stage, label, alternate):
    for name in ("project.json", "审核.json", "版式.json", "Word导入预览.html", word_preview.LIGHT_WORD, xiumi.OUTPUT):
        if not _child(root, name).is_file():
            raise ValueError(f"缺少 {name}，请从创作中心完整导出含秀米排版稿的作品")
    project, audit, plan = (_json(root / name) for name in ("project.json", "审核.json", "版式.json"))
    if (audit.get("errors") or studio.checksum(project["copy"]) != audit["response_hash"]
            or studio.checksum(project["facts"]) != audit["facts_hash"]
            or studio.checksum(plan) != audit["layout"]["hash"] or project["xiumi"] != audit["xiumi"]):
        raise ValueError("活动资料、稿件或版式与审核记录不符")
    hero = plan["assets"].get("hero", {}).get("sha256")
    key = scene_art.BY_HASH.get(hero)
    kind = scene_art.ART[key].get("medium", "illustration") if key else "graphic"
    if kind != project.get("artStyle", "graphic") or key != project.get("artKey"):
        raise ValueError("主图与画风不符")
    piece = fieldbook.capture(root, alternate=alternate)
    media = piece["media"]
    if (not all(isinstance(s, str) for s in [piece["name"], piece["mode"], media["reason"], *piece["copy"].values()])
            or not isinstance(piece["checks"], list) or not all(isinstance(s, str) for s in piece["checks"])):
        raise ValueError("请检查稿件的文字字段")
    if alternate and list(media["styles"]) != project["xiumi"]["choices"]:
        raise ValueError("可选版式与导出记录不符")
    expected, shared = _plan_content(root, plan)
    light = b64decode(media["lite"], validate=True)
    if (_word_content(light, False) != expected or
            any(_word_content(edition_book.recover(light, spec), True) != expected
                for spec in media["styles"].values())):
        raise ValueError("Word 的文字或配图与版式不符")
    media.pop("imageSource", None)
    legacy = _poster(root, project, audit, hero, media, stage, label)
    # Include the five-line poster copy and the scene, not just the three visible text fields.
    return piece, (project["copy"], shared, scene_art.ART.get(key, {}).get("parent", key)), legacy


def build(projects, output, *, manifest=None, title="校园推文试读", alternate=True):
    """Return (index.html, Word count, poster count, legacy poster count)."""
    output = Path(output)
    if output.exists() or output.is_symlink() or not title.strip():
        raise ValueError("请填写图册标题，输出须为不存在的新目录")
    output = output.resolve()
    rows = _selection(projects, manifest)
    if any(output.is_relative_to(root) for row in rows for ed in row["editions"] for root in ed["folders"]):
        raise ValueError("请将图册放在作品目录之外")
    output.parent.mkdir(parents=True, exist_ok=True)
    posters = legacy = 0
    with TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp) / "book"
        stage.mkdir()
        for i, row in enumerate(rows, 1):
            editions = []
            subject = None
            for j, ed in enumerate(row.pop("editions"), 1):
                pieces = []
                baseline = None
                for k, root in enumerate(ed["folders"], 1):
                    label = f"{i:02d}-{j}-{k}"
                    try:
                        piece, match, old = _capture(root, stage, label, alternate)
                    except (OSError, ValueError, BadZipFile, ET.ParseError, SyntaxError, KeyError,
                            IndexError, TypeError, AttributeError, RuntimeError) as exc:
                        raise ValueError(f"第 {i} 题第 {j} 版第 {k} 幅（{root.name}）　{exc}") from exc
                    if subject is None:
                        subject = piece["media"]["subject"]
                        row.setdefault("name", piece["name"])
                        row.update(mode=piece["mode"], id=f"p{i:02d}")
                    if subject != piece["media"]["subject"]:
                        raise ValueError(f"第 {i} 题的活动资料不一致，请分成两题")
                    if baseline is not None and baseline != match:
                        raise ValueError(f"第 {i} 题第 {j} 版的文案或场景有变，请分成不同版本")
                    baseline = match
                    pieces.append(piece)
                    posters += int("poster" in piece["media"])
                    legacy += int(old)
                edition = fieldbook.collect(pieces, ed["title"])
                for media in edition["media"]:
                    media.pop("subject")
                if "direction" in ed:
                    edition["direction"] = ed["direction"]
                editions.append(edition)
            row["editions"] = editions
        count = fieldbook.build(rows, stage / "index.html", title=title)
        if output.exists() or output.is_symlink():
            raise ValueError("输出目录已存在，请另选新目录")
        stage.rename(output)
    return output / "index.html", count, posters, legacy


def main():
    parser = argparse.ArgumentParser(description="把创作中心的完整作品导出为离线手机试读图册")
    parser.add_argument("projects", nargs="*", type=Path, help="一个或多个含 project.json 的作品目录")
    parser.add_argument("--manifest", type=Path, help="改用 JSON 清单组合版本和画风")
    parser.add_argument("-o", "--out", type=Path, required=True, help="新的图册目录")
    parser.add_argument("--title", default="校园推文试读", help="图册标题")
    parser.add_argument("--recommended-only", action="store_true", help="只保留推荐排版和轻量稿")
    args = parser.parse_args()
    try:
        path, count, posters, old = build(args.projects, args.out, manifest=args.manifest, title=args.title,
                                         alternate=not args.recommended_only)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"{path}　共 {count} 份 Word、{posters} 张海报。请分享整个图册目录。")
    if old:
        print(f"其中 {old} 张旧海报缺少原始 PNG 校验值。已核对矢量稿的活动与主图，请再目视检查 PNG。")


if __name__ == "__main__":
    main()
