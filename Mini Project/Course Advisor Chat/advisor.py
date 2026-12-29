"""AI logic only: settings, catalogue grounding, streaming and friendly errors."""
import json
import os
import re
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from openai import (
    APIConnectionError, AuthenticationError, BadRequestError,
    NotFoundError, OpenAI, RateLimitError,
)

HERE = Path(__file__).resolve().parent
MAX_TURNS = 10
MAX_INPUT_CHARS = 3000
EFFORTS = ["low", "medium", "high"]


def get_settings() -> dict:
    """Check configuration before making a network request."""
    load_dotenv(HERE / ".env", override=False)
    names = {
        "endpoint": "AZURE_OPENAI_ENDPOINT",
        "api_key": "AZURE_OPENAI_API_KEY",
        "deployment": "AZURE_OPENAI_DEPLOYMENT",
    }
    settings = {key: os.getenv(name, "").strip() for key, name in names.items()}
    missing = [
        names[key] for key, value in settings.items()
        if not value or "<" in value or ">" in value
    ]
    if missing:
        raise RuntimeError("Fill in these settings privately in .env: " + ", ".join(missing))
    # Do not accidentally send the Azure secret to an unrelated host.
    address = urlparse(settings["endpoint"])
    host = address.hostname or ""
    if (
        address.scheme != "https" or
        not host.endswith((".openai.azure.com", ".services.ai.azure.com")) or
        address.username or address.password or address.query or address.fragment or
        address.path.rstrip("/") not in ("", "/openai/v1")
    ):
        raise RuntimeError("Use the HTTPS Azure Foundry resource endpoint in .env.")
    return settings


def default_effort() -> str:
    load_dotenv(HERE / ".env", override=False)
    return os.getenv("REASONING_EFFORT", "").strip()


def reasoning_options(effort: str) -> dict:
    """Older models reject reasoning settings, so omit the key if blank."""
    if effort and effort not in EFFORTS:
        raise RuntimeError("REASONING_EFFORT must be low, medium, high or blank.")
    return {"reasoning": {"effort": effort}} if effort else {}


def create_client(settings: dict) -> OpenAI:
    """Use the standard SDK with Foundry's v1 Responses endpoint."""
    base = settings["endpoint"].rstrip("/")
    if not base.endswith("/openai/v1"):
        base += "/openai/v1"
    return OpenAI(base_url=base + "/", api_key=settings["api_key"],
                  timeout=60.0, max_retries=0)


def build_instructions() -> str:
    """For eight courses, prompt grounding is simpler than a search index."""
    template = (HERE / "prompts" / "system_prompt.md").read_text(encoding="utf-8")
    courses = json.loads((HERE / "data" / "courses.json").read_text(encoding="utf-8"))
    lines = [
        f"- {c['name']} | duration: {c['duration']} | mode: {c['mode']} | "
        f"fee INR {c['fee_inr']:,} | prerequisites: {c['prerequisites']} | "
        f"outcome: {c['outcome']} | next batch: {c['next_batch']}"
        for c in courses
    ]
    if "{{COURSE_CATALOGUE}}" not in template:
        raise RuntimeError("The system prompt is missing its catalogue placeholder.")
    return template.replace("{{COURSE_CATALOGUE}}", "\n".join(lines))


def contains_obvious_personal_details(text: str) -> bool:
    """Block likely phone/ID numbers and emails locally before the API call."""
    return bool(re.search(r"\b(?:\d[ -]?){10,12}\b|\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", text))


def stream_reply(client: OpenAI, deployment: str, instructions: str,
                 history: list[dict], effort: str, usage: dict):
    """Yield text deltas and record the provider's actual token counts."""
    recent = history[-(MAX_TURNS * 2):]
    # Start with a student message if the oldest retained turn is incomplete.
    if recent and recent[0]["role"] == "assistant":
        recent = recent[1:]
    stream = client.responses.create(
        model=deployment,
        instructions=instructions,
        input=recent,
        max_output_tokens=4000,
        store=False,
        stream=True,
        **reasoning_options(effort),
    )
    finished = False
    try:
        for event in stream:
            if event.type == "response.output_text.delta":
                yield event.delta
            elif event.type in ("response.completed", "response.incomplete"):
                info = event.response.usage
                if info is not None:
                    details = getattr(info, "output_tokens_details", None)
                    usage.update(input=info.input_tokens, output=info.output_tokens,
                                 total=info.total_tokens,
                                 thinking=getattr(details, "reasoning_tokens", 0) or 0)
                if event.type == "response.incomplete":
                    yield "\n\n*The answer ended early. Please ask a shorter question.*"
                finished = True
            elif event.type in ("response.failed", "error"):
                raise RuntimeError("The model could not finish its reply.")
        if not finished:
            raise RuntimeError("The response stream ended unexpectedly.")
    finally:
        close = getattr(stream, "close", None)
        if callable(close):
            close()


def friendly_error(exc: Exception) -> str:
    """Never expose raw API error bodies, which can include private details."""
    if isinstance(exc, AuthenticationError):
        return "Key rejected (401). Verify AZURE_OPENAI_API_KEY in .env."
    if isinstance(exc, NotFoundError):
        return "Not found (404). Check the resource endpoint and deployment name."
    if isinstance(exc, RateLimitError):
        return "Rate limit (429). Wait and check the deployment quota."
    if isinstance(exc, APIConnectionError):
        return "Cannot reach Azure. Check connectivity and the resource endpoint."
    if isinstance(exc, BadRequestError):
        if "content_filter" in str(exc).lower():
            return "The content filter blocked this request. Rephrase your question."
        return "Request rejected (400). Check model compatibility and reasoning effort."
    return "The reply failed. Check the configuration and try again."
