# Security and privacy

- Keep `HEYGEN_API_KEY` and `JARVIS_HEYGEN_VOICE_ID` only in a trusted backend secret manager or protected environment variables.
- Never put keys or private voice IDs in Git, Hugging Face model files, Android assets, browser code, logs, prompts, or screenshots.
- Keep `JARVIS_ALLOW_HEYGEN_CLOUD_TTS` and `JARVIS_ALLOW_EXTERNAL_TEXT` disabled unless the owner explicitly approves both cloud speech generation and sending response text to HeyGen.
- The adapter does not retry failed generation requests automatically, does not translate text, and does not switch to a different voice.
- Review outgoing text before enabling cloud TTS. Do not send private conversations, credentials, or sensitive personal information.
- This package contains no voice recording or voice model weights.
- A real-person voice may only be used with that speaker's explicit permission.
