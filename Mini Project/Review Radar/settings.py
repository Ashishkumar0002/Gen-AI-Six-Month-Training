"""Read configuration; import cloud SDKs only when processing is requested."""
import os
from pathlib import Path
from dotenv import load_dotenv

MISSING_CONFIG = "Please add API and endpoint in .env"

def get_settings():
    load_dotenv(Path(__file__).with_name(".env"))
    names = ("AZURE_AI_SERVICES_ENDPOINT", "AZURE_OPENAI_ENDPOINT",
             "AZURE_OPENAI_API_KEY", "AZURE_OPENAI_DEPLOYMENT")
    config = {key: os.getenv(key, "").strip() for key in names}
    config["AZURE_AI_LANGUAGE_KEY"] = (os.getenv("AZURE_AI_LANGUAGE_KEY", "").strip()
                                      or config["AZURE_OPENAI_API_KEY"])
    if not all(config.values()):
        raise ValueError(MISSING_CONFIG)
    if not all(config[key].startswith("https://") for key in
               ("AZURE_AI_SERVICES_ENDPOINT", "AZURE_OPENAI_ENDPOINT")):
        raise ValueError("Use HTTPS Azure endpoints in .env.")
    return config

def language_client(config):
    from azure.ai.textanalytics import TextAnalyticsClient
    from azure.core.credentials import AzureKeyCredential
    return TextAnalyticsClient(config["AZURE_AI_SERVICES_ENDPOINT"],
                               AzureKeyCredential(config["AZURE_AI_LANGUAGE_KEY"]))

def model_client(config):
    from openai import OpenAI
    endpoint = config["AZURE_OPENAI_ENDPOINT"].rstrip("/")
    return OpenAI(base_url=endpoint + "/openai/v1/", api_key=config["AZURE_OPENAI_API_KEY"], timeout=40)
