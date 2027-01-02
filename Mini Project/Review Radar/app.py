"""M5 Review Radar: privacy-aware Azure review analysis."""
import hashlib
import pandas as pd
import streamlit as st
from language import read_csv, sample_rows, analyze_cloud_sample, EXPECTED_SAMPLE_SHA256
from insights import overview, product_table, top_topics, aspect_table
from settings import MISSING_CONFIG, get_settings, language_client, model_client

st.set_page_config(page_title="Review Radar", page_icon="📡", layout="wide")
st.title("📡 Review Radar")
st.caption("M5 · Customer feedback intelligence | Python • Streamlit • Azure AI Language")
# Match M1/M2: no AI operation or simulated output until API settings exist.
try:
    config = get_settings()
except ValueError as exc:
    st.error(str(exc))
    st.stop()

st.info("Only the verified fictional sample may be sent to Azure. Never upload real customer information.")
with st.sidebar:
    st.header("Analysis setup")
    source = st.radio("Data source", ["Illustrative sample (36 reviews)", "Validate a CSV locally"])
    allowed = source.startswith("Illustrative")
    if not allowed:
        upload = st.file_uploader("CSV columns: product, review", type=["csv"])
        if upload:
            try:
                raw = upload.getvalue()
                count = len(read_csv(raw))
                st.success(f"Valid CSV: {count} rows. Raw review text is not displayed.")
                allowed = hashlib.sha256(raw).hexdigest() == EXPECTED_SAMPLE_SHA256
                if not allowed:
                    st.warning("Only the unchanged fictional sample may be analyzed by Azure.")
            except ValueError:
                st.error("Invalid CSV. Check product and review columns, size and UTF-8 encoding.")
    consent = st.checkbox("I approve sending the verified fictional sample to my configured Azure resource. Cloud calls may incur cost.")
    run = st.button("Analyze reviews", type="primary", disabled=not allowed or not consent)
    st.caption("No request is sent until you choose the fictional sample, consent, and click Analyze.")

if run:
    for key in ("analysis","summary","comparison"):
        st.session_state.pop(key, None)
    try:
        with st.spinner("Analyzing the fictional sample in batches of five..."):
            rows, skipped = analyze_cloud_sample(language_client(config))
        st.session_state.analysis = rows
        st.session_state.skipped = skipped
    except ImportError:
        st.error("Install the Azure Language SDK from requirements.txt.")
    except Exception:
        # Never expose exception bodies, which can include endpoint, keys or document data.
        st.error("Analysis failed. Check your Azure endpoint, permissions and quota. No raw-text fallback used.")

rows = st.session_state.get("analysis")
if rows is None:
    st.subheader("Ready for analysis")
    st.write("Review Radar detects language, masks personal identifiers, then analyzes sentiment, opinions and topics. "
             "Choose the fictional sample and explicitly approve Azure usage.")
    st.stop()
if not rows:
    st.warning("No usable redacted reviews returned; failed rows were skipped.")
    st.stop()
if st.session_state.skipped:
    st.warning(f"{st.session_state.skipped} rows were skipped after an analysis step failed.")
stats = overview(rows)
a,b,c,d = st.columns(4)
a.metric("Analyzed reviews", stats["total"])
b.metric("Products", stats["products"])
c.metric("Negative", f"{stats['negative_pct']}%")
d.metric("PII flags", stats["pii_rows"])

dashboard, explorer, summary, comparison = st.tabs(
    ["Overview", "Redacted review explorer", "Product summary", "Language vs Foundry"])
with dashboard:
    products = product_table(rows)
    st.subheader("Sentiment by product — most negative first")
    st.dataframe(products, hide_index=True, use_container_width=True)
    st.bar_chart(products.set_index("Product")[["Positive","Mixed","Neutral","Negative"]], stack=True)
    left,right = st.columns(2)
    with left:
        st.subheader("Top topics")
        topics = top_topics(rows)
        if not topics.empty:
            st.bar_chart(topics.set_index("Topic"))
        else:
            st.write("No topics detected.")
    with right:
        st.subheader("Aspects and opinions")
        st.dataframe(aspect_table(rows), hide_index=True, use_container_width=True)
with explorer:
    selected = st.selectbox("Filter product", ["All"]+sorted({r["product"] for r in rows}))
    labels = st.multiselect("Filter sentiment", ["positive","mixed","neutral","negative"],
                           default=["positive","mixed","neutral","negative"])
    visible = [r for r in rows if (selected=="All" or r["product"]==selected) and r["sentiment"] in labels]
    for r in visible:
        with st.expander(f"Review {r['id']} · {r['product']} · {r['sentiment']}"):
            st.write(r["text"])
            st.caption(f"Language: {r['language']} | PII: {', '.join(r['pii']) or 'none flagged'}")
            st.write("Topics:", ", ".join(r["topics"]) or "None detected")
            if r["opinions"]:
                st.dataframe(r["opinions"], hide_index=True)
    if not visible:
        st.info("No reviews match your filters.")
with summary:
    product = st.selectbox("Choose product", sorted({r["product"] for r in rows}), key="summary_product")
    if st.button("Generate Foundry summary (may incur cost)", disabled=not consent or not allowed):
        try:
            from llm import summarize_product
            value=summarize_product(rows,product,model_client(config),config["AZURE_OPENAI_DEPLOYMENT"])
            st.session_state.summary=(product,value)
        except Exception:
            st.error("Structured summary unavailable. Check Foundry setup and quota. No raw fallback.")
    saved = st.session_state.get("summary")
    if saved and saved[0]==product:
        st.write(saved[1]["verdict"])
        for heading,key in [("Praise","praise"),("Complaints","complaints"),("Next actions","actions")]:
            st.markdown("**"+heading+"**")
            for item in saved[1][key]:
                st.write("• "+item)
    else:
        st.caption("Select a product and request a grounded structured summary.")
with comparison:
    if st.button("Compare Language with Foundry (may incur cost)", disabled=not consent or not allowed):
        try:
            from llm import compare_labels
            st.session_state.comparison=compare_labels(rows,model_client(config),config["AZURE_OPENAI_DEPLOYMENT"])
        except Exception:
            st.error("Comparison unavailable. Check Foundry setup or quota.")
    result=st.session_state.get("comparison")
    if result:
        st.metric("Agreement on matched review IDs", f"{sum(r['Agree'] for r in result)/len(result):.1%}")
        st.dataframe(pd.DataFrame(result),hide_index=True)
    elif result==[]:
        st.info("No matching review IDs returned.")
