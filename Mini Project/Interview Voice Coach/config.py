"""Read only this project's configuration, and only when Live mode is used."""
from pathlib import Path
from dataclasses import dataclass
import os

ROOT = Path(__file__).resolve().parent
MISSING_MESSAGE = "Please add API and endpoint in .env"

@dataclass(frozen=True)
class Settings:
    endpoint: str
    key: str
    deployment: str
    region: str
    speech_key: str

def load_settings(require_speech=True):
    # No .env file is needed for the offline practice room.
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env", override=False)

    def value(name):
        return os.getenv(name, "").strip()

    endpoint = value("AZURE_OPENAI_ENDPOINT")
    key = value("AZURE_OPENAI_API_KEY")
    deployment = value("AZURE_OPENAI_DEPLOYMENT")
    region = value("AZURE_SPEECH_REGION")
    speech_key = value("AZURE_SPEECH_KEY") or key
    required = [endpoint, key, deployment]
    if require_speech:
        required.extend([region, speech_key])
    if any(not item or "<" in item or item.startswith("your-") for item in required):
        raise ValueError(MISSING_MESSAGE)
    # Reject a typo or non-Azure endpoint before sending the user's answer.
    from urllib.parse import urlsplit
    parts = urlsplit(endpoint)
    if (parts.scheme != "https" or not parts.hostname or
        not parts.hostname.endswith(".openai.azure.com") or
        parts.username or parts.password or parts.query or parts.fragment or
        parts.path.rstrip("/")):
        raise ValueError("Use the HTTPS Azure OpenAI resource endpoint in .env.")
    if require_speech and (not region.isalnum() or region != region.lower()):
        raise ValueError("Use a lowercase Azure Speech region, e.g. eastus2.")
    return Settings(endpoint.rstrip("/"), key, deployment, region, speech_key)
