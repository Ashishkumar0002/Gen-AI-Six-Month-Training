# M4 — Interview Voice Coach

A Streamlit interview practice tool that supports spoken or typed answers, measures delivery and provides structured coaching.

## What it does
- Choose from 12 interview questions for 3 entry-level or career-transition roles.
- No fake AI runs when configuration is absent; the app stops with the requested missing-config warning. A deterministic mock rubric is kept only for offline tests.
- Azure mode uses Azure Speech neural voices (Indian English), browser recording as 16 kHz/16-bit/mono WAV, continuous event-driven transcription, real duration/word-rate metrics, and structured Azure OpenAI feedback. Synthesised questions are cached per browser session.
- Typing works without recording too. It does not invent speech tempo or audio duration.

## Run (without Azure costs)
Development check on this Windows laptop: Python 3.14.0 and Azure Speech SDK 1.53.2 successfully import. Check SDK compatibility with your own Python version if installing elsewhere. Real synthesis/transcription is not verified without credentials and explicit usage approval.
From PowerShell in this project folder:
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```
Without configuration, the UI stops with **Please add API and endpoint in .env** and never runs fake AI. If the Speech SDK is unavailable for your Python version, install the other four requirements first, and use typing with a properly configured Azure endpoint until a supported isolated environment is available.

## Configure Azure only when you are ready
Copy `.env.example` to `.env` yourself. Set your own Azure OpenAI endpoint and deployment and your Speech region/key. Never share real credentials. The app displays **Please add API and endpoint in .env** if required settings are missing. The user must consent to usage and click a specific speech/coaching action for an external request. Azure may charge for each request. Use synthetic or permissioned practice data only.

## Tests
```powershell
python -m unittest discover -s tests -v
```
Tests exercise offline metrics, WAV validation, mocked synthesis/transcription and structured feedback. No real API, microphone, personal data, or resource creation is required. The real cloud path is not verified without valid service configuration and separately authorised usage.

## Privacy and limitations
No audio is saved permanently by the app. Recognition makes a short-lived synthetic/user-selected WAV file because the SDK requires a filename, then removes that temporary file. Feedback and question audio are retained in session memory only. Do not upload interview recordings or text containing personal information. The offline test-only rubric simply looks for wording signals; STAR is not suitable for every question. Coaching is not hiring advice or a real interview rating. The prompt explicitly forbids accent comments and invented candidate accomplishments.

