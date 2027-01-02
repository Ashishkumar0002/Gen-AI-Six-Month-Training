"""The shape of the catalogue information and simple quality rules."""
from typing import Literal
from pydantic import BaseModel, Field

Category = Literal["Cookware", "Storage", "Tableware", "Home decor", "Cleaning"]

class ImageTags(BaseModel):
    product_type: str
    category: Category
    colours: list[str]
    materials: list[str]
    visible_text: list[str]
    search_tags: list[str]
    alt_text: str
    photo_issues: list[str] = Field(default_factory=list)

def check_tags(tags: ImageTags) -> list[str]:
    """Return warnings instead of silently changing the model's answer."""
    warnings = []
    if not (2 <= len(tags.product_type.split()) <= 5):
        warnings.append("Use a product type with 2 to 5 words.")
    if not tags.alt_text.strip() or len(tags.alt_text) > 125:
        warnings.append("Alt text should be 1–125 characters.")
    if tags.alt_text.lower().startswith(("image of", "picture of", "photo of")):
        warnings.append("Describe the object directly, without 'image of'.")
    if not 5 <= len(tags.search_tags) <= 10:
        warnings.append("Provide 5–10 searchable tags.")
    if any(t != t.lower() or not t.strip() for t in tags.search_tags):
        warnings.append("Search tags should be non-empty and lowercase.")
    if len(set(tags.search_tags)) != len(tags.search_tags):
        warnings.append("Remove duplicate search tags.")
    if tags.photo_issues:
        warnings.append("Review photo quality: " + "; ".join(tags.photo_issues))
    return warnings
