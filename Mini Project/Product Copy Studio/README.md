# ShopNest Product Copy Studio (M2)

Built from the [M2 handbook specification](https://raushan1107.github.io/AI-Projects-Handbook-Azure/projects/mini-02-product-copy.html). ShopNest and its product data are fictional. Compare basic, rules-based, and few-shot prompts; use Pydantic structured outputs through Azure Foundry v1 Responses; check brand rules; export six products to JSON.

## Run locally
Use Python 3.11+ (3.12 recommended). In VS Code open this folder:

    python -m venv .venv
    .venv\Scripts\python.exe -m pip install -r requirements.txt
    .venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1

Enter your existing M1 Azure deployment values privately in this project's .env. Do not share secrets. An actual model request uses Azure quota. Prompt Lab makes three calls, a listing one, batch export six.

## Architecture
Streamlit -> copywriter.py -> Azure Responses API. CSV provides facts, brand_voice.md sets rules, examples.json demonstrates style, schema.py validates shape and flags business issues. Human review comes before any publication.

## Test without credentials
    .venv\Scripts\python.exe -m unittest discover -s tests -v

## Optional CLI export
    .venv\Scripts\python.exe generate_all.py --confirm

The command makes six model requests, so run only after reviewing quota. Generated output is ignored by Git.

## What I learned
- [Explain few-shot examples and structured outputs.]
- [Explain why valid JSON is not the same as good copy.]
- [Explain why automated checks do not guarantee factual accuracy.]
