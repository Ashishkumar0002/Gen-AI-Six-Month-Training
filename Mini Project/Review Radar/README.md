# Review Radar — Mini Project 5

Review Radar is a privacy-aware customer feedback dashboard for detecting language, redacting identifiers, analyzing sentiment and extracting topics from fictional reviews.

## Run
1. Open this project directory and create a new virtual environment: `python -m venv .venv`.
2. Activate the project environment and run `pip install -r requirements.txt`.
3. Copy `.env.example` to `.env` and enter your own Azure Language endpoint/key and Foundry endpoint/key/deployment. Do not share or commit .env.
4. Run `python -m streamlit run app.py`.

The UI stops with **Please add API and endpoint in .env** when configuration is missing. No mock or fake AI results are displayed. If configured, choose the locked fictional sample, approve possible Azure costs, then click Analyze. Foundry summary/comparison require separate click actions. No Azure requests occur on startup.

## Privacy and functionality
- Reviewer-entered identifiers are masked locally before *any* service call. Azure detects language, masks remaining PII, then returns sentiment including opinions and key phrases. Failed rows are skipped, and output stores only redacted text. Calls use batches of five.
- The fictional CSV contains 36 English/Hindi/Hinglish reviews. Uploaded CSVs are validated locally only; they never go to Azure unless byte-identical to the bundled, hash-verified sample. This restriction is intentional: regex cannot reliably mask every real-world PII type. Never upload real customer information.
- Pandas computes the actual counts. The dashboard exposes product sentiment, topics, aspects and flagged PII; the explorer shows only redacted review text. Foundry's summary and comparison use only the redacted fictional results.

## Test
From this directory: `python -m unittest discover -s tests -v`.

Fake SDK results are used in the tests only. No Azure API call, cost, real information, or cloud deployment is needed to run the tests. Real provider responses require separate approval and valid configuration.
