"""Explicitly opt-in HeyGen cloud TTS adapter for the selected JARVIS voice.

This adapter is intentionally separate from VoiceKit's offline-only backends.
It never runs unless both cloud-TTS and external-text consent flags are true.
It returns HeyGen's HTTPS audio URL; the caller controls playback and retention.
"""
from __future__ import annotations

import json
import math
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Callable, Mapping

API_URL = "https://api.heygen.com/v3/models/audio/tts"
DEFAULT_MODEL = "heygen-voice-1"
_LANGUAGE_RE = re.compile(r"^[a-z]{2}$")


class HeyGenCloudError(RuntimeError):
    """Cloud provider returned an error or invalid response."""


class HeyGenCloudDisabledError(HeyGenCloudError):
    """Cloud TTS is disabled or external-text consent is missing."""


@dataclass(frozen=True, slots=True)
class HeyGenCloudConfig:
    api_key: str | None = None
    voice_id: str | None = None
    allow_cloud_tts: bool = False
    allow_external_text: bool = False
    model: str = DEFAULT_MODEL
    timeout_seconds: float = 30.0
    max_text_chars: int = 5000


@dataclass(frozen=True, slots=True)
class HeyGenCloudStatus:
    ready: bool
    provider: str
    cloud_provider: bool
    voice_id_configured: bool
    message: str


@dataclass(frozen=True, slots=True)
class HeyGenSpeechResult:
    audio_url: str
    duration_seconds: float | None
    requested_language: str
    generated_language: str | None
    voice_id: str
    request_id: str | None


class HeyGenCloudVoice:
    """Optional cloud TTS client. Do not attach this to JARVIS's offline default."""

    def __init__(
        self,
        config: HeyGenCloudConfig,
        *,
        opener: Callable[..., object] | None = None,
    ) -> None:
        self._config = config
        self._opener = opener or urllib.request.urlopen
        if config.timeout_seconds <= 0 or not math.isfinite(config.timeout_seconds):
            raise ValueError("timeout_seconds must be finite and positive")
        if config.max_text_chars <= 0:
            raise ValueError("max_text_chars must be positive")
        if config.model not in {"heygen-voice-1", "heygen-voice-1-turbo", "heygen-voice-1-turbo-free"}:
            raise ValueError("unsupported HeyGen speech model")

    @classmethod
    def from_environment(
        cls,
        *,
        environment: Mapping[str, str] | None = None,
        opener: Callable[..., object] | None = None,
    ) -> "HeyGenCloudVoice":
        """Load secrets/config from a secure backend environment, never source code."""
        env = os.environ if environment is None else environment
        return cls(
            HeyGenCloudConfig(
                api_key=env.get("HEYGEN_API_KEY"),
                voice_id=env.get("JARVIS_HEYGEN_VOICE_ID"),
                allow_cloud_tts=env.get("JARVIS_ALLOW_HEYGEN_CLOUD_TTS") == "1",
                allow_external_text=env.get("JARVIS_ALLOW_EXTERNAL_TEXT") == "1",
            ),
            opener=opener,
        )

    def status(self) -> HeyGenCloudStatus:
        c = self._config
        if not c.allow_cloud_tts:
            message = "Disabled: explicit cloud-TTS opt-in is missing."
        elif not c.allow_external_text:
            message = "Disabled: explicit approval to send response text to HeyGen is missing."
        elif not c.api_key or not c.voice_id:
            message = "Blocked: secure HeyGen API key or selected voice ID is not configured."
        else:
            message = "Configured; live language/voice compatibility is checked by HeyGen per request."
        ready = bool(c.allow_cloud_tts and c.allow_external_text and c.api_key and c.voice_id)
        return HeyGenCloudStatus(
            ready=ready,
            provider="heygen-cloud-tts",
            cloud_provider=True,
            voice_id_configured=bool(c.voice_id),
            message=message,
        )

    def synthesize(self, text: str, *, language: str) -> HeyGenSpeechResult:
        """Generate speech in the supplied language; this method does not translate."""
        status = self.status()
        if not status.ready:
            raise HeyGenCloudDisabledError(status.message)
        if not isinstance(text, str) or not text.strip():
            raise ValueError("text must be a non-empty string")
        if len(text) > self._config.max_text_chars:
            raise ValueError(f"text exceeds {self._config.max_text_chars} characters")
        if not isinstance(language, str) or not _LANGUAGE_RE.fullmatch(language):
            raise ValueError("language must be a lowercase ISO 639-1 code, e.g. hi or en")

        payload = {
            "voice_id": self._config.voice_id,
            "text": text,
            "language": language,
            "model": self._config.model,
        }
        request = urllib.request.Request(
            API_URL,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "X-Api-Key": str(self._config.api_key),
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )
        try:
            response = self._opener(request, timeout=self._config.timeout_seconds)
            with response as http_response:  # type: ignore[attr-defined]
                status_code = getattr(http_response, "status", 200)
                raw = http_response.read()
                headers = http_response.headers
        except urllib.error.HTTPError as exc:
            # Do not retry automatically: a retry could trigger a second paid generation.
            detail = ""
            try:
                parsed = json.loads(exc.read().decode("utf-8"))
                detail = str(parsed.get("error", {}).get("message", ""))[:300]
            except Exception:
                detail = ""
            raise HeyGenCloudError(f"HeyGen HTTP {exc.code}: {detail or 'request failed'}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise HeyGenCloudError(f"HeyGen network request failed: {type(exc).__name__}") from exc

        if status_code < 200 or status_code >= 300:
            raise HeyGenCloudError(f"HeyGen returned HTTP {status_code}")
        try:
            body = json.loads(raw.decode("utf-8"))
            data = body["data"]
            audio_url = data["audio_url"]
        except (UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError) as exc:
            raise HeyGenCloudError("HeyGen returned an invalid speech response") from exc

        if not isinstance(audio_url, str) or not audio_url.startswith("https://"):
            raise HeyGenCloudError("HeyGen returned a non-HTTPS or invalid audio URL")

        duration = data.get("duration")
        if duration is not None:
            try:
                duration = float(duration)
            except (TypeError, ValueError) as exc:
                raise HeyGenCloudError("HeyGen returned an invalid audio duration") from exc
            if not math.isfinite(duration) or duration <= 0:
                raise HeyGenCloudError("HeyGen returned an invalid audio duration")

        generated_language = headers.get("Content-Language") if headers else None
        if generated_language:
            requested_base = language.split("-", 1)[0].lower()
            generated_base = generated_language.split("-", 1)[0].lower()
            if requested_base != generated_base:
                raise HeyGenCloudError(
                    f"Requested language {language}, but provider reports {generated_language}; audio rejected."
                )

        return HeyGenSpeechResult(
            audio_url=audio_url,
            duration_seconds=duration,
            requested_language=language,
            generated_language=generated_language,
            voice_id=str(self._config.voice_id),
            request_id=headers.get("X-Request-Id") if headers else None,
        )
