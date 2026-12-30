"""Read versioned, declarative contributions from the style team. No code or URL adapters."""
import base64
import hashlib
import json
from pathlib import Path
import re

from . import decoration, publication, style, text_api, visual, voice

ROOT = Path(__file__).resolve().parents[1] / "examples" / "team" / "styles"
VERSION = "sqtp.team.v1"
SCHEMA = "sqtp.style.v1"
SLUG = re.compile(r"[a-z][a-z0-9-]{0,39}")
FIELDS = {"schema", "name", "mode", "theme", "layout", "decoration", "reader", "voice", "assets", "generatedPhoto"}
ASSETS = {"header": "headerImage", "footer": "footerImage", "hero": "image"}
# The same form drives both the studio and team presets. No model parameters,
# raw historical articles, filesystem paths, commands or prompt overrides.
LAYOUTS = ("mobile", *publication.EDITIONS)


def _read(folder, name, size):
    file = folder / name
    if file.is_symlink() or not file.is_file() or file.stat().st_size > size:
        raise ValueError(f"请检查 {name} 是否为包内非链接文件，大小不超过 {size} 字节。")
    return file.read_bytes()


def _digest(value):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()


def load(key):
    if not isinstance(key, str) or not SLUG.fullmatch(key):
        raise ValueError("风格编号须以小写字母开头，只用小写字母、数字和短横线，最多 40 位。")
    folder = ROOT / key
    if ROOT.is_symlink() or folder.is_symlink() or not folder.is_dir():
        raise ValueError("未找到风格包，请刷新目录。")
    try:
        row = text_api.loads(_read(folder, "pack.json", 64_000))
    except (OSError, UnicodeError, json.JSONDecodeError):
        raise ValueError("无法读出 pack.json，请检查文件和 JSON 格式。") from None
    if not isinstance(row, dict) or row.get("schema") != SCHEMA or set(row) - FIELDS:
        raise ValueError(f"请使用 {SCHEMA}，只提交风格字段。")
    name, mode = row.get("name"), row.get("mode")
    if not isinstance(name, str) or not re.fullmatch(r"[^<>\\/\x00-\x1f]{1,40}", name.strip()):
        raise ValueError("请填 1 到 40 字的风格名称。")
    if mode not in style.MODES:
        raise ValueError("请选定一种稿型。")
    layout, theme = row.get("layout", "mobile"), row.get("theme", "auto")
    if layout not in LAYOUTS or not isinstance(theme, str) or theme not in ("auto", *visual.THEMES):
        raise ValueError("请核对手机版式和主题，使用目录里的编号。")
    reader = publication.resolve(row.get("reader", "club"))
    if reader.keys() & publication.END_IMAGES.keys():
        raise ValueError("固定图请放在包内，并通过 assets 声明。")
    opts = dict(reader=reader, theme=theme, layout=layout,
                decoration=decoration.validate(row.get("decoration", "auto")))
    if "voice" in row:
        card=row["voice"]
        if card=="voice.json":
            try:
                card=text_api.loads(_read(folder,"voice.json",8_000))
            except (OSError, UnicodeError, json.JSONDecodeError):
                raise ValueError("请检查 voice.json 文件及其格式。") from None
        opts["voice"] = voice.validate(card, mode)
    assets = row.get("assets", {})
    if not isinstance(assets, dict) or set(assets) - ASSETS.keys():
        raise ValueError("assets 只能指定 hero、header 和 footer。")
    if "generatedPhoto" in row and "hero" not in assets:
        raise ValueError("只有包内主图需要标注 generatedPhoto。")
    images = {}
    for kind, filename in assets.items():
        if filename not in (kind + ".png", kind + ".jpg"):
            raise ValueError(f"{kind} 请使用包内 {kind}.png 或 {kind}.jpg。")
        data = base64.b64encode(_read(folder, filename, 2_000_000)).decode("ascii")
        raw, mime = publication.check_image(data)
        if (mime == "image/png") != filename.endswith(".png"):
            raise ValueError("图片扩展名与实际格式不符。")
        images[kind] = (raw, mime)
        if kind == "hero":
            if type(row.get("generatedPhoto")) is not bool or theme == "auto":
                raise ValueError("自备主图须选定配色，并用布尔值 generatedPhoto 标示是否为 AI 示意图。")
            opts["image"], opts["generatedPhoto"] = data, row["generatedPhoto"]
        else:
            reader[ASSETS[kind]] = data
    # Hash resolved typography and actual bytes. A revision binds the user's
    # choice between selection, each writer turn, export and later reflow.
    stock = ""
    if theme != "auto" and "hero" not in assets:
        stock = hashlib.sha256(_read(visual.LIBRARY, theme + ".png", 16_000_000)).hexdigest()
    revision = _digest([SCHEMA, key, name.strip(), mode, opts, stock])
    files = {k: f"/team/art/{key}/{revision}/{k}" for k in images}
    if stock:
        files["hero"] = f"/themes/{theme}.png"
    summary = dict(id=key, revision=revision, name=name.strip(), mode=mode,
                   reader=publication.stripped(reader), layout=layout, theme=theme,
                   decoration=opts["decoration"], images=files,
                   reflowHero="replace" if "hero" in assets else "keep",
                   sampleCount=opts.get("voice", {}).get("count", 0))
    if "generatedPhoto" in opts:
        summary["generatedPhoto"] = opts["generatedPhoto"]
    return summary, opts, images


def catalog():
    packs, issues = [], []
    if ROOT.is_dir() and not ROOT.is_symlink():
        for folder in sorted(ROOT.iterdir()):
            if folder.name.startswith(".") or not (folder.is_symlink() or folder.is_dir()):
                continue
            try:
                packs.append(load(folder.name)[0])
            except (ValueError, OSError) as exc:
                reason = str(exc) if isinstance(exc, ValueError) else "请核对包内文件是否可读。"
                issues.append(dict(id=folder.name, error=reason))
    themes = {k: dict(image=f"/themes/{k}.png", colors=list(palette[:3]),
                      name=visual.STOCK.get(k, k)) for k, palette in visual.THEMES.items()
              if (visual.LIBRARY / (k + ".png")).is_file()}
    return dict(schema=VERSION, styleSchema=SCHEMA, formats="/formats", packs=packs, issues=issues,
                modes=list(style.MODES), layouts=list(LAYOUTS), decorations=list(decoration.CHOICES),
                themes=themes, xiumiStyles=publication.XIUMI_STYLES)


def selected(ref):
    if not isinstance(ref, dict) or set(ref) != {"id", "revision"}:
        raise ValueError("stylePack 请传入目录中的 id 与 revision。")
    try:
        info, opts, images = load(ref["id"])
    except OSError:
        raise ValueError("风格文件不可读，请刷新目录。") from None
    if ref["revision"] != info["revision"]:
        raise ValueError("风格包已更新，请刷新目录，重新选择风格并清空旧答卷。")
    return info, opts, images


def apply(data, mode, *, reflow=False):
    if "stylePack" not in data:
        return data
    info, opts, _ = selected(data["stylePack"])
    if mode != info["mode"]:
        raise ValueError("风格包与稿件类型不符，请按稿型选择。")
    if ({"image", "generatedPhoto", "previous", "copy", "voice", "reader", "layout", "decoration",
         "theme", "artStyle"} & data.keys()) or data.get("paint"):
        raise ValueError("使用风格包时不再另传格式、旧稿写法、图片、主题或绘图设置。")
    if reflow:
        # Reflow preserves the body and the original hero unless the team has
        # explicitly supplied its own picture. A theme changes the palette.
        opts.pop("voice", None)
        if opts["theme"] == "auto":
            opts["theme"] = "keep"
    else:
        if data.get("guided") is False:
            raise ValueError("使用风格包需要开启分步编排。")
        opts["guided"] = True
        opts["lineStrategy"] = data.get("lineStrategy", "campus")
    return {**data, **opts}


def sample_card(folder, mode):
    """Read only user-selected local drafts. Output the same counts as /voice."""
    if not folder.is_dir() or folder.is_symlink():
        raise ValueError("请指定存放同一社团、同一稿型旧稿的目录。")
    files=sorted(p for p in folder.iterdir() if not p.name.startswith(".") and p.suffix.lower() in (".md",".txt"))
    if not voice.MIN <= len(files) <= voice.MAX:
        raise ValueError(f"请选 {voice.MIN} 至 {voice.MAX} 个 Markdown 或 TXT 文件，每篇一份。")
    try:
        texts=[_read(folder,p.name,voice.MAX_CHARS*4+3).decode("utf-8-sig") for p in files]
    except (ValueError,OSError):
        raise ValueError("请核对旧稿文件大小和 UTF-8 编码，不读取链接。") from None
    return voice.learn(texts,mode)


def main():
    import argparse
    cli=argparse.ArgumentParser(description="核对风格目录，或在本机从同类稿件生成写法统计。")
    cli.add_argument("--samples",type=Path,help="同一个组织的 Markdown 或 TXT 目录")
    cli.add_argument("--mode",choices=style.MODES)
    cli.add_argument("--out",type=Path,help="另存统计到新文件，不复制原文")
    args=cli.parse_args()
    if any(x is not None for x in (args.samples,args.mode,args.out)):
        if not all((args.samples,args.mode,args.out)) or args.out.suffix!=".json":
            cli.error("请同时给出 --samples、--mode 和 --out 新文件.json。")
        try:
            card,skipped=sample_card(args.samples,args.mode)
            with args.out.open("x",encoding="utf-8") as stream:
                json.dump(card,stream,ensure_ascii=False,indent=2)
                stream.write("\n")
        except FileExistsError:
            cli.error("输出已存在，请改用新文件名。")
        except ValueError as exc:
            cli.error(str(exc))
        except OSError:
            cli.error("请确认输入文件可读，输出目录已存在且可写。")
        print("本机已统计",card["count"],"篇。跳过",sum(skipped.values()),"篇。")
        return
    table = catalog()
    for item in table["packs"]:
        print(item["id"], item["name"], item["mode"], item["revision"][:12])
    for item in table["issues"]:
        print(item["id"], item["error"])
    if not table["packs"] or table["issues"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
