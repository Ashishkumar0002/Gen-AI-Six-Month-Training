"""Typed listing shape and separate business checks."""
import re
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

Category = Literal["Cookware", "Storage", "Tableware", "Home decor", "Cleaning"]


class ProductListing(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(description="At most 70 characters; no brand or price.")
    category: Category
    short_description: str = Field(description="Two to three sentences, 40-60 words.")
    bullet_points: list[str] = Field(description="Three to five benefit-led bullets, under 20 words each.")
    seo_keywords: list[str] = Field(description="Five to eight lowercase search phrases.")
    meta_description: str = Field(description="Maximum 155 characters.")
    image_alt_text: str = Field(description="Maximum 125 characters; factual alt text.")


BANNED_WORDS = ["best", "guaranteed", "100%", "miracle", "cheapest", "no.1", "world-class"]


def check_listing(listing: ProductListing, product: dict) -> list[str]:
    """Flag problems for human review; do not auto-publish."""
    issues = []
    for name, limit in (("title", 70), ("meta_description", 155), ("image_alt_text", 125)):
        text = getattr(listing, name)
        if not text.strip() or len(text) > limit:
            issues.append(f"{name}: must be nonempty and at most {limit} characters.")
    if not 40 <= len(listing.short_description.split()) <= 60:
        issues.append("Short description must contain 40-60 words.")
    if not 3 <= len(listing.bullet_points) <= 5:
        issues.append("Expected 3-5 bullets.")
    if any(not b or len(b.split()) >= 20 or not b[0].isupper() for b in listing.bullet_points):
        issues.append("Bullets must start with a capital and use fewer than 20 words.")
    if not 5 <= len(listing.seo_keywords) <= 8 or any(not k.strip() or k != k.lower() for k in listing.seo_keywords):
        issues.append("Expected 5-8 nonempty lowercase SEO phrases.")
    all_text = " ".join([listing.title, listing.short_description, listing.meta_description,
                        listing.image_alt_text, *listing.bullet_points, *listing.seo_keywords]).lower()
    for word in BANNED_WORDS:
        if re.search(rf"(?<!\w){re.escape(word)}(?!\w)", all_text):
            issues.append(f"Banned claim: {word}.")
    price = str(product.get("price_inr", "")).strip()
    price_forms = {price}
    if price.isdigit():
        price_forms.add(f"{int(price):,}")
    if re.search(r"₹|\brs\.?\s*\d|\binr\b", all_text) or any(
        p and re.search(rf"(?<!\d){re.escape(p)}(?!\d)", all_text) for p in price_forms
    ):
        issues.append("Price mentioned; remove it.")
    if product.get("category") and listing.category != product["category"]:
        issues.append("Category differs from the source catalogue.")
    if "shopnest" in listing.title.lower():
        issues.append("Remove brand name from title.")
    return issues
