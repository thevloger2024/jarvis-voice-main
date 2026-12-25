import json
import unittest
import urllib.error

from jarvis_voice.providers.heygen_cloud import (
    HeyGenCloudConfig,
    HeyGenCloudDisabledError,
    HeyGenCloudError,
    HeyGenCloudVoice,
)


class FakeResponse:
    def __init__(self, body, *, status=200, headers=None):
        self._body = json.dumps(body).encode("utf-8")
        self.status = status
        self.headers = headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self._body


class HeyGenCloudVoiceTests(unittest.TestCase):
    def ready_config(self, **overrides):
        values = dict(
            api_key="test-only-key",
            voice_id="test-private-voice",
            allow_cloud_tts=True,
            allow_external_text=True,
        )
        values.update(overrides)
        return HeyGenCloudConfig(**values)

    def test_disabled_by_default_and_does_not_call_network(self):
        called = []
        client = HeyGenCloudVoice(
            HeyGenCloudConfig(),
            opener=lambda *_a, **_k: called.append(True),
        )
        self.assertFalse(client.status().ready)
        with self.assertRaises(HeyGenCloudDisabledError):
            client.synthesize("नमस्ते", language="hi")
        self.assertEqual(called, [])

    def test_external_text_consent_is_required(self):
        client = HeyGenCloudVoice(
            self.ready_config(allow_external_text=False),
            opener=lambda *_a, **_k: self.fail("network must not be called"),
        )
        with self.assertRaises(HeyGenCloudDisabledError):
            client.synthesize("Hello", language="en")

    def test_sends_same_selected_voice_and_requested_language(self):
        captured = {}

        def opener(request, timeout):
            captured["url"] = request.full_url
            captured["headers"] = dict(request.header_items())
            captured["payload"] = json.loads(request.data.decode("utf-8"))
            captured["timeout"] = timeout
            return FakeResponse(
                {"data": {"audio_url": "https://files.heygen.com/audio/sample.wav", "duration": 2.5}},
                headers={"Content-Language": "hi", "X-Request-Id": "req-test"},
            )

        client = HeyGenCloudVoice(self.ready_config(), opener=opener)
        result = client.synthesize("नमस्ते दुनिया", language="hi")
        self.assertEqual(captured["payload"]["voice_id"], "test-private-voice")
        self.assertEqual(captured["payload"]["language"], "hi")
        self.assertEqual(captured["payload"]["text"], "नमस्ते दुनिया")
        self.assertIn("x-api-key", {key.lower() for key in captured["headers"]})
        self.assertEqual(result.duration_seconds, 2.5)
        self.assertEqual(result.generated_language, "hi")
        self.assertEqual(result.request_id, "req-test")

    def test_language_mismatch_is_rejected(self):
        client = HeyGenCloudVoice(
            self.ready_config(),
            opener=lambda *_a, **_k: FakeResponse(
                {"data": {"audio_url": "https://files.heygen.com/audio/a.wav"}},
                headers={"Content-Language": "fr"},
            ),
        )
        with self.assertRaises(HeyGenCloudError):
            client.synthesize("नमस्ते", language="hi")

    def test_insecure_audio_url_is_rejected(self):
        client = HeyGenCloudVoice(
            self.ready_config(),
            opener=lambda *_a, **_k: FakeResponse(
                {"data": {"audio_url": "http://not-https.example/a.wav"}}
            ),
        )
        with self.assertRaises(HeyGenCloudError):
            client.synthesize("Hello", language="en")

    def test_invalid_language_and_empty_text_rejected_before_network(self):
        client = HeyGenCloudVoice(
            self.ready_config(),
            opener=lambda *_a, **_k: self.fail("network must not be called"),
        )
        with self.assertRaises(ValueError):
            client.synthesize(" ", language="en")
        with self.assertRaises(ValueError):
            client.synthesize("Hello", language="bad tag")
        with self.assertRaises(ValueError):
            client.synthesize("Hello", language="en-IN")

    def test_http_error_is_reported_without_retry(self):
        calls = []

        def opener(*_a, **_k):
            calls.append(1)
            raise urllib.error.HTTPError(
                "https://api.heygen.com", 429, "rate limited", {}, None
            )

        client = HeyGenCloudVoice(self.ready_config(), opener=opener)
        with self.assertRaisesRegex(HeyGenCloudError, "HTTP 429"):
            client.synthesize("Hello", language="en")
        self.assertEqual(len(calls), 1)

    def test_environment_config_requires_both_flags(self):
        client = HeyGenCloudVoice.from_environment(
            environment={
                "HEYGEN_API_KEY": "test-key",
                "JARVIS_HEYGEN_VOICE_ID": "private-id",
                "JARVIS_ALLOW_HEYGEN_CLOUD_TTS": "1",
            }
        )
        self.assertFalse(client.status().ready)


if __name__ == "__main__":
    unittest.main()
