"""Shelf Snap: Streamlit product image catalogue interface."""
import streamlit as st
from make_sample_images import OUT, SAMPLES
from schema import check_tags
from vision import prepare_image, describe_image, read_text, compare_text, draw_boxes, get_settings, friendly_error

st.set_page_config(page_title="Shelf Snap · M3", page_icon="📷", layout="wide")
st.title("📷 Shelf Snap")
st.caption("M3 · Computer Vision | Turn product photos into accessible catalogue information.")

# Fail closed: missing credentials must never produce guessed or fake AI results.
try:
    config = get_settings()
except (RuntimeError, ValueError) as exc:
    st.error(str(exc))
    st.stop()

source = st.sidebar.radio("Photo source", ["Sample", "Upload", "Camera"], key="source")
detail = st.sidebar.radio("Model image detail", ["low", "high"], help="High detail can consume more model tokens.")
raw = None
if source == "Sample":
    sample = st.sidebar.selectbox("Choose a synthetic sample", list(SAMPLES))
    file = OUT / SAMPLES[sample][0]
    if file.is_file():
        raw = file.read_bytes()
    else:
        st.warning("Run python make_sample_images.py to generate sample images.")
elif source == "Upload":
    uploaded = st.file_uploader("Choose a product image (JPEG, PNG, WebP)", type=["jpg","jpeg","png","webp"])
    if uploaded is not None:
        raw = uploaded.getvalue()
else:
    photo = st.camera_input("Take a product photo (optional)")
    if photo is not None:
        raw = photo.getvalue()

prepared = None
if raw:
    try:
        prepared = prepare_image(raw)
        st.image(prepared.image, caption=f"Prepared image · {prepared.image.width} × {prepared.image.height}", width=360)
    except ValueError as exc:
        st.error(str(exc))

st.warning("Analysis sends the prepared image to Azure Foundry and Vision and may consume paid quota. Use product photos only; do not send personal or confidential images.")
approved = st.checkbox("I approve sending this image to Azure and any applicable usage charges.")
st.caption("The model's input-token count is reported after analysis; OCR does not share that count.")

if st.button("Analyze photo", type="primary", disabled=prepared is None or not approved):
    try:
        with st.spinner("Preparing catalogue results..."):
            # Separate calls: multimodal understanding and exact printed-label OCR.
            tags, input_tokens = describe_image(prepared.jpeg, detail, config)
            lines = read_text(prepared.jpeg, config)
        st.subheader("Analysis results")
        col1, col2, col3 = st.columns([1,1,1.15])
        with col1:
            st.markdown("#### Catalogue tags")
            st.write(f"**Type:** {tags.product_type}")
            st.write(f"**Category:** {tags.category}")
            st.write("**Colours:** " + ", ".join(tags.colours))
            st.write("**Materials:** " + (", ".join(tags.materials) or "Not known"))
            st.write("**Search tags:** " + ", ".join(tags.search_tags))
            st.write("**Alt text:** " + tags.alt_text)
            st.write("**Model-read text:**", tags.visible_text or ["No printed text detected"])
            if input_tokens is not None:
                st.metric("Model input tokens (includes text)", input_tokens)
            warnings = check_tags(tags)
            for warning in warnings:
                st.warning(warning)
            if not warnings:
                st.success("Catalogue rules pass.")
            st.download_button("Download catalogue JSON", tags.model_dump_json(indent=2), "catalogue-tags.json", "application/json")
        with col2:
            st.markdown("#### OCR on product label")
            st.image(draw_boxes(prepared.image, lines), width="stretch")
            if lines:
                st.dataframe([{"Text": line.text, "Confidence": f"{line.confidence:.0%}" if line.confidence is not None else "Unknown"} for line in lines])
                st.caption("Amber box = confidence under 80% or unavailable.")
            else:
                st.write("No printed lines detected.")
        with col3:
            st.markdown("#### Cross-check")
            compared = compare_text(tags.visible_text, lines)
            (st.warning if compared["needs_review"] else st.success)("Review differences before publishing." if compared["needs_review"] else "No differences found in the compared text.")
            for label, field in (("Agreed lines","matched"),("Model only","model_only"),("OCR only","ocr_only"),("Low-confidence OCR","uncertain")):
                st.write(f"**{label}:**", compared[field] or ["None"])
    except Exception as exc:
        st.error(friendly_error(exc))
st.caption("Educational project inspired by Raushan Ranjan's AI Projects Handbook · original implementation. Human-check uncertain OCR results.")
