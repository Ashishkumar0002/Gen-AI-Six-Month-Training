"""Privacy-first Azure Language adapter. No network call until a client is passed."""
from __future__ import annotations
import csv, io, re, hashlib
from pathlib import Path

BATCH_SIZE = 5
MAX_REVIEWS = 500
MAX_BYTES = 2 * 1024 * 1024
SAMPLE_PATH = Path(__file__).with_name("data") / "reviews.csv"
EXPECTED_SAMPLE_SHA256 = "b1e8f12c45eafe8d5b5c46c821d3bd564726d2fe1009c8192220b0641f51e967"
# Defense in depth: known patterns are masked before *any* cloud request.
# Regex is incomplete, so the app permits only the verified fictional sample.
PATTERNS = [
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("phone", re.compile(r"(?<!\w)(?:\+?\d[\d ().-]{7,}\d)(?!\w)")),
    ("identifier", re.compile(r"(?i)\b(?:order|customer|account|reference)\s*(?:id|no\.?|number|#)\s*[:#-]?\s*[\w-]{4,}")),
    ("name", re.compile(r"(?i)\b(?:name|contact)\s*:\s*[^,;\n.]+")),
    ("address", re.compile(r"(?i)\b(?:address|ship to)\s*:\s*[^;\n]+")),
]

def read_csv(raw):
    """Validate UTF-8, required columns, row counts and field sizes."""
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("CSV must be non-empty, at most 2 MB.")
    try:
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
        headers = [h.strip().lower() for h in (reader.fieldnames or [])]
        if len(headers) != len(set(headers)) or not {"product", "review"} <= set(headers):
            raise ValueError("CSV needs distinct product and review columns.")
        rows = []
        for row in reader:
            if None in row:
                raise ValueError("CSV contains extra columns.")
            row = {k.strip().lower(): (v or "").strip() for k, v in row.items()}
            product, review = row["product"], row["review"]
            if not product and not review:
                continue
            if not 1 <= len(product) <= 80 or not 1 <= len(review) <= 1500:
                raise ValueError("Each product and review must be present and within size limits.")
            if len(rows) >= MAX_REVIEWS:
                raise ValueError("At most 500 reviews are allowed.")
            rows.append({"id": str(len(rows)+1), "product": product, "review": review})
        if not rows:
            raise ValueError("CSV contains no reviews.")
        return rows
    except (UnicodeDecodeError, csv.Error):
        raise ValueError("Upload a valid UTF-8 CSV.") from None

def sample_rows():
    raw = SAMPLE_PATH.read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXPECTED_SAMPLE_SHA256:
        raise ValueError("Synthetic sample changed; cloud analysis is disabled.")
    return read_csv(raw)

def local_mask(text):
    categories = set()
    for name, pattern in PATTERNS:
        def redact(_):
            categories.add(name)
            return "[REDACTED]"
        text = pattern.sub(redact, text)
    return text, sorted(categories)

def _ok(results, known):
    """Drop failed/unknown IDs; never silently fall back to unredacted text."""
    known = set(known)
    return {str(x.id): x for x in results if str(x.id) in known and not x.is_error}

def _azure_pipeline(rows, client):
    """Internal function; only analyze_cloud_sample() supplies production inputs."""
    analyzed = []
    for offset in range(0, len(rows), BATCH_SIZE):
        batch = rows[offset:offset+BATCH_SIZE]
        meta = {row["id"]: row["product"] for row in batch}
        docs, flags = [], {}
        for row in batch:
            safe, flags[row["id"]] = local_mask(row["review"])
            docs.append({"id": row["id"], "text": safe})
        detected = _ok(client.detect_language(documents=docs), meta)
        pii_docs = [{"id": d["id"], "text": d["text"],
                     "language": detected[d["id"]].primary_language.iso6391_name}
                    for d in docs if d["id"] in detected]
        if not pii_docs:
            continue
        pii = _ok(client.recognize_pii_entities(documents=pii_docs), meta)
        safe_docs, combined_flags = [], {}
        for doc in pii_docs:
            result = pii.get(doc["id"])
            text = getattr(result, "redacted_text", None)
            if not isinstance(text, str) or not text.strip():
                continue
            safe, extra = local_mask(text)
            categories = [str(e.category) for e in (getattr(result, "entities", []) or [])]
            combined_flags[doc["id"]] = list(sorted(set(flags[doc["id"]] + extra + categories)))
            safe_docs.append({"id": doc["id"], "language": doc["language"], "text": safe})
        if not safe_docs:
            continue
        known = [doc["id"] for doc in safe_docs]
        sentiment = _ok(client.analyze_sentiment(documents=safe_docs, show_opinion_mining=True), known)
        phrases = _ok(client.extract_key_phrases(documents=safe_docs), known)
        for d in safe_docs:
            i = d["id"]
            if i not in sentiment or i not in phrases:
                continue
            s = sentiment[i]
            opinions = []
            for sentence in (getattr(s, "sentences", []) or []):
                for opinion in (getattr(sentence, "mined_opinions", []) or []):
                    target = opinion.target
                    opinions.append({"target": local_mask(target.text)[0], "sentiment": str(target.sentiment)})
            analyzed.append({"id": i, "product": meta[i], "language": d["language"], "text": d["text"],
                "pii": combined_flags[i], "sentiment": str(s.sentiment),
                "positive": s.confidence_scores.positive, "negative": s.confidence_scores.negative,
                "neutral": s.confidence_scores.neutral,
                "topics": [local_mask(str(p))[0] for p in phrases[i].key_phrases],
                "opinions": opinions})
    return analyzed, len(rows) - len(analyzed)

def analyze_cloud_sample(client):
    # A fixed hash ensures only the original fictional sample leaves this machine.
    return _azure_pipeline(sample_rows(), client)
