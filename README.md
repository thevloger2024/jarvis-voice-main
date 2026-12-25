---
tags:
  - text-to-speech
  - voice
  - integration
  - heygen
  - jarvis
---

# JARVIS — Optional HeyGen Multilingual Voice Module

This is an **optional external cloud-TTS adapter** for the owner-selected JARVIS voice. It is separate from VoiceKit's offline-only provider interface and is **not wired into the JARVIS Android Main Assistant**.

## What it does

- Sends AI-generated text to HeyGen's speech API with the exact configured voice ID and caller-selected language tag.
- Returns HeyGen's HTTPS audio URL, duration, generated language and request ID.
- Fails closed unless both cloud-TTS and external-text approval are enabled.
- Never changes the selected voice, translates text, or falls back to another voice/provider.
- Does not store or download the generated audio URL.

## Setup in a trusted backend only

Install the Python package into a trusted backend. Set these values in the backend's secret manager or environment (not in a public repository, Android APK, browser, or AI prompt):

```text
HEYGEN_API_KEY=<your HeyGen API key>
JARVIS_HEYGEN_VOICE_ID=<your private JARVIS voice ID>
JARVIS_ALLOW_HEYGEN_CLOUD_TTS=1
JARVIS_ALLOW_EXTERNAL_TEXT=1
```

Both final flags are deliberate consent gates. Leave either unset or set to `0` to keep the provider disabled. The exact private voice ID is not embedded in this module or Git.

## Example

```python
from jarvis_voice.providers.heygen_cloud import HeyGenCloudVoice

voice = HeyGenCloudVoice.from_environment()
status = voice.status()
if not status.ready:
    raise RuntimeError(status.message)

# The AI must already have generated the response in the desired language.
result = voice.synthesize("नमस्ते! मैं JARVIS हूँ।", language="hi")
print(result.audio_url)  # Hand to the calling app's secure audio player.
```

Pass a lowercase ISO 639-1 base language code such as `hi`, `en`, or `ta`; regional tags such as `en-IN` are not accepted by this adapter. Supported language capability depends on the selected voice and HeyGen engine. The module performs speech synthesis only; it does not translate the AI's text.

## Repository contents

This package contains integration source code and tests only. It does **not** contain voice weights, source recordings, generated audio, a HeyGen API key, or the private voice ID. It is not a standalone speech model.

## Important JARVIS boundary

- Current JARVIS Android Main Assistant remains local/offline-only and continues to use its approved local voice pipeline. No Android `INTERNET` permission, app wiring or default voice change is part of this package.
- Do not pass private chat, credentials, personal information or sensitive content unless separately reviewed and explicitly approved for transmission to HeyGen.
- Keep the API key server-side. Never place it in Android/client code.
- Google AI Studio instructions remain ON HOLD under the project's existing eligibility rule.
- HeyGen API usage may consume workspace quota/credits and is subject to provider limits and terms.

## Tests

The unit tests use a fake HTTP transport and make no real HeyGen requests:

```bash
python -m unittest discover -s tests -v
```
