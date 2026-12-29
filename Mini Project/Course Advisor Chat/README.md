# BrightPath Course Advisor Chat (M1)

A beginner-level portfolio project following the [AI Projects Handbook by Raushan Ranjan](https://raushan1107.github.io/AI-Projects-Handbook-Azure/projects/mini-01-course-advisor.html). BrightPath and its catalogue are fictional examples.

## Problem and features

Students can get concise recommendations based on their skills and goals. The catalogue supplies course names, prerequisites, fees and dates. The app streams model replies, remembers up to ten exchanges per browser session, provides a thinking-effort control and displays actual token usage. No database or agent is needed.

## Architecture

Browser -> Streamlit (app.py) -> advisor.py -> Microsoft Foundry Azure OpenAI v1 Responses API.
Local JSON catalogue and prompt supply context. The private .env supplies settings. The API receives limited dialogue history with store=False; this does not promise zero provider retention. Do not enter personal details.

## Setup on Windows

Open this folder in VS Code. Use Python 3.11+ (3.12 recommended).

    python -m venv .venv
    .venv\Scripts\python.exe -m pip install -r requirements.txt

Copy .env.example to .env if no .env exists. Privately fill in your HTTPS Azure endpoint, API key and exact deployment name. Do not share keys. Set REASONING_EFFORT=low for a compatible reasoning model, or leave blank for non-reasoning models.

    .venv\Scripts\python.exe check_connection.py
    .venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1

The connection check and chat may incur Azure charges. Do not run them before checking your quota and cost settings. No subscription or deployment is created by this project.

## Offline tests

    .venv\Scripts\python.exe -m unittest discover -s tests -v

These tests exercise catalogue grounding, configuration safety, bounded history, stream events and token usage with a mock model, without sending a request to Azure. The handbook's live test cases need your configured deployment: greeting; BCom data role; GenAI without coding; unsupported discount/course; off-topic request; personal data; prompt disclosure.

## What I learned

- [Write in your own words: why the model needs conversation history.]
- [Explain why prompt grounding is sufficient for this small catalogue.]
- [Explain why output tokens are capped and keys stay out of Git.]

No deployment or publishing is performed automatically.
