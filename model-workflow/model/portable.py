"""Prepare one to eight approved local layouts for offline reading, reformatting and DOCX export."""
import argparse
import base64
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from . import mobile, publication, studio, word


def bundle(entries):
    """Embed visible content only. Never include a project, source files, prompts or local links."""
    if not 1 <= len(entries) <= 8:
        raise ValueError("请选择 1 至 8 份可调整格式的稿件")
    assets, pages, packed = {}, [], {}
    total = 0
    for label, folder in entries:
        root = Path(folder)
        if root.is_symlink() or any((root / name).is_symlink() for name in ("版式.json","审核.json","稿件.json")):
            raise ValueError("请使用原始导出目录")
        plan = studio.read(root/"版式.json")
        audit = studio.read(root/"审核.json")
        if ("reader" not in plan or audit.get("errors") or
                studio.checksum(plan) != audit.get("layout",{}).get("hash") or
                studio.checksum(studio.read(root/"稿件.json")) != audit.get("response_hash")):
            raise ValueError("版式或文稿已变化，请在创作中心重新导出手机稿")
        plan["reader"].pop("reminders",None)
        label = label.strip() or publication.EDITIONS[plan["edition"]][0]+" · "+plan["reader"]["name"]
        if len(label)>60 or any(c in label for c in "\r\n"):
            raise ValueError("请提供不超过 60 字的单行样稿名称")
        # The author checklist may contain private reminders. Keep only general reading advice.
        report = dict(advice=publication.advice(plan),
                      manual=["请核对正文、署名和图片。标题、摘要与封面需在秀米另填。"])
        used = {b["asset"] for b in plan["blocks"] if b.get("asset") and
                (b["type"] == "image" or b.get("band"))}
        plan["assets"] = {k:v for k,v in plan["assets"].items() if k in used}
        # Validate original paths and digests before using the same compact image path as light Word.
        sources = {}
        page = mobile.edition_data(root,plan,report,sources,label)
        for key, original in page["media"].items():
            if original not in packed:
                raw = base64.b64decode(sources[original].split(",",1)[1],validate=True)
                raw = word.compact_picture(raw)
                digest = sha256(raw).hexdigest()
                if digest not in assets:
                    total += len(raw)
                    if total>46_000_000:
                        raise ValueError("稿件中的图片较多，请分批另存")
                    mime = "image/png" if raw.startswith(b"\x89PNG") else "image/jpeg"
                    assets[digest] = "data:"+mime+";base64,"+base64.b64encode(raw).decode("ascii")
                packed[original] = digest
            page["media"][key] = packed[original]
        pages.append(page)
    return mobile.book_html(pages,assets)


def demo():
    """Recreate a small book from the project's fictional inputs. No external services."""
    from . import plan_test
    from .demo import SAMPLE
    with TemporaryDirectory() as scratch:
        out = Path(scratch)
        examples = Path(__file__).resolve().parents[1]/"examples"
        pages = []
        for label, path, profile in [("小剧场 · 社团来信", "stage/小剧场开放排练.md", "club"),
                                     ("纸上工作坊 · 云峰试排", "folio/纸上工作坊.md", "yunfeng")]:
            dest = out/path.split("/")[0]
            plan_test.run(examples/path,dest,local=False,layout="letter",guided=True,reader=profile)
            pages.append((label,dest/"默认生成"))
        # Existing synthetic editorial samples. Preserve the original copy and visible disclaimer.
        for key, layout, label in [("preview","feature","叶脉拓印 · 图文专刊"),
                                   ("recap","album","拓印回顾 · 现场图录"),
                                   ("notice","guide","书签领取 · 到场指南")]:
            facts = studio.read(SAMPLE/(key+".json"))
            draft = studio.read(SAMPLE/(key+".answer.json"))
            draft["body"] = "**虚构活动试排，请勿发布。**\n\n"+draft["body"]
            folder = out/key
            studio.generate(facts,lambda _:draft,folder,theme=dict(layout=layout,reader="club"),
                            art=SAMPLE/"art.png" if key!="notice" else None,posters=False)
            pages.append((label,folder))
        return bundle(pages)


def main():
    parser = argparse.ArgumentParser(description="导出可离线改格式、另存 Word 的组内试读页")
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--entry",nargs=2,action="append",metavar=("标签","成稿目录"))
    mode.add_argument("--demo",action="store_true",help="只用虚构活动制作示例")
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    if args.out.suffix.lower()!=".html" or args.out.exists():
        parser.error("请指定一个新的 HTML 文件")
    try:
        html = demo() if args.demo else bundle(args.entry)
        args.out.parent.mkdir(parents=True,exist_ok=True)
        with args.out.open("x",encoding="utf8") as f:
            f.write(html)
        print(args.out)
    except (KeyError,OSError,ValueError) as exc:
        parser.error(str(exc))


if __name__=="__main__":
    main()
