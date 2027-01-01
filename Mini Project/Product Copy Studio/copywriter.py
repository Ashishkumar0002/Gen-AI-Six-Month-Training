"""Azure v1 Responses API, free-text prompt comparison and typed JSON."""
import csv
import json
import os
from pathlib import Path
from urllib.parse import urlparse

from schema import ProductListing, check_listing
from pydantic import ValidationError
from dotenv import dotenv_values
from openai import (
    APIConnectionError, AuthenticationError, BadRequestError,
    NotFoundError, OpenAI, RateLimitError,
)

HERE = Path(__file__).resolve().parent
EFFORTS = ["low", "medium", "high"]
CONFIG_GUIDANCE = "Please configure your API key and endpoint in the .env file."


class ConfigurationError(RuntimeError):
    """A safe, user-facing configuration validation message."""


def config_value(name: str, file_settings: dict) -> str:
    # Explicit process environment settings take precedence. Values from .env
    # are not copied into os.environ, so edits take effect on a later rerun.
    return os.getenv(name, file_settings.get(name) or "").strip()


def get_settings() -> dict:
    """Check configuration before making a network request."""
    file_settings = dotenv_values(HERE / ".env")
    names = {
        "endpoint": "AZURE_OPENAI_ENDPOINT",
        "api_key": "AZURE_OPENAI_API_KEY",
        "deployment": "AZURE_OPENAI_DEPLOYMENT",
    }
    settings = {key: config_value(name, file_settings) for key, name in names.items()}
    missing = [
        names[key] for key, value in settings.items()
        if (
            not value or "<" in value or ">" in value
            or value.lower() in {"your_api_key", "your-api-key", "change_me",
                                 "changeme", "replace_me", "replace-me", "placeholder"}
        )
    ]
    if missing:
        raise ConfigurationError(CONFIG_GUIDANCE + " Missing settings: " + ", ".join(missing))
    # Do not accidentally send the Azure secret to an unrelated host.
    address = urlparse(settings["endpoint"])
    host = address.hostname or ""
    if (
        address.scheme != "https" or
        not host.endswith((".openai.azure.com", ".services.ai.azure.com")) or
        address.username or address.password or address.query or address.fragment or
        address.path.rstrip("/") not in ("", "/openai/v1")
    ):
        raise ConfigurationError(CONFIG_GUIDANCE + " Use the HTTPS Azure Foundry resource endpoint.")
    return settings


def default_effort() -> str:
    return config_value("REASONING_EFFORT", dotenv_values(HERE / ".env"))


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



LEVELS = {1: "Basic request", 2: "Role and rules", 3: "Role, rules and examples"}


def load_products() -> list[dict]:
    with (HERE / "data" / "products.csv").open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def product_facts(product: dict) -> str:
    # Exclude price from the prompt; it is not permitted in generated copy.
    labels = {"name": "Product name", "category": "Category", "material": "Material",
              "dimensions": "Size", "features": "Key features", "audience": "Made for"}
    return "\n".join(f"{label}: {product[key]}" for key, label in labels.items())


def brand_voice() -> str:
    return (HERE / "prompts" / "brand_voice.md").read_text(encoding="utf-8")


def few_shot_messages() -> list[dict]:
    examples = json.loads((HERE / "prompts" / "examples.json").read_text(encoding="utf-8"))
    messages = []
    for example in examples:
        messages.extend([
            {"role": "user", "content": example["facts"]},
            {"role": "assistant", "content": json.dumps(example["listing"], ensure_ascii=False)},
        ])
    return messages


def write_copy(client, deployment: str, product: dict, level: int) -> tuple[str, int]:
    if level == 1:
        request = {"input": f"Write a product description for {product['name']}."}
    elif level == 2:
        request = {"instructions": brand_voice(), "input": product_facts(product)}
    elif level == 3:
        request = {"instructions": brand_voice(), "input": few_shot_messages() + [
            {"role": "user", "content": product_facts(product)}]}
    else:
        raise ValueError("Unknown prompt level.")
    response = client.responses.create(model=deployment, max_output_tokens=2000,
        store=False, **request, **reasoning_options(default_effort()))
    if not response.output_text:
        raise ValueError("Empty model response.")
    return response.output_text, response.usage.total_tokens if response.usage else 0


def generate_listing(client, deployment: str, product: dict) -> tuple[ProductListing, int]:
    response = client.responses.parse(
        model=deployment, instructions=brand_voice(),
        input=few_shot_messages() + [{"role": "user", "content": product_facts(product)}],
        text_format=ProductListing, max_output_tokens=2500, store=False,
        **reasoning_options(default_effort()),
    )
    if response.output_parsed is None:
        raise ValueError("No structured listing returned.")
    return response.output_parsed, response.usage.total_tokens if response.usage else 0


def batch_listings(client, deployment: str, products: list[dict], on_progress=None):
    """One failure is recorded, not allowed to destroy the rest of the batch."""
    results, total = [], 0
    for index, product in enumerate(products, 1):
        try:
            listing, tokens = generate_listing(client, deployment, product)
            total += tokens
            results.append({"sku": product["sku"], "listing": listing.model_dump(),
                            "issues": check_listing(listing, product)})
        except Exception as exc:
            results.append({"sku": product["sku"], "error": friendly_error(exc)})
        if on_progress:
            on_progress(index, len(products), product)
    return results, total


def friendly_error(exc: Exception) -> str:
    """Never expose raw API error bodies, which can include private details."""
    if isinstance(exc, (ValidationError, ValueError)):
        return 'The model could not produce a complete schema-valid listing.'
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
    return "The listing request failed. Check the configuration and try again."

