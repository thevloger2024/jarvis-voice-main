# Testing the JARVIS HeyGen source package

These are local unit tests. They use a fake HTTP transport, make no real HeyGen requests, and require no API key or voice ID.

## Requirements

- Python 3.11 or newer
- No third-party Python dependencies for the unit tests

## Windows PowerShell

Open PowerShell in the cloned repository directory and run:

```powershell
python --version
python -m unittest discover -s tests -v
```

A virtual environment is optional. To create one inside the repository:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Expected result: `Ran 8 tests` followed by `OK`.

## macOS / Linux

```bash
python3 -m unittest discover -s tests -v
```

## What these tests verify

- Cloud TTS is disabled by default.
- External-text approval is required.
- The configured voice ID and requested language are passed unchanged.
- Empty text, invalid language tags, insecure audio URLs, provider language mismatches, and HTTP errors are rejected.
- HTTP errors are not automatically retried.

## What these tests do not verify

They do not verify a real HeyGen account, live voice availability, API quota, generated speech quality, audio playback, offline synthesis, or Android integration. Do not put API keys, private voice IDs, recordings, or unlock keys in this repository. A real person's voice may only be used with that speaker's explicit permission.
