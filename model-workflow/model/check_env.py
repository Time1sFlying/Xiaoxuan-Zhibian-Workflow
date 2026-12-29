"""Local startup diagnostics. Requires only the standard library, no network or keys."""
import argparse
from importlib import import_module, metadata
from io import BytesIO
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
MODULE = {"python-docx":"docx", "Pillow":"PIL.Image", "lxml":"lxml.etree"}


def compatible(version, spec):
    # Only the inclusive lower and exclusive upper bounds used in requirements.txt.
    number = re.match(r"\d+(?:\.\d+)*",version)
    if not number:
        return False
    def parts(v):
        return tuple(map(int,v.split("."))) + (0,)*(4-len(v.split(".")))
    for item in spec.split(","):
        token = re.fullmatch(r"(>=|<)(\d+(?:\.\d+)*)",item.strip())
        if not token or (parts(number[0]) >= parts(token[2])) != (token[1] == ">="):
            return False
    return True


def python_check():
    errors = []
    if sys.version_info < (3,11):
        errors.append("请用 Python 3.11 或更高版本运行。")
    for line in (HERE/"requirements.txt").read_text(encoding="utf8").splitlines():
        line = line.partition("#")[0].strip()
        if not line:
            continue
        name, _, spec = line.partition(">=")
        try:
            version = metadata.version(name)
            import_module(MODULE.get(name,name))
        except Exception:
            errors.append(name+" 未安装或无法加载。")
            continue
        if not compatible(version,">="+spec):
            errors.append(name+" 当前为 "+version+"，项目需要 "+line+"。")
    if not errors:
        try:
            buf = BytesIO()
            docx = import_module("docx")
            doc = docx.Document()
            doc.add_paragraph("校园试排")
            doc.save(buf)
            if docx.Document(buf).paragraphs[0].text != "校园试排":
                raise ValueError()
        except Exception:
            errors.append("无法正常读写测试 Word，请检查 python-docx。")
    if errors:
        errors.append('在项目目录使用同一 Python 执行 "' + sys.executable +
                      '" -m pip install -r model/requirements.txt')
    return errors


def drawings_check():
    node = shutil.which("node")
    if not node:
        return ["请安装 Node.js 22.12 或更高版本，并重新打开终端。"], ""
    try:
        v = subprocess.run([node,"--version"],cwd=HERE,capture_output=True,timeout=8,check=True)
        version = v.stdout.decode("ascii").strip().removeprefix("v")
        if not compatible(version,">=22.12"):
            return ["Node.js 当前为 "+version+"，请更新到 22.12 或更高版本。"],version
    except (OSError, ValueError, subprocess.SubprocessError):
        return ["未能启动 Node.js，请核实版本和 PATH。"],""
    # Use the exporter's actual module resolution and native PNG codec, without a browser.
    try:
        with TemporaryDirectory() as tmp:
            sample = Path(tmp)/"样图.svg"
            sample.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="60" height="27">'
                              '<rect width="60" height="27" fill="#fff8de"/>'
                              '<text x="4" y="20" font-size="15">排版</text></svg>',encoding="utf8")
            subprocess.run([node,str(HERE/"render.cjs"),str(sample)],cwd=HERE,
                           capture_output=True,timeout=15,check=True)
            png = sample.with_suffix(".png").read_bytes()
            if not png.startswith(b"\x89PNG\r\n\x1a\n") or png[16:24] != b"\0\0\0<\0\0\0\x1b":
                raise ValueError()
    except (ValueError, OSError, subprocess.SubprocessError):
        return ["图片渲染未通过。请在项目目录执行 npm --prefix model install --include=optional 后重试。",
                "未修复前仍可阅读现成稿件，生成海报时可能只有 SVG。"],version
    return [],version


def main():
    args = argparse.ArgumentParser(description="本地试排环境检查，不联网、不安装依赖。")
    args.add_argument("--python-only",action="store_true",help="只检查 Python 环境")
    args.add_argument("--launch",action="store_true",help="启动前提示可选绘图项，缺少 sharp 时仍可尝试文字稿")
    opts = args.parse_args()
    errors = list(python_check())
    if not errors:
        print("Python",sys.version.split()[0],"· 文档依赖和 Word 读写通过")
    if not opts.python_only:
        issues, version = drawings_check()
        if not issues:
            print("Node.js",version,"· 海报 PNG 渲染通过")
        if opts.launch and version and compatible(version,">=22.12"):
            for item in issues:
                print(item)
        else:
            errors.extend(issues)
    for item in errors:
        print(item)
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
