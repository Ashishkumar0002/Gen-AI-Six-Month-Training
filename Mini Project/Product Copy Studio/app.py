"""Three-tab educational Streamlit tool; no model requests on load."""
import json
import streamlit as st
from copywriter import (CONFIG_GUIDANCE, LEVELS, ConfigurationError, batch_listings, create_client, friendly_error,
                        generate_listing, get_settings, load_products, write_copy)
from schema import check_listing

st.set_page_config(page_title="ShopNest Product Copy Studio", page_icon="🛒", layout="wide")
st.title("🛒 ShopNest Product Copy Studio")
st.caption("Compare prompts, create schema-valid draft copy, and check brand rules.")
st.info("Fictional product catalogue. Generating content uses your configured Azure model. Nothing is automatically published.")

def load_client():
    settings = get_settings()
    return create_client(settings), settings["deployment"]

try:
    products = load_products()
except (OSError, ValueError):
    st.error("Could not read the product CSV.")
    st.stop()

configuration_error = None
try:
    client, deployment = load_client()
except ConfigurationError as exc:
    # The settings validator only reports safe variable names, not secret values.
    configuration_error = str(exc)
except Exception:
    configuration_error = CONFIG_GUIDANCE

if configuration_error:
    st.info("You can explore every tab. Add your Azure settings privately in .env to generate real model results.")

def can_generate(result_key):
    """Keep UI available, but never make a request without valid configuration."""
    st.session_state.pop(result_key, None)
    if configuration_error:
        st.warning(configuration_error)
        return False
    return True

names = [p["name"] for p in products]
tab_lab, tab_one, tab_batch = st.tabs(["Prompt Lab", "Structured listing", "Batch export"])

with tab_lab:
    st.subheader("Compare three prompt styles")
    choice = st.selectbox("Product", names, key="lab_product")
    product = products[names.index(choice)]
    with st.expander("Source facts"):
        st.json(product)
    if st.button("Write all 3 levels (3 requests)", type="primary") and can_generate("lab_results"):
        rows = []
        for level in LEVELS:
            try:
                text, tokens = write_copy(client, deployment, product, level)
                rows.append((level, text, tokens, None))
            except Exception as exc:
                rows.append((level, "", 0, friendly_error(exc)))
        st.session_state.lab_results = (choice, rows)
    if "lab_results" in st.session_state and st.session_state.lab_results[0] == choice:
        for col, (level, text, tokens, error) in zip(st.columns(3), st.session_state.lab_results[1]):
            with col:
                st.subheader(LEVELS[level])
                if error:
                    st.error(error)
                else:
                    st.write(text)
                    st.caption(f"{tokens} tokens | {len(text.split())} words")

with tab_one:
    st.subheader("Generate one typed listing")
    choice = st.selectbox("Product", names, key="one_product")
    product = products[names.index(choice)]
    if st.button("Generate listing (1 request)", type="primary") and can_generate("one_result"):
        try:
            listing, tokens = generate_listing(client, deployment, product)
            st.session_state.one_result = (choice, listing, tokens, check_listing(listing, product))
        except Exception as exc:
            st.error(friendly_error(exc))
    if "one_result" in st.session_state and st.session_state.one_result[0] == choice:
        _, listing, tokens, issues = st.session_state.one_result
        if issues:
            st.warning("Needs human review: " + "; ".join(issues))
        else:
            st.success(f"Automated checks passed | {tokens} tokens. Review facts before publishing.")
        left, right = st.columns(2)
        with left:
            st.subheader(listing.title)
            st.caption(listing.category)
            st.write(listing.short_description)
            for bullet in listing.bullet_points:
                st.write("• " + bullet)
        with right:
            st.json(listing.model_dump())

with tab_batch:
    st.subheader("Batch export")
    st.write(f"{len(products)} products, one model request each.")
    if st.button(f"Generate all ({len(products)} requests)", type="primary") and can_generate("batch_result"):
        bar = st.progress(0.0)
        def progress(i, n, product):
            bar.progress(i/n, text=f"{i}/{n}: {product['name']}")
        st.session_state.batch_result = batch_listings(client, deployment, products, progress)
    if "batch_result" in st.session_state:
        results, total = st.session_state.batch_result
        passed = sum("error" not in r and not r.get("issues") for r in results)
        st.info(f"{passed}/{len(results)} passed automated checks | {total} tokens")
        st.dataframe([
            {"sku": r["sku"], "title": r.get("listing", {}).get("title", ""),
             "status": r.get("error") or "; ".join(r.get("issues", [])) or "Review before publishing"}
            for r in results
        ])
        st.download_button("Download listings.json", json.dumps(results, indent=2, ensure_ascii=False),
                           file_name="listings.json", mime="application/json")
