"""Serve an optional, trusted frontend build beside the offline studio in a disposable workspace."""
import argparse
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from urllib.parse import unquote

from . import center

UI = center.ROOT / "examples/team/ui"
TYPES = {
    ".html":"text/html", ".css":"text/css", ".js":"text/javascript", ".mjs":"text/javascript",
    ".png":"image/png", ".jpg":"image/jpeg", ".jpeg":"image/jpeg", ".webp":"image/webp",
    ".gif":"image/gif", ".svg":"image/svg+xml", ".ico":"image/x-icon",
    ".woff":"font/woff", ".woff2":"font/woff2", ".ttf":"font/ttf"
}
READ = {"/status", "/formats", "/projects", "/reader", "/team/catalog", "/team/drafts", "/team/client.mjs"}
POST = {"/extract", "/source/prepare", "/source/check", "/illustration", "/voice",
        "/editor/preview", "/editor/export", "/reflow", "/read/txt", "/read/md", "/read/docx", "/read/pdf"}


def static_asset(root, path):
    name = unquote(path).removeprefix("/") or "index.html"
    parts = name.split("/")
    if (any(not part or part.startswith(".") or ":" in part or "\\" in part for part in parts)
            or any(ord(ch)<32 for ch in name) or PurePosixPath(name).suffix.lower() not in TYPES
            or any(part in ("private","node_modules","model-output") for part in parts)):
        return
    p = root
    for part in parts:
        p = p / part
        if p.is_symlink():
            return
    if p.is_file() and p.resolve().is_relative_to(root) and p.stat().st_size <= 16_000_000:
        return p


class Frontend(center.Handler):
    def do_GET(self):
        if not self.valid():
            return self.send_error(403)
        path = self.path.partition("?")[0]
        if path in READ or path.startswith(("/themes/", "/team/art/", "/out/", "/compare/", "/reading/")):
            return super().do_GET()
        try:
            page = static_asset(self.server.ui, path)
            if page:
                return self.send(page.read_bytes(), TYPES[page.suffix.lower()])
        except (ValueError, OSError):
            pass
        self.send_error(404)

    def do_POST(self):
        if self.path not in POST:
            return self.send_error(404)
        return super().do_POST()

    def log_message(self,*args):
        pass


def main():
    cli=argparse.ArgumentParser(description="在空的本机稿库中联调前端，退出后删除本次临时稿件。")
    cli.add_argument("--ui", type=Path, default=UI, help="自己构建的可信静态目录，需有 index.html")
    cli.add_argument("--port", type=int, default=0, help="本机端口，默认自动分配")
    args=cli.parse_args()
    site=args.ui.resolve()
    if site in (Path.home(), center.ROOT, center.ROOT.parent) or not static_asset(site, "/"):
        cli.error("请指定只包含前端构建产物的目录，根目录需有 index.html。")
    if not 0 <= args.port < 65536:
        cli.error("本机端口范围为 0 到 65535。")
    center.configure_writers(True)
    with TemporaryDirectory(prefix="sqtp-ui-") as work:
        center.OUT=Path(work)
        try:
            with center.ThreadingHTTPServer(("127.0.0.1", args.port), Frontend) as server:
                server.ui=site
                print(f"联调地址 http://127.0.0.1:{server.server_port}/", flush=True)
                print("仅供本机联调。请先下载要保留的稿件，按 Ctrl+C 停止后清空临时稿库。", flush=True)
                server.serve_forever()
        except KeyboardInterrupt:
            pass
        except OSError as exc:
            cli.error("请检查本机端口是否可用。"+str(exc))


if __name__ == "__main__":
    main()
