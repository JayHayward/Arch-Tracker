"""
storage.py
Everything the tracker saves on your computer:

    item_tracker_data.json   the relics showing right now (saved on every change)
    materials_data.json      which collection is showing, and its materials
    collections_data.json    every collection you've loaded, each with its own
                             relics, counts, restore xp, totals and materials,
                             so switching collections brings them back
    cultures_data.json       every material's culture, from the wiki's
                             Materials (Archaeology) page
    sources_data.json        each material's sources, from its own wiki page

Rows on screen are Tkinter variables; in the files they're plain values:
    {"relic": "Venator dagger", "count": 3, "restore_xp": "305.1", "total_xp": 915}
"""

import json

from settings import (
    NUM_ITEMS, MAX_RELIC_LENGTH, MAX_COUNT,
    SAVE_FILE, MATERIALS_FILE, COLLECTIONS_FILE, CULTURES_FILE, SOURCES_FILE,
)
from xp_text import is_valid_xp_text


# =====================================================================
# Converting between what's on screen and what's in the files
# =====================================================================

def blank_row():
    """What one relic looks like before anything has been entered."""
    return {"level": "", "relic": "", "count": 0, "restore_xp": "", "total_xp": ""}


def rows_to_data(rows):
    """Reads every relic's Tkinter variables into plain values for saving.
    `rows` is a list of dictionaries of Tkinter variables, one per relic."""
    data = []
    for row in rows:
        total_text = row["total_xp"].get()
        data.append({
            "level": row["level"].get(),
            "relic": row["relic"].get(),
            "count": row["count"].get(),
            "restore_xp": row["restore_xp"].get(),
            # Save the total as a real number, or null if not calculated yet
            "total_xp": int(total_text) if total_text else None,
        })
    return data


def clean_rows(saved_rows):
    """Turns rows read from a file back into exactly NUM_ITEMS rows of
    values the tracker can show, checking each value is sensible first:
        {"relic": "Old Coin", "count": 3, "restore_xp": "150", "total_xp": "450"}
    restore_xp and total_xp are kept as text because the boxes hold text;
    an empty string means "nothing entered / not calculated yet".
    Anything missing or damaged comes back blank instead of crashing."""
    rows = [blank_row() for _ in range(NUM_ITEMS)]
    if not isinstance(saved_rows, list):
        return rows

    for i in range(min(NUM_ITEMS, len(saved_rows))):
        saved = saved_rows[i]
        if not isinstance(saved, dict):
            continue

        # Older save files used "name" instead of "relic", so fall back to it
        relic = str(saved.get("relic", saved.get("name", "")))[:MAX_RELIC_LENGTH]

        try:
            count = int(saved.get("count", 0))
        except (TypeError, ValueError):
            count = 0
        count = max(0, min(MAX_COUNT, count))  # keep it between 0 and 99

        restore_xp = str(saved.get("restore_xp", ""))
        if not is_valid_xp_text(restore_xp):
            restore_xp = ""

        total_xp = saved.get("total_xp")
        if isinstance(total_xp, int) and total_xp >= 0:
            total_xp = str(total_xp)
        else:
            total_xp = ""

        # The level is a number as text, or "" if there isn't one
        level = str(saved.get("level", ""))
        if not level.isdigit():
            level = ""

        rows[i] = {"level": level, "relic": relic, "count": count,
                   "restore_xp": restore_xp, "total_xp": total_xp}

    return rows


def clean_materials(saved_materials):
    """Checks a materials list read from a file, keeping only sensible
    entries: [{"name": "Imperial steel", "quantity": 24, "icon_url": "..."}]"""
    materials = []
    if not isinstance(saved_materials, list):
        return materials
    for saved in saved_materials:
        if not isinstance(saved, dict):
            continue
        try:
            quantity = int(saved.get("quantity", 0))
        except (TypeError, ValueError):
            continue
        name = str(saved.get("name", "")).strip()
        if name:
            materials.append({"name": name, "quantity": quantity,
                              "icon_url": str(saved.get("icon_url", ""))})
    return materials


def clean_relic_materials(saved):
    """Checks a saved list of per-relic materials: one materials list
    per relic. Returns None if there isn't one at all (collections saved
    before per-relic materials existed), so the caller knows it's missing
    rather than just empty."""
    if not isinstance(saved, list):
        return None
    return [clean_materials(relic) for relic in saved]


def read_json(path, empty):
    """Reads a JSON file, or returns `empty` if it's missing or damaged."""
    try:
        with open(path, "r", encoding="utf-8") as file:
            return json.load(file)
    except (OSError, json.JSONDecodeError):
        return empty


def write_json(path, data):
    """Writes data to a JSON file. If the folder can't be written to,
    the tracker keeps working; it just doesn't save."""
    try:
        with open(path, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=2)
    except OSError:
        pass


# =====================================================================
# The relics showing right now
# =====================================================================

def load_data():
    """Reads the save file and returns NUM_ITEMS rows of values (see
    clean_rows). If there's no save file (first run) or it's damaged,
    everything starts blank."""
    return clean_rows(read_json(SAVE_FILE, []))


def save_data(rows):
    """Writes every relic's current values to the save file."""
    write_json(SAVE_FILE, rows_to_data(rows))


# =====================================================================
# Which collection is showing, and its materials
# =====================================================================

def save_materials(collection_title, materials, relic_materials):
    """Writes the showing collection's name, its material totals, and
    each relic's own materials (one list per relic, in relic order):
        {"collection": "Zarosian I",
         "materials": [{"name": "Imperial steel", "quantity": 24,
                        "icon_url": "https://..."}, ...],
         "relic_materials": [[...Venator dagger's...], [...], ...]}"""
    write_json(MATERIALS_FILE, {"collection": collection_title,
                                "materials": materials,
                                "relic_materials": relic_materials})


def load_materials():
    """Reads the materials file and returns
    (collection title, materials, relic_materials).
    relic_materials is None if the file doesn't have them yet.
    If there's no file yet or it's damaged, returns ("", [], None)."""
    data = read_json(MATERIALS_FILE, {})
    if not isinstance(data, dict):
        return "", [], None
    return (str(data.get("collection", "")),
            clean_materials(data.get("materials", [])),
            clean_relic_materials(data.get("relic_materials")))


# =====================================================================
# Every collection you've loaded
# =====================================================================
# collections_data.json looks like this. Each collection is filed under
# its name in lowercase, so "zarosian I" and "Zarosian I" find the same one:
#     {
#       "zarosian i":      {"title": "Zarosian I", "rows": [...],
#                           "materials": [...], "relic_materials": [[...], ...]},
#       "saradominist ii": {"title": "Saradominist II", ...}
#     }

def collection_key(collection_title):
    return collection_title.strip().lower()


def read_collections():
    data = read_json(COLLECTIONS_FILE, {})
    return data if isinstance(data, dict) else {}


def save_collection_state(collection_title, rows, materials, relic_materials):
    """Files the relics on screen (and the materials, totals and per relic)
    under this collection's name, replacing whatever was filed there before."""
    if not collection_title:
        return  # relics typed in by hand don't belong to a collection
    collections = read_collections()
    collections[collection_key(collection_title)] = {
        "title": collection_title,
        "rows": rows_to_data(rows),
        "materials": materials,
        "relic_materials": relic_materials,
    }
    write_json(COLLECTIONS_FILE, collections)


def load_collection_state(collection_title):
    """Returns (title, rows, materials, relic_materials) saved for this
    collection, or None if it has never been loaded before. The title comes
    back exactly as it was saved, so "zarosian i" typed in shows as
    "Zarosian I". relic_materials is None for collections saved before
    per-relic materials existed."""
    saved = read_collections().get(collection_key(collection_title))
    if not isinstance(saved, dict):
        return None
    title = str(saved.get("title", collection_title))
    return (title,
            clean_rows(saved.get("rows", [])),
            clean_materials(saved.get("materials", [])),
            clean_relic_materials(saved.get("relic_materials")))


def forget_collection_state(collection_title):
    """Removes a collection's saved values (used by Clear)."""
    collections = read_collections()
    if collections.pop(collection_key(collection_title), None) is not None:
        write_json(COLLECTIONS_FILE, collections)


# =====================================================================
# Every material's culture
# =====================================================================

def save_cultures(cultures):
    """Writes every material's culture: {"imperial steel": "Zarosian", ...}"""
    write_json(CULTURES_FILE, cultures)


def load_cultures():
    """Reads every material's culture, or {} if it hasn't been downloaded yet."""
    data = read_json(CULTURES_FILE, {})
    if not isinstance(data, dict):
        return {}
    return {str(name).lower(): str(culture) for name, culture in data.items()}


# =====================================================================
# Each material's sources
# =====================================================================
# sources_data.json files each material's sources under its name in
# lowercase:  {"keramos": [{"source": "Prodromoi remains", "level": 42,
#                           "rarity": "3/10"}, ...], ...}

def save_sources(material_name, sources):
    """Files a material's sources under its name, alongside the others."""
    all_sources = read_json(SOURCES_FILE, {})
    if not isinstance(all_sources, dict):
        all_sources = {}
    all_sources[material_name.strip().lower()] = sources
    write_json(SOURCES_FILE, all_sources)


def load_sources(material_name):
    """Returns a material's saved sources, or None if it has never been
    downloaded (so the caller knows to download it)."""
    all_sources = read_json(SOURCES_FILE, {})
    if not isinstance(all_sources, dict):
        return None
    saved = all_sources.get(material_name.strip().lower())
    if not isinstance(saved, list):
        return None

    sources = []
    for source in saved:
        if not isinstance(source, dict) or not source.get("source"):
            continue
        level = source.get("level")
        sources.append({"source": str(source["source"]),
                        "level": level if isinstance(level, int) else None,
                        "rarity": str(source.get("rarity", ""))})
    return sources