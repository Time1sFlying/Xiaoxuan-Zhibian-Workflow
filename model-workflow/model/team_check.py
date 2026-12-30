"""Run copyable JSON cases through a temporary, isolated editor over loopback."""
import argparse
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from http.client import HTTPConnection, HTTPException
from http.server import HTTPServer
from io import BytesIO
import json
from pathlib import Path
import re
import secrets
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from . import center, text_api

CASES = Path(__file__).resolve().parents[1] / "examples/team/cases"
HOST = "127.0.0.1"
ROUTES = {"preview": "/editor/preview", "extract": "/extract", "evidence": "/source/check"}
INPUTS = {"preview": {"facts", "lineStrategy", "source", "answers", "stylePack"},
          "extract": {"text", "part", "role"},
          "evidence": {"text", "mode", "part", "reply"}}
FACTS = {*center.FIELDS, *center.editorial.EXTRA, "mode", "relatedClub", "confirmed",
         "demo", "credit_check", "past_event"}
STATES = ("ready", "check", "needs_answer", "exported")


class Failure(Exception):
    """Only fixed check names can reach the report."""


def require(condition, key):
    if not condition:
        raise Failure(key)


class Handler(center.Handler):
    timeout = 10

    def valid(self):
        return super().valid() and self.headers.get("X-Team-Check") == self.server.token

    def log_message(self, *args):
        pass


@contextmanager
def offline():
    # Keep this CLI's output and provider settings local, even in a test process.
    with (TemporaryDirectory() as tmp, patch.object(center, "OUT", Path(tmp)),
          patch.object(center, "TEXT_API", None), patch.object(center.bailian, "KEY", ""),
          patch.object(center.local_writer, "available", return_value=False),
          HTTPServer((HOST, 0), Handler) as server):
        server.token = secrets.token_hex(16)
        thread = Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


def request(server, path, payload=None):
    # HTTPConnection never follows redirects or uses an environment proxy.
    conn = HTTPConnection(HOST, server.server_port, timeout=120)
    headers = {"Origin": f"http://{HOST}:{server.server_port}", "X-Team-Check": server.token,
               "Content-Type": "application/json"}
    try:
        body = None if payload is None else json.dumps(payload).encode()
        conn.request("GET" if body is None else "POST", path, body, headers)
        response = conn.getresponse()
        if response.status == 200 and path.startswith("/out/") and path.rsplit("/", 1)[-1] in ("word","lite","styled"):
            require(response.headers.get_content_type() ==
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "word-mime")
        return response.status, response.read()
    finally:
        conn.close()


def prepare(server, case):
    action, data, expect = case["action"], case["input"], case["expect"]
    require(set(case) == {"action", "id", "input", "expect"} and action in ROUTES, "case")
    require(isinstance(data, dict) and data.keys() <= INPUTS[action], "input")
    require(isinstance(expect, dict) and expect.keys() <= {
        "http", "state", "fields", "contains", "excludes", "errorContains"
    } and type(expect.get("http")) is int and expect["http"] in (200, 422), "expect")
    if expect["http"] == 200:
        require("state" in expect if action == "preview" else expect.get("fields"), "expect")
    if action == "evidence":
        reply = data.get("reply")
        require(isinstance(reply, dict) and "batch" not in reply, "reply")
        source = {k:v for k,v in data.items() if k != "reply"}
        status, raw = request(server, "/source/prepare", source)
        require(status == 200, "prepare")
        ident = text_api.loads(raw)["id"]
        return dict(source, id=ident, reply=dict(reply, batch=ident[:12]))
    if action == "preview":
        facts = data.get("facts")
        require(isinstance(facts, dict) and facts.keys() <= FACTS, "facts")
        require(data.get("source") in ("rules", "answers"), "source")
        if "stylePack" in data:
            status, raw = request(server, "/team/catalog")
            require(status == 200, "catalog")
            catalog = text_api.loads(raw)
            require(catalog.get("schema") == "sqtp.team.v1" and catalog.get("issues") == [], "catalog")
            packs = [p for p in catalog["packs"] if p["id"] == data["stylePack"]]
            require(len(packs) == 1 and re.fullmatch("[a-f0-9]{64}", packs[0]["revision"]), "stylePack")
            data = dict(data, stylePack={"id": data["stylePack"], "revision": packs[0]["revision"]})
    return data


def verify(report, response, expected, pack=None):
    status, raw = response
    report["http"] = status
    require(status == expected["http"], "http")
    result = text_api.loads(raw)
    require(isinstance(result, dict), "response")
    if "state" in expected:
        if result.get("state") in STATES:
            report["state"] = result["state"]
        require(result.get("schema") == "sqtp.editor.v1" and report.get("state") == expected["state"]
                and expected["state"] in STATES, "state")
    if pack and status == 200:
        require(all(result.get("stylePack", {}).get(k) == v for k, v in pack.items()), "stylePack")
    if status == 422 or "errorContains" in expected:
        word = expected.get("errorContains")
        require(isinstance(word, str) and word and word in result.get("error", ""), "errorContains")
    for path, target in expected.get("fields", {}).items():
        value = result
        for key in path.split("."):
            if isinstance(value, list) and key.isdecimal() and int(key) < len(value):
                value = value[int(key)]
            else:
                require(isinstance(value, dict) and key in value, "fields")
                value = value[key]
        require(type(value) is type(target) and value == target, "fields")
    for key in ("contains", "excludes"):
        if key in expected:
            words, copy = expected[key], result.get("copy", {})
            body = copy.get("body")
            require(isinstance(body, str) and isinstance(words, list) and words, key)
            public = ("\n".join(copy.get(k, "") for k in ("title", "summary", "body", "poster"))
                      if key == "excludes" else body)
            require(all(isinstance(w, str) and w and (w in public) == (key == "contains") for w in words), key)
    return result


def export(server, report, data, preview):
    result = verify(report, request(server, "/editor/export", data),
                    {"http": 200, "state": "exported"}, data.get("stylePack"))
    require(result["copy"] == preview["copy"] and re.fullmatch("[0-9a-f]{32}", result["id"]), "export")
    # Small drafts can legitimately have just the original Word document.
    original = "lite" if "lite" in result["available"] else "word"
    require(original in result["available"], "word")
    report["downloads"] = []
    for kind in (original, "styled"):
        if kind not in result["available"]:
            continue
        status, raw = request(server, f"/out/{result['id']}/{kind}")
        require(status == 200, kind)
        with ZipFile(BytesIO(raw)) as doc:
            xml = ElementTree.fromstring(doc.read("word/document.xml"))
            require("[Content_Types].xml" in doc.namelist() and doc.testzip() is None and
                    any((t.text or "").strip() for t in xml.iterfind("{*}body//{*}t")), kind)
        report["downloads"].append(kind)
    if "styled" not in report["downloads"]:
        report["skipped"] = ["styled"]


@contextmanager
def record(rows, key, fallback):
    row = {"id": key, "ok": False}
    rows.append(row)
    try:
        yield row
        row["ok"] = True
    except Failure as exc:
        row["failed"] = str(exc)
    except (ValueError, KeyError, IndexError, AttributeError, TypeError, OSError,
            HTTPException, BadZipFile, ElementTree.ParseError, RecursionError):
        row["failed"] = fallback


def run(folder, full=False):
    paths = sorted(folder.glob("*.json")) if folder.is_dir() and not folder.is_symlink() else []
    if not paths:
        return [{"id": "cases", "ok": False, "failed": "cases"}]
    rows, seen, ready = [], {"export"}, None
    with offline() as server:
        for index, path in enumerate(paths, 1):
            with record(rows, f"#{index}", "case") as row:
                require(not path.is_symlink() and path.is_file(), "file")
                case = text_api.loads(path.read_bytes())
                name = case["id"]
                require(re.fullmatch("[a-z][a-z0-9_-]{0,39}", name) and name not in seen, "id")
                seen.add(name)
                row["id"] = name
                data = prepare(server, case)
                action, expected = case["action"], case["expect"]
                result = verify(row, request(server, ROUTES[action], data), expected, data.get("stylePack"))
                if ready is None and action == "preview" and row.get("state") == "ready":
                    ready = data, result
        if full:
            with record(rows, "export", "export") as row:
                require(ready, "ready")
                export(server, row, *ready)
    return rows


class Arguments(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "请检查参数。可用 --cases 目录、--json、--full。\n")


def main(argv=None):
    parser = Arguments(description="在临时本机服务上离线验收虚构 JSON 用例。", allow_abbrev=False)
    parser.add_argument("--cases", type=Path, default=CASES, help="自备的 JSON 用例目录")
    parser.add_argument("--json", action="store_true", help="只输出 JSON 结论")
    parser.add_argument("--full", action="store_true", help="对首个就绪稿实际导出并下载 Word")
    args = parser.parse_args(argv)
    with redirect_stdout(None), redirect_stderr(None):
        try:
            rows = run(args.cases, args.full)
        except OSError:
            rows = [{"id": "server", "ok": False, "failed": "startup"}]
    passed = sum(row["ok"] for row in rows)
    ok = passed == len(rows)
    if args.json:
        print(json.dumps(dict(ok=ok, passed=passed, total=len(rows), results=rows)))
    else:
        for row in rows:
            detail = [row[k] for k in ("http", "state", "failed") if k in row]
            print("PASS" if row["ok"] else "FAIL", row["id"], *detail, *row.get("downloads", []),
                  *("SKIP " + k for k in row.get("skipped", [])))
        print(f"{passed}/{len(rows)} 通过")
    return int(not ok)


if __name__ == "__main__":
    raise SystemExit(main())
