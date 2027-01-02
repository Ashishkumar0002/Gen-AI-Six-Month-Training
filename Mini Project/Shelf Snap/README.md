# Shelf Snap — M3
A Streamlit image-cataloguing tool that extracts product tags, generates accessible descriptions and compares visible labels with OCR.

## What it teaches
- Preparing photos, correcting orientation and resizing to 1024 px.
- Azure multimodal structured output for category, colour, materials, search tags, alt text and visible text.
- Azure AI Vision Read OCR, confidence, polygons and comparison against model-read labels.
- A low/high detail control to see the model's input tokens.

## Run locally
Use a supported Python version (3.12 is a good choice for Azure SDK compatibility). In a new virtual environment inside this folder, install requirements if needed:
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python make_sample_images.py
python -m streamlit run app.py
```
Four generated sample pictures are already provided. Copy .env.example to .env and enter your own approved Azure endpoints, key, and model deployment supporting multimodal structured outputs. The Vision SDK must also be installed. Keep .env private; never commit it.

Without complete API configuration the app displays **Please add API and endpoint in .env** and stops before analysis. No mock AI results are displayed. Each analysis requires a deliberate checkbox before sending an image to Azure and may incur fees. Never upload confidential or personal images. No actual Azure call is included in the verification.

## Files
- app.py: UI and explicit analysis action.
- schema.py: Pydantic shape and catalogue quality rules.
- vision.py: bounded photo preparation, lazy Azure adapters, OCR boxes and comparison.
- make_sample_images.py: synthetic sample photos.
- demo.py: deterministic labelled mock fixtures used only in tests; not imported by app.py.
- tests/test_shelf.py: offline unit tests plus mocked model and OCR response parsing.
```powershell
python -B -m unittest discover -s tests -v
```
No real endpoint, key, image or Azure quota is required to run tests.
