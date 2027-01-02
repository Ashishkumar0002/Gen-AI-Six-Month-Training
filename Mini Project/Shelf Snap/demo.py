"""Deterministic, clearly marked fixtures. These are NOT real model/OCR results."""
from schema import ImageTags
from vision import OCRLine
from make_sample_images import SAMPLES

DATA = {
    "Glass Jar": ("glass storage jar", "Storage", ["blue", "brown"], ["glass", "bamboo"],
                  ["glass jar", "storage", "airtight", "kitchen", "bamboo"],
                  "A blue-tinted glass storage jar with a brown bamboo lid."),
    "Cleaning Cloth": ("microfibre cloth box", "Cleaning", ["green"], ["microfibre"],
                       ["cleaning", "microfibre", "cloth", "green", "household"],
                       "Green rectangular packaging for microfibre cleaning cloths."),
    "Copper Bottle": ("copper water bottle", "Tableware", ["copper"], ["copper"],
                      ["water", "bottle", "copper", "drinkware", "one litre"],
                      "Copper-coloured water bottle standing upright on a wooden shelf."),
    "Cast Iron Pan": ("cast iron pan", "Cookware", ["black"], ["cast iron"],
                     ["cast iron", "pan", "cookware", "black", "kitchen"],
                     "Black round cast iron pan with a long handle on a shelf."),
}

def sample_results(name: str):
    typ, category, colours, materials, tags, alt = DATA[name]
    _, printed = SAMPLES[name]
    seen = list(printed)
    # Deliberately inject one illustrative misread so comparison is meaningful.
    if name == "Glass Jar":
        seen[1] = "760 ML"
    results = ImageTags(product_type=typ, category=category, colours=colours,
                        materials=materials, visible_text=seen, search_tags=tags,
                        alt_text=alt, photo_issues=[])
    lines = [OCRLine(text, .94 if j != 1 else .75,
                     [(260,320+j*45),(635,320+j*45),(635,357+j*45),(260,357+j*45)])
             for j,text in enumerate(printed)]
    return results, lines
