"""
sources.py
Choosing which of a material's sources to show: only those whose rarity
is a number from SOURCE_RARITY_MIN to SOURCE_RARITY_MAX (1/10 to 1/2),
sorted by level, lowest first.

No Tkinter and no internet here: these functions only take the sources
read from the wiki and decide which to keep, so they're easy to test.
"""

import re

from settings import SOURCE_RARITY_MIN, SOURCE_RARITY_MAX

# A rarity like "3/10", "1/2.5" or "75/12,000": a number, a slash, a number
FRACTION = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*/\s*(\d[\d,]*(?:\.\d+)?)")


def rarity_value(rarity_text):
    """Turns a rarity into a number between 0 and 1:
        "3/10"       -> 0.3
        "~1/2.5"     -> 0.4
        "75/12,000"  -> 0.00625
        "Always", "Common", "Varies" -> None (not a number)"""
    match = FRACTION.search(rarity_text)
    if not match:
        return None
    top = float(match.group(1).replace(",", ""))
    bottom = float(match.group(2).replace(",", ""))
    if bottom == 0:
        return None
    return top / bottom


def common_sources(sources):
    """Keeps the sources whose rarity is from 1/10 to 1/2 (as set in
    settings.py), sorted by level from lowest to highest.
    Each source is a dictionary: {"source": "Prodromoi remains",
    "level": 42, "rarity": "3/10"}. A source with no level ("N/A")
    goes after all the others."""
    kept = []
    for source in sources:
        value = rarity_value(source["rarity"])
        if value is not None and SOURCE_RARITY_MIN <= value <= SOURCE_RARITY_MAX:
            kept.append(source)

    # sorted() with a key: sort by what the key function gives back.
    # (level is None, level) sorts every real level first, lowest to
    # highest, and puts sources with no level at the end. Sources with
    # the same level stay in the wiki's order.
    def sort_key(source):
        level = source["level"]
        return (level is None, level or 0)

    return sorted(kept, key=sort_key)


def rarity_range_text():
    """The rarity range as people write it, e.g. "1/10 and 1/2"."""
    return f"1/{round(1 / SOURCE_RARITY_MIN)} and 1/{round(1 / SOURCE_RARITY_MAX)}"