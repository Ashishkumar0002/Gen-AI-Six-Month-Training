"""Calculate exact dashboard counts locally with pandas."""
from collections import Counter
import pandas as pd

LABELS = ("positive", "mixed", "neutral", "negative")

def product_table(rows):
    values = []
    for product in sorted({r["product"] for r in rows}):
        items = [r for r in rows if r["product"] == product]
        counts = Counter(r["sentiment"] for r in items)
        values.append({"Product": product, "Reviews": len(items),
                      **{label.title(): counts[label] for label in LABELS},
                      "Negative %": round(100*counts["negative"]/len(items), 1)})
    columns = ["Product", "Reviews", "Positive", "Mixed", "Neutral", "Negative", "Negative %"]
    return pd.DataFrame(values, columns=columns).sort_values(["Negative %", "Negative"], ascending=False)

def top_topics(rows):
    counts = Counter(topic for row in rows for topic in set(row["topics"]))
    return pd.DataFrame(counts.most_common(12), columns=["Topic", "Mentions"])

def aspect_table(rows):
    pairs = Counter((op["target"], op["sentiment"]) for row in rows for op in row["opinions"])
    return pd.DataFrame([(target,label,n) for (target,label),n in pairs.most_common()],
                        columns=["Aspect","Sentiment","Mentions"])

def overview(rows):
    return {"total": len(rows), "products": len({r["product"] for r in rows}),
            "negative_pct": round(100*sum(r["sentiment"]=="negative" for r in rows)/len(rows), 1) if rows else 0,
            "pii_rows": sum(bool(r["pii"]) for r in rows)}
