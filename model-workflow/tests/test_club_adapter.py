"""Exercise the product's compatible writer at its HTTP boundary, entirely offline."""
from contextlib import ExitStack
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from xml.etree import ElementTree
from zipfile import ZipFile

from model import center, editor, text_api


RULES = ("每人最多提交2件作品。", "作品必须署名。")
FACTS = dict(mode="预告", name="叶脉书签征集", account="校园阅读社",
             detail="沿着叶脉描出书签的轮廓。" + "".join(RULES),
             date="2099年10月9日", place="梧桐东厅", signup="在青叶表单登记", confirmed=True)
JOB = dict(facts=FACTS, lineStrategy="campus", layout="mobile", reader="club", theme="garden")
WEB = dict(JOB, guided=True, ai=True, localWriter=False, paint=False, readerQuestion=False)
LEAD = "你的书签上，叶脉走向哪里？"
SECOND = "顺着叶脉的转弯处，慢慢描出书签的轮廓。"
DRAFT = dict(title="书签征集｜沿着叶脉读秋天", summary="把叶脉的轮廓留在书签上。",
             poster="叶脉的转弯处", body=[LEAD, SECOND, "@1"])


def completion(content, finish="stop"):
    if isinstance(content, dict):
        content = json.dumps(content, ensure_ascii=False)
    choice = dict(index=0, message=dict(role="assistant", content=content), finish_reason=finish)
    return BytesIO(json.dumps(dict(object="chat.completion", model="example-chat",
                                   choices=[choice]), ensure_ascii=False).encode())


class ClubAdapter(TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(TemporaryDirectory()))
        stack.enter_context(patch.object(center, "OUT", self.root))
        stack.enter_context(patch.object(center.guided_draft, "reference_for", return_value={}))
        stack.enter_context(patch.object(center.bailian, "KEY", ""))
        stack.enter_context(patch("socket.create_connection", side_effect=AssertionError("网络请求")))
        # Exercise real request serialization and response parsing. The fake transport
        # receives an unauthenticated request. No configuration or credentials are read.
        writer = text_api.ChatWriter("https://writer.invalid/v1/chat/completions",
                                     "example-chat", key="", local=False)
        stack.enter_context(patch.object(center, "TEXT_API", writer))
        self.send = stack.enter_context(patch.object(text_api, "build_opener")).return_value.open

    def post(self, data, *, path="/generate", status=200):
        # Supply only in-memory request/response streams, without constructing a server.
        raw = json.dumps(data, ensure_ascii=False).encode()
        handler = object.__new__(center.Handler)
        handler.server = SimpleNamespace(server_port=8776)
        handler.path = path
        handler.headers = {"Host": "127.0.0.1:8776", "Origin": "http://127.0.0.1:8776",
                           "Content-Length": str(len(raw))}
        handler.rfile, handler.wfile = BytesIO(raw), BytesIO()
        handler.send_response, handler.send_header, handler.end_headers = Mock(), Mock(), Mock()
        handler.do_POST()
        result = json.loads(handler.wfile.getvalue())
        self.assertEqual(handler.send_response.call_args.args, (status,), result.get("error"))
        return result

    def request_prompts(self):
        prompts = []
        for call in self.send.call_args_list:
            req = call.args[0]
            self.assertEqual(req.get_method(), "POST")
            self.assertEqual(req.full_url, "https://writer.invalid/v1/chat/completions")
            self.assertIsNone(req.get_header("Authorization"))
            payload = json.loads(req.data)
            self.assertEqual(set(payload), {"model", "messages"})
            self.assertEqual(payload["model"], "example-chat")
            system, user = payload["messages"]
            self.assertEqual(system, dict(role="system", content=text_api.SYSTEM))
            self.assertEqual(user["role"], "user")
            prompts.append(user["content"])
        return prompts

    def test_web_export_and_offline_editor_accept_the_same_draft(self):
        # Some compatible writers return Markdown fences and a newline-delimited body.
        reply = dict(DRAFT, body="\n\n".join(DRAFT["body"]))
        content = "```json\n" + json.dumps(reply, ensure_ascii=False) + "\n```"
        self.send.return_value = completion(content)
        result = self.post(WEB)
        self.assertEqual(result["provider"], "自定义写作接口")
        self.assertEqual(result["guidance"]["draft_calls"], 1)
        self.assertEqual(result["guidance"]["club"]["source"], "writer")
        self.assertTrue(result["guidance"]["club"]["verified"])
        folder = self.root / result["id"]
        saved = json.loads((folder / "稿件.json").read_text(encoding="utf-8"))
        self.assertEqual(saved, result["copy"])
        markdown = (folder / center.DOWNLOADS["md"]).read_text(encoding="utf-8")
        with ZipFile(folder / center.DOWNLOADS["word"]) as word:
            xml = ElementTree.fromstring(word.read("word/document.xml"))
            exported = "".join(node.text or "" for node in xml.findall(".//{*}t"))
        for line in (LEAD, SECOND, *RULES, FACTS["date"], FACTS["place"], FACTS["signup"]):
            self.assertEqual(saved["body"].count(line), 1, line)
            self.assertIn(line, markdown)
            self.assertIn(line, exported)
        self.assertNotIn("@1", saved["body"])
        task = editor.run(JOB)["task"]
        replay = editor.run(dict(JOB, answers=[dict(id=task["id"], reply=content)]))
        self.assertEqual(replay["copy"], saved)
        self.assertEqual(self.request_prompts(), [task["prompt"]])

    def test_repair_sees_only_public_material_and_cannot_replace_other_fields(self):
        hidden = "\n内部安排：密封箱交接\n预算：保管袋费用\n联系电话：13800138000\nhttps://private.invalid/test"
        facts = dict(FACTS, detail=FACTS["detail"] + hidden)
        wrong = "交完就能拿奖品。"
        first = dict(DRAFT, body=[LEAD, wrong, "@1"])
        changes = dict(p1="移动开头。", p2=SECOND, p3="擅改要求。", title="另起标题")
        self.send.side_effect = [completion(first), completion(dict(changes=changes))]
        result = center.create(dict(WEB, facts=facts, credits={"审核": "内部校对员"},
                                    style="写得自然些。\n内部备注：请查对蓝册。"), text_only=True)
        self.assertEqual(result["guidance"]["draft_calls"], 2)
        self.assertEqual(result["guidance"]["club"]["accepted"], ["p2"])
        self.assertEqual(result["copy"]["title"], DRAFT["title"])
        body = result["copy"]["body"]
        for line in (LEAD, SECOND, *RULES):
            self.assertEqual(body.count(line), 1, line)
        draft, repair = self.request_prompts()
        self.assertIn("局部返修", repair)
        for prompt in (draft, repair):
            self.assertIn(FACTS["name"], prompt)
            for secret in ("密封箱交接", "保管袋费用", "13800138000", "private.invalid",
                           "内部校对员", "蓝册", FACTS["place"], FACTS["signup"], wrong):
                self.assertNotIn(secret, prompt)
        for rejected in (wrong, changes["p1"], changes["p3"], changes["title"]):
            self.assertNotIn(rejected, json.dumps(result, ensure_ascii=False))

    def test_provider_errors_truncation_and_non_json_stop_at_one_request(self):
        private = "仅供排障的外部响应"
        for failure in (HTTPError("https://writer.invalid/", 429, private, {}, BytesIO()),
                        completion(private), completion(DRAFT, finish="length")):
            with self.subTest(failure=type(failure).__name__):
                self.send.reset_mock()
                self.send.side_effect = [failure]
                result = center.create(dict(WEB, readerQuestion=True), text_only=True)
                self.send.assert_called_once()
                self.assertEqual(result["provider"], "本地资料稿")
                self.assertEqual(result["guidance"]["club"]["source"], "material")
                self.assertTrue(result["guidance"]["interrupted"])
                self.assertNotIn(private, json.dumps(result, ensure_ascii=False))
                for rule in RULES:
                    self.assertEqual(result["copy"]["body"].count(rule), 1)
                self.assertNotIn(LEAD, result["copy"]["body"])

    def test_repair_timeout_retains_the_good_lead_and_locked_rules(self):
        wrong = "每人最多提交9件作品。"
        self.send.side_effect = [completion(dict(DRAFT, body=[LEAD, wrong, "@1"])), TimeoutError()]
        result = center.create(WEB, text_only=True)
        self.assertEqual(self.send.call_count, 2)
        self.assertTrue(result["guidance"]["interrupted"])
        self.assertEqual(result["guidance"]["club"]["omitted"], ["p2"])
        self.assertNotIn(wrong, result["copy"]["body"])
        for line in (LEAD, *RULES):
            self.assertEqual(result["copy"]["body"].count(line), 1, line)

    def test_missing_body_does_not_trigger_an_optional_question(self):
        answer = "相机由社团提供，不用自己带。"
        facts = dict(FACTS, name="摄影漫步", detail=answer + "\n沿着校园小径观察光影。")
        self.send.side_effect = [completion({"title": "没有正文的草稿"}),
                                 completion({"question": "相机要自己带吗？"})]
        result = center.create(dict(WEB, facts=facts, readerQuestion=True), text_only=True)
        self.assertEqual(self.send.call_count, 1)
        self.assertEqual(result["provider"], "本地资料稿")
        self.assertTrue(result["guidance"]["interrupted"])
        self.assertEqual(result["guidance"]["reader_question"]["calls"], 0)
        self.assertIn(answer, result["copy"]["body"])
        self.assertNotIn("没有正文的草稿", json.dumps(result, ensure_ascii=False))

    def test_valid_draft_can_request_a_separate_question_about_a_public_answer(self):
        answer = "相机由社团提供，无需自备。"
        question = "相机要自己带吗？"
        facts = dict(FACTS, name="摄影漫步",
                     detail="沿着校园小径观察光影。\n" + answer + "\n内部备注：备用机身放在蓝柜。")
        draft = dict(title="摄影漫步｜沿着小径找光", summary="沿着小径观察光影的变化。",
                     poster="小径上的树影", body=["把镜头对准小径上的光影。", "@1"])
        self.send.side_effect = [completion(draft), completion(dict(question=question))]
        result = center.create(dict(WEB, facts=facts, readerQuestion=True), text_only=True)
        self.assertEqual(result["guidance"]["draft_calls"], 1)
        self.assertTrue(result["guidance"]["reader_question"]["adopted"])
        self.assertIn(question + "**\n\n" + answer, result["copy"]["body"])
        first, extra = self.request_prompts()
        self.assertNotIn("蓝柜", first + extra)
        self.assertNotIn(FACTS["signup"], extra)
        self.assertEqual(json.loads(extra.splitlines()[-1])["答复原文"], answer)

    def test_relocation_notice_bypasses_the_configured_writer(self):
        move = "本周六借书地点从东馆改为南馆。"
        unchanged = "周日还书地点不变。"
        facts = dict(FACTS, mode="通知", name="图书借还通知", place="南馆", detail=move + unchanged)
        result = center.create(dict(WEB, facts=facts), text_only=True)
        self.send.assert_not_called()
        self.assertEqual(result["guidance"]["draft_calls"], 0)
        self.assertEqual(result["provider"], "本地资料稿")
        for line in (move, unchanged):
            self.assertEqual(result["copy"]["body"].count(line), 1)
        self.assertNotIn(FACTS["signup"], result["copy"]["body"])

    def test_provider_configuration_is_not_accepted_from_the_web_form(self):
        result = self.post(dict(WEB, baseUrl="https://other.invalid"), status=422)
        self.assertIn("启动时配置", result["error"])
        self.send.assert_not_called()
        self.assertFalse(list(self.root.iterdir()))

    def test_campus_extract_keeps_the_original_document_local(self):
        text = ("活动名称：叶脉书签征集\n主办方：校园阅读社\n活动内容：沿着叶脉描出书签的轮廓。\n"
                "内部安排：密封箱交接\n联系电话：13800138000")
        result = self.post(dict(text=text, ai=True, lineStrategy="campus"), path="/extract")
        self.assertEqual(result["name"], FACTS["name"])
        self.assertIn("叶脉", result["detail"])
        self.send.assert_not_called()

    def test_campus_protects_direct_clients_that_omit_or_disable_guided(self):
        facts = dict(FACTS, detail=FACTS["detail"] + "\n内部备注：密封箱交接")
        client = dict(JOB, facts=facts, ai=True, localWriter=False)
        self.send.side_effect = [completion(DRAFT), completion(DRAFT)]
        generated = self.post(client)
        preview = center.create(dict(client, guided=False), text_only=True)
        for result in (generated, preview):
            self.assertEqual(result["guidance"]["club"]["source"], "writer")
            self.assertTrue(result["guidance"]["club"]["verified"])
            self.assertIn(LEAD, result["copy"]["body"])
            self.assertNotIn("密封箱交接", result["copy"]["body"])
        first, second = self.request_prompts()
        self.assertEqual(first, second)
        self.assertNotIn("密封箱交接", first)
        self.assertNotIn(FACTS["signup"], first)
