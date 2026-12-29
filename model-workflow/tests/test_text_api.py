"""Provider compatibility without real HTTP, a live credential, or a local checkpoint."""
import json
from unittest import TestCase
from unittest.mock import MagicMock, patch

from model import center, text_api


def config(**fields):
    cfg = dict(BASE_URL="https://example.invalid/v1/", MODEL="test", API_KEY="dummy-for-unit-test")
    cfg.update(fields)
    return {"XIAOXUAN_TEXT_" + k: v for k, v in cfg.items()}


def response(text='{"pick":1}', finish="stop"):
    return json.dumps(dict(choices=[dict(message=dict(content=text), finish_reason=finish)])).encode()


class Writer(TestCase):
    def test_empty_partial_and_unsafe_config(self):
        self.assertIsNone(text_api.ChatWriter.from_env({}))
        for fields in (dict(MODEL=""), dict(BASE_URL=""), dict(API_KEY=""), dict(JSON_MODE="yes"),
                       dict(API_KEY="bad\nkey"), dict(BASE_URL="http://example.invalid/v1"),
                       dict(BASE_URL="https://user:secret@example.invalid/v1"),
                       dict(BASE_URL="https://example.invalid/v1?token=something"),
                       dict(BASE_URL="https://example.invalid/v1/chat/completions")):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                text_api.ChatWriter.from_env(config(**fields))
        writer = text_api.ChatWriter.from_env(config(BASE_URL="http://127.0.0.1:8081/v1", API_KEY=""))
        self.assertTrue(writer.local)
        self.assertEqual(writer.url, "http://127.0.0.1:8081/v1/chat/completions")
        self.assertIsNone(text_api.NoRedirect().redirect_request(None, None, 302, "", {}, "https://example.invalid"))

    def test_offline_disables_both_services_even_with_env(self):
        with (patch.object(center, "TEXT_API", object()), patch.object(center.bailian, "KEY", "unused"),
              patch.object(text_api.ChatWriter, "from_env") as read, patch.object(center.bailian, "configure") as ask):
            center.configure_writers(True)
            self.assertIsNone(center.TEXT_API)
            self.assertFalse(center.bailian.enabled())
            read.assert_not_called()
            ask.assert_not_called()

    def test_compatible_writer_has_no_vendor_options(self):
        for mode in ("0", "1"):
            w = text_api.ChatWriter.from_env(config(JSON_MODE=mode))
            self.assertNotIn(w.key, repr(w))
            with patch.object(text_api, "build_opener") as build:
                send = build.return_value.open
                send.return_value.__enter__.return_value.read.return_value = response()
                self.assertEqual(text_api.decode(w("请挑一句")), {"pick":1})
                send.assert_called_once()
                request = send.call_args.args[0]
                self.assertEqual(request.full_url, "https://example.invalid/v1/chat/completions")
                self.assertEqual(request.get_header("Authorization"), "Bearer " + w.key)
                body = json.loads(request.data)
                self.assertNotIn(w.key, str(body))
                self.assertEqual(body["messages"][-1]["content"], "请挑一句")
                self.assertEqual(set(body), {"model","messages"} | ({"response_format"} if mode == "1" else set()))
                if mode == "1":
                    self.assertEqual(body["response_format"], {"type":"json_object"})

    def test_bad_provider_responses_fail_without_retry_or_sensitive_details(self):
        w = text_api.ChatWriter.from_env(config())
        for raw in (response(finish="length"), response("   "), response({"pick":1}), b'{"choices":[]}',
                    b'{"choices":null}', b'confidential', b'x' * (text_api.MAX_RESPONSE + 1),
                    OSError("confidential " + w.key)):
            with patch.object(text_api, "build_opener") as build:
                send = build.return_value.open
                if isinstance(raw, OSError):
                    send.side_effect = raw
                else:
                    send.return_value.__enter__.return_value.read.return_value = raw
                with self.assertRaises(ValueError) as caught:
                    w("confidential")
                self.assertNotIn(w.key, str(caught.exception))
                self.assertNotIn("confidential", str(caught.exception))
                send.assert_called_once()

    def test_strict_object_and_numbered_selection(self):
        for invalid in ("[]", '{"a":1,"a":2}', '{"a":{"x":2,"x":1}}', '{"a":NaN}', '说明 {"pick":1}'):
            with self.assertRaises(ValueError):
                text_api.decode(invalid)
        with patch.object(center, "TEXT_API", MagicMock(return_value='{"pick":1,"pick":2}')):
            # Opening selectors must see the raw response to reject duplicate keys.
            self.assertEqual(center.ask(center.opening.INSTRUCTION), '{"pick":1,"pick":2}')
            with self.assertRaises(ValueError):
                center.ask("拟稿")
