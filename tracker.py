"""
Arch Tracker
A small dark-mode checklist for counting RuneScape archaeology relics
and their restore XP.
Run with:  python tracker.py

This is the file you run. It builds the window from the pieces in the
other files, which must all be in the same folder:
    settings.py   sizes, limits, colors, save file location, wiki address
    xp_text.py    what's allowed in a restore xp box, and turning it into a number
    storage.py    saving and loading: the relics showing, and every
                  collection you've loaded (collections_data.json)
    wiki.py       reading a collection's Artefacts table from the RuneScape Wiki
    icons.py      downloading material icons once and keeping them in icons/
    sources.py    choosing which of a material's sources to show
    widgets.py    labels, text boxes, buttons, each relic's two lines,
                  and the materials and sources panels

Your relics, counts, restore xp values and totals are saved automatically to
item_tracker_data.json (in this folder) every time something changes, and
loaded back when you reopen it. The loaded collection's materials are saved
in materials_data.json, and their icons in the icons folder. Each material's
culture (for the panel's sections) is saved in cultures_data.json, and
the sources of each material you've clicked in sources_data.json.

Each collection also keeps its own copy in collections_data.json, so
switching from one collection to another and back brings back your counts.

Loading a collection from the RuneScape Wiki needs two extra libraries.
Install them once with:
    pip install requests beautifulsoup4
Everything else works without them.
"""

import tkinter as tk
from tkinter import messagebox   # for the "are you sure?" pop-ups

from settings import (
    NUM_ITEMS, MAX_RELIC_LENGTH, SHOW_XP_AT_START, SHOW_MATERIALS_AT_START, AGNOSTIC,
    BG, BORDER, MUTED, ERROR,
)
from xp_text import is_valid_xp_text, xp_characters_only
from storage import (
    blank_row, load_data, save_data, load_materials, save_materials,
    save_collection_state, load_collection_state, load_cultures, save_cultures,
    load_sources, save_sources,
)
from wiki import (
    WIKI_AVAILABLE, WikiError, fetch_collection, fetch_material_cultures,
    fetch_material_sources, wiki_title_and_address,
)
from sources import common_sources, rarity_range_text
from icons import icon_file_for
from widgets import (
    limit_relic_length, make_label, make_text_box, make_square_button,
    make_text_button, make_relic_block, make_materials_panel, make_sources_panel,
    use_dark_title_bar,
)


def artefacts_to_rows(artefacts):
    """Turns a new collection's artefacts from the wiki, like
    [("Venator dagger", "305.1"), ...], into NUM_ITEMS rows of values
    ready for the screen. Every count starts at 0 with no totals; if
    there are fewer artefacts than rows, the leftover rows stay blank."""
    row_values = [blank_row() for _ in range(NUM_ITEMS)]
    for index, (name, xp_text, level) in enumerate(artefacts[:NUM_ITEMS]):
        row_values[index]["relic"] = name[:MAX_RELIC_LENGTH]
        row_values[index]["restore_xp"] = xp_text if is_valid_xp_text(xp_text) else ""
        row_values[index]["level"] = level
    return row_values


def fill_levels(row_values, title):
    """Collections saved before levels were added don't have any. When a
    relic is missing its level, this reads the collection's wiki page once
    and matches the levels up by name. Counts and everything else stay as
    they are. If the wiki can't be reached, the rows come back unchanged."""
    if not WIKI_AVAILABLE:
        return row_values
    try:
        _, artefacts, _, _ = fetch_collection(title)
    except WikiError:
        return row_values
    levels = {name.lower(): level for name, _, level in artefacts}
    for values in row_values:
        if not values["level"]:
            values["level"] = levels.get(values["relic"].lower(), "")
    return row_values


def main():
    window = tk.Tk()
    window.title("Item Tracker")
    window.configure(bg=BG)
    window.resizable(False, False)

    # The window has two columns side by side:
    #   left:  everything you've had so far (wiki loader on top, relics below)
    #   right: the materials panel, only while it's open
    # The left column is packed against the left edge, so opening the panel
    # just widens the window to the right; nothing on the left moves.
    left_column = tk.Frame(window, bg=BG)
    left_column.pack(side="left", anchor="n")

    # Two areas stacked top to bottom: the wiki loader, then the relics.
    # The loader's widgets are added near the end of main(), once the
    # relic rows they fill in exist. Packing the empty frame now keeps it on top.
    loader = tk.Frame(left_column, bg=BG)
    loader.pack(fill="x", padx=12, pady=(12, 0))

    content = tk.Frame(left_column, bg=BG, pady=8)
    content.pack()

    # The panels that open to the right. Built now but not packed, so they
    # start hidden. When open, they always sit in this order, left to right:
    #   pool_panel       the materials of every relic in the pool (their chevrons)
    #   materials_panel  the whole collection's materials (Show Materials)
    #   sources_panel    one material's sources (click a material)
    # The fill_...() functions are how the rest of main() puts things in them.
    # open_sources, close_sources and close_pool are defined further down;
    # the lambdas look them up when a click happens, by which time they exist.
    pool_panel, fill_pool = make_materials_panel(
        window, on_material_click=lambda name: open_sources(name),
        on_close=lambda: close_pool())
    materials_panel, fill_materials = make_materials_panel(
        window, on_material_click=lambda name: open_sources(name))
    sources_panel, fill_sources = make_sources_panel(
        window, on_close=lambda: close_sources())

    # Which of the pool and sources panels are open. (Show Materials has its
    # own switch, materials_open, further down.) The pool itself is kept
    # even while its panel is closed.
    panels = {"pool": False, "sources": False}

    # Column 6 is the only one allowed to grow, so a long "Total XP" value
    # widens the window on the right instead of pushing the [+] buttons apart.
    content.columnconfigure(6, weight=1)

    # Row 0 of the relic area holds the "Level" heading, so the relics start on row 1
    first_row = 1
    make_label(content, "Level", bold=True).grid(row=0, column=0, padx=(12, 6), pady=(4, 0))

    # Register the keystroke checks so the text boxes can use them.
    # "%P" passes in what the text WOULD be if the keystroke is allowed.
    relic_check = (window.register(limit_relic_length), "%P")
    xp_check = (window.register(xp_characters_only), "%P")

    # One True/False switch for the whole window: are the Restored xp lines
    # showing? Every relic block watches it, and so does the bottom of the
    # window, so changing it once updates everything.
    show_xp = tk.BooleanVar(value=SHOW_XP_AT_START)

    # Load saved data, then build each relic's two lines from it
    saved_rows = load_data()
    rows = []  # one dictionary of variables per relic
    for index in range(NUM_ITEMS):
        row = make_relic_block(content, index, relic_check, xp_check,
                               saved_rows[index], show_xp,
                               on_pool_click=lambda i: toggle_pool(i),
                               first_row=first_row)
        rows.append(row)

    # ---------- Each material's culture ----------
    # Read from the wiki's Materials (Archaeology) page and saved in
    # cultures_data.json, so it's only downloaded when something is missing.
    cultures = load_cultures()   # {"imperial steel": "Zarosian", ...}

    def update_cultures():
        """Downloads every material's culture again and saves it.
        Returns True if that worked. If the wiki can't be reached, the
        list stays as it was, and anything not in it shows as Agnostic."""
        if not WIKI_AVAILABLE:
            return False
        try:
            new_cultures = fetch_material_cultures()
        except WikiError:
            return False
        # Change the dictionary in place (rather than making a new one),
        # so culture_of() below sees the new list straight away.
        cultures.clear()
        cultures.update(new_cultures)
        save_cultures(cultures)
        return True

    def culture_of(material_name):
        """A material's culture, or Agnostic if the Materials page doesn't
        list it (like Sapphire)."""
        culture = cultures.get(material_name.lower(), AGNOSTIC)
        if culture.lower() == AGNOSTIC.lower():
            return AGNOSTIC   # same spelling every time, so it's one section
        return culture

    # ---------- Materials ----------
    def prepare_materials(materials, download_icons):
        """Adds what the panels need to each material: its culture, whether
        it can be clicked, and its icon from your computer (downloading any
        icon that isn't saved yet, if download_icons is True). Used for both
        the whole collection's materials and one relic's."""
        prepared = []
        for material in materials:
            icon_file = icon_file_for(material["name"], material["icon_url"],
                                      download=download_icons)
            culture = culture_of(material["name"])
            prepared.append({"name": material["name"],
                             "quantity": material["quantity"],
                             "culture": culture,
                             # only non-agnostic materials open Sources
                             "clickable": culture != AGNOSTIC,
                             "icon_file": icon_file})
        return prepared

    def show_materials(collection_title, materials, download_icons):
        """Puts a collection's material totals into the materials panel."""
        fill_materials(collection_title, prepare_materials(materials, download_icons))

    # Show the materials saved from last time. Only icons already in the
    # icons folder are used here, so opening the tracker doesn't wait on
    # the internet. The one exception: if there are materials to show but
    # the culture list has never been downloaded, it's downloaded now, once.
    saved_collection, saved_materials, saved_relic_materials = load_materials()
    if saved_materials and not cultures:
        update_cultures()
    show_materials(saved_collection, saved_materials, download_icons=False)

    # ---------- Which collection is showing ----------
    # A dictionary used as a small container that the functions below can
    # all read and change:
    #   "title"     the collection showing now ("" for relics typed by hand)
    #   "materials" its material totals
    #   "relic_materials"  each relic's own materials, in relic order
    #               (None if they've never been downloaded for this collection)
    #   "paused"    True while put_on_screen() is filling in the rows, so
    #               auto-save doesn't save half-filled rows along the way
    current = {"title": saved_collection, "materials": saved_materials,
               "relic_materials": saved_relic_materials, "paused": False}

    def save_everything():
        """Saves what's on screen: the current relics file, plus a copy
        filed under the showing collection's name."""
        save_data(rows)
        save_collection_state(current["title"], rows, current["materials"],
                              current["relic_materials"])

    def put_on_screen(row_values, collection_title, materials, relic_materials,
                      download_icons):
        """Replaces every relic on screen with row_values (a list of plain
        values, like load_data() gives), and makes collection_title the
        collection showing, with its materials (totals and per relic)."""
        current["paused"] = True          # don't save while rows are half-filled
        for row, values in zip(rows, row_values):
            row["level"].set(values["level"])
            row["relic"].set(values["relic"])
            row["count"].set(values["count"])
            row["restore_xp"].set(values["restore_xp"])
            row["total_xp"].set(values["total_xp"])
        current["paused"] = False

        current["title"] = collection_title
        current["materials"] = materials
        current["relic_materials"] = relic_materials
        save_materials(collection_title, materials, relic_materials)
        save_everything()                 # now save the finished rows, once
        show_materials(collection_title, materials, download_icons)

        # The pool holds relics from the collection that was showing, so it
        # starts again empty. Its panel closes too.
        pool.clear()
        panels["pool"] = False
        show_pool()
        arrange_panels()

    # ---------- Bottom of the window (below the last relic) ----------
    # Each relic used 2 grid rows (0-1, 2-3, ...), so the next free row
    # is NUM_ITEMS * 2. Layout:
    #
    #   ──────────────────────────────────────────────
    #                 Grand Total XP:  [✓]  12,345      <- only while XP shows
    #   [Clear]                 [Show XP] [Show Materials]
    divider_row = first_row + NUM_ITEMS * 2
    grand_row = divider_row + 1
    buttons_row = divider_row + 2

    divider = tk.Frame(content, bg=BORDER, height=1)
    divider.grid(row=divider_row, column=0, columnspan=7, sticky="ew",
                 padx=12, pady=(0, 10))

    def clear_all():
        """Resets every count to 0. The relic names, restore xp, materials
        and collection all stay as they are.
        Each relic's Total XP is blanked too: a total is count x xp, so
        with every count at 0 an old total would be wrong. Press ✓ to
        recalculate whenever you like.
        Only the collection showing is reset; other collections keep
        their counts. Asks first, because this can't be undone."""
        name = current["title"] or "every artefact"
        if not messagebox.askyesno(
                "Clear", f"Reset all counts for {name} to 0?\nThis can't be undone.",
                parent=window):
            return

        # Same idea as put_on_screen(): pause auto-save while changing many
        # values, then save the finished result once.
        current["paused"] = True
        for row in rows:
            row["count"].set(0)
            row["total_xp"].set("")   # this also updates the grand total
        current["paused"] = False
        save_everything()

        show_status(f"Counts reset to 0 for {name}.")

    clear_button = make_text_button(content, "Clear", clear_all)
    clear_button.grid(row=buttons_row, column=1, sticky="w", padx=(0, 0), pady=(0, 4), ipady=3)

    # Grand total row. The ✓ sits in column 2 (under every relic's ✓)
    # and the number in column 3 like each relic's Total XP.
    grand_total_title = make_label(content, "Grand Total XP:", bold=True)
    grand_total_title.grid(row=grand_row, column=2, sticky="e", padx=(0, 10), pady=(0, 10))

    def calculate_all():
        """Does what clicking every relic's ✓ would do, one after another.
        Relics with an empty restore xp box are skipped, the same as
        clicking their ✓ would (their old total, if any, stays)."""
        for row in rows:
            row["calculate"]()

    calculate_all_button = make_square_button(content, "✓", calculate_all)
    calculate_all_button.grid(row=grand_row, column=3, pady=(0, 10))

    grand_total_label = make_label(content, "0", bold=True)
    grand_total_label.config(width=22, anchor="w")
    grand_total_label.grid(row=grand_row, column=4, columnspan=3, sticky="w",
                           padx=(4, 12), pady=(0, 10))

    # ---------- Show XP / Hide XP button ----------
    def toggle_xp():
        """Flips the switch. The relic blocks and update_bottom() below
        are all watching show_xp, so they react on their own."""
        show_xp.set(not show_xp.get())

    # The Show XP and Show Materials buttons sit together in one small
    # frame on the right of the buttons row, so they stay side by side.
    toggle_buttons = tk.Frame(content, bg=BG)
    toggle_buttons.grid(row=buttons_row, column=2, columnspan=5, sticky="e",
                        padx=(0, 12), pady=(0, 4))

    # width=8 keeps the button the same size for "Show XP" and "Hide XP"
    xp_button = make_text_button(toggle_buttons, "Show XP", toggle_xp, width=8)
    xp_button.pack(side="left", ipady=3)

    def update_bottom(*args):
        """Shows the grand total row only while XP shows, and keeps the
        button's text matching what a click will do."""
        grand_total_widgets = (grand_total_title, calculate_all_button, grand_total_label)
        if show_xp.get():
            for widget in grand_total_widgets:
                widget.grid()
            xp_button.config(text="Hide XP")
        else:
            for widget in grand_total_widgets:
                widget.grid_remove()
            xp_button.config(text="Show XP")

    show_xp.trace_add("write", update_bottom)
    update_bottom()  # start hidden or shown, to match show_xp

    # ---------- Show Materials / Hide Materials button ----------
    # The same idea as show_xp: one True/False switch, watched by a function
    # that does the showing and hiding.
    materials_open = tk.BooleanVar(value=SHOW_MATERIALS_AT_START)

    def toggle_materials():
        materials_open.set(not materials_open.get())

    # width=14 keeps the button the same size for both labels
    materials_button = make_text_button(toggle_buttons, "Show Materials",
                                        toggle_materials, width=14)
    materials_button.pack(side="left", padx=(8, 0), ipady=3)

    def arrange_panels():
        """Shows exactly the panels that are open, always in the same order
        to the right of the relics: the pool, then all the materials, then
        sources.
        It takes every panel away (pack_forget) and packs the open ones back
        in order. pack() places things left to right in the order they're
        packed, so this is the simplest way to be sure the order is right,
        whichever panel was opened first. The left column is never touched,
        so nothing in it moves; the window just widens or shrinks."""
        # Sources come from clicking a material in one of the two materials
        # panels, so they close when neither of those is open.
        if not panels["pool"] and not materials_open.get():
            panels["sources"] = False

        for panel in (pool_panel, materials_panel, sources_panel):
            panel.pack_forget()
        if panels["pool"]:
            pool_panel.pack(side="left", fill="y")
        if materials_open.get():
            materials_panel.pack(side="left", fill="y")
        if panels["sources"]:
            sources_panel.pack(side="left", fill="y")

    def update_materials_panel(*args):
        """Show Materials / Hide Materials: opens or closes the panel and
        keeps the button's text matching what a click will do."""
        if materials_open.get():
            materials_button.config(text="Hide Materials")
        else:
            materials_button.config(text="Show Materials")
        arrange_panels()

    # ---------- The pool: materials of the relics you've picked ----------
    # Each relic's chevron adds that relic's materials to the pool (›) or
    # takes them out again (‹). The pool panel shows the total of every
    # relic in the pool, split by culture. The pool lives in memory only:
    # it's kept while the tracker is open, even with its panel closed.
    #   pool maps a relic's position on screen to its name and materials:
    #       {0: {"name": "Venator dagger", "materials": [...]}, ...}
    pool = {}

    def pooled_materials():
        """Adds together the materials of every relic in the pool. A material
        needed by two relics shows once, with both quantities added."""
        totals = {}   # lowercase name -> that material, with its quantity so far
        for index in sorted(pool):
            for material in pool[index]["materials"]:
                key = material["name"].lower()
                if key in totals:
                    totals[key]["quantity"] += material["quantity"]
                else:
                    totals[key] = dict(material)   # a copy, so the pool is untouched
        return list(totals.values())

    def show_pool():
        """Fills the pool panel from the pool and sets every relic's chevron:
        ‹ for relics in the pool, › for the rest. Doesn't open or close
        the panel."""
        names = ", ".join(pool[index]["name"] or f"Artefact {index + 1}"
                          for index in sorted(pool))
        if pool:
            empty_message = "No materials for these artefacts."
        else:
            empty_message = "Click an artefact's › to add its materials."
        fill_pool(names, prepare_materials(pooled_materials(), download_icons=True),
                  empty_message)
        for index, row in enumerate(rows):
            row["show_in_pool"](index in pool)

    def change_pool():
        """Runs after a relic is added or removed: shows the change and opens
        the pool panel, so you can see what happened."""
        show_pool()
        panels["pool"] = True
        arrange_panels()

    def close_pool():
        """The × on the pool panel: hides it. The pool itself is kept."""
        panels["pool"] = False
        arrange_panels()

    def toggle_pool(index):
        """A relic's chevron. › adds that relic's materials to the pool;
        ‹ takes them out."""
        if index in pool:
            del pool[index]
            change_pool()
            return

        # Collections saved before per-relic materials existed don't have
        # them yet. Download the collection page once to get them (counts
        # and everything else stay exactly as they are).
        if current["relic_materials"] is None and current["title"]:
            if not WIKI_AVAILABLE:
                show_status("Needs two libraries: pip install requests beautifulsoup4",
                            is_error=True)
                return
            show_status("Loading...")
            window.update_idletasks()   # show "Loading..." before the download
            try:
                _, _, _, relic_materials = fetch_collection(current["title"])
            except WikiError as problem:
                show_status(str(problem), is_error=True)
                return
            current["relic_materials"] = relic_materials
            save_materials(current["title"], current["materials"], relic_materials)
            save_everything()
            show_status(f"Loaded each artefact's materials for {current['title']}.")

        relic_materials = current["relic_materials"] or []
        materials = relic_materials[index] if index < len(relic_materials) else []
        pool[index] = {"name": rows[index]["relic"].get(), "materials": materials}
        change_pool()

    # ---------- Sources panel (opens when a material is clicked) ----------
    def open_sources_panel():
        panels["sources"] = True
        arrange_panels()

    def close_sources():
        panels["sources"] = False
        arrange_panels()

    def open_sources(material_name):
        """Shows a material's sources with a rarity from 1/10 to 1/2,
        lowest level first. Uses the copy saved in sources_data.json if
        there is one; otherwise downloads the material's wiki page first."""
        sources = load_sources(material_name)
        if sources is None:
            if not WIKI_AVAILABLE:
                fill_sources(material_name, [],
                             "Needs two libraries: pip install requests beautifulsoup4")
                open_sources_panel()
                return
            fill_sources(material_name, [], "Loading...")
            open_sources_panel()
            window.update_idletasks()   # show "Loading..." before the download
            try:
                sources = fetch_material_sources(material_name)
            except WikiError as problem:
                fill_sources(material_name, [], str(problem))
                return
            save_sources(material_name, sources)

        chosen = common_sources(sources)
        if chosen:
            message = ""
        else:
            message = f"No sources with a rarity between {rarity_range_text()}."
        fill_sources(material_name, chosen, message)
        open_sources_panel()

    materials_open.trace_add("write", update_materials_panel)
    update_materials_panel()  # start open or closed, to match the setting

    def update_grand_total(*args):
        """Adds up every relic's total_xp. Relics that haven't been
        calculated yet (total_xp is "") count as 0."""
        grand_total = 0
        for row in rows:
            total_text = row["total_xp"].get()
            if total_text != "":
                grand_total += int(total_text)
        grand_total_label.config(text=f"{grand_total:,}")

    # Recalculate the grand total whenever any relic's total changes
    for row in rows:
        row["total_xp"].trace_add("write", update_grand_total)
    update_grand_total()  # run once now so loaded totals are added up

    # Auto-save: whenever any value changes, save it, including the copy
    # filed under the showing collection's name, so that copy is always
    # up to date when you switch away.
    # trace_add("write", ...) means "call this function whenever this
    # variable's value is changed". *args soaks up details we don't need.
    def on_change(*args):
        if current["paused"]:
            return  # put_on_screen() is mid-way through; it saves when done
        save_everything()

    for row in rows:
        for key in ("relic", "count", "restore_xp", "total_xp"):
            row[key].trace_add("write", on_change)

    # Also save once more when the window is closed, just to be safe
    def on_close():
        save_everything()
        window.destroy()

    window.protocol("WM_DELETE_WINDOW", on_close)

    # ---------- Wiki loader (top of the window) ----------
    # Layout:   Collection:  [ Zarosian I            ]  [Load]
    #           Loaded 9 artefacts from Zarosian I.
    collection = tk.StringVar(value=current["title"])  # starts with what's showing

    make_label(loader, "Collection:").grid(row=0, column=0, sticky="w", padx=(0, 6))

    title_check = (window.register(lambda text: len(text) <= 120), "%P")
    collection_box = make_text_box(loader, collection, title_check)
    collection_box.grid(row=0, column=1, sticky="ew", padx=(0, 10), ipady=4)
    loader.columnconfigure(1, weight=1)  # the box takes up any spare width

    if current["title"]:
        first_message = "Type a collection and press Load to switch."
    else:
        first_message = "Type a wiki page name and press Load."
    status_label = tk.Label(loader, text=first_message,
                            bg=BG, fg=MUTED, font=("Segoe UI", 9), anchor="w")
    status_label.grid(row=1, column=0, columnspan=3, sticky="w", pady=(4, 0))

    def show_status(message, is_error=False):
        status_label.config(text=message, fg=ERROR if is_error else MUTED)

    def tracker_has_data():
        """True if anything has been typed, counted or calculated."""
        for row in rows:
            if (row["relic"].get() or row["restore_xp"].get()
                    or row["count"].get() or row["total_xp"].get()):
                return True
        return False

    def load_collection(event=None):
        """Load button: switch to a collection.
          - One you've loaded before comes back exactly as you left it,
            from collections_data.json. No internet needed.
          - A new one is read from the wiki, with every count at 0.
        The collection you're leaving is always saved under its own name
        first, so switching never loses anything."""
        title, _ = wiki_title_and_address(collection.get())
        if not title:
            show_status("Type a collection name.", is_error=True)
            return
        if title.lower() == current["title"].lower():
            show_status(f"{current['title']} is already showing.")
            return

        saved = load_collection_state(title)
        if saved is not None:
            # ---- Loaded before: bring it back from your computer ----
            title, row_values, materials, relic_materials = saved
            message = f"Damaged artfect collection for {title}"
            if any(values["relic"] and not values["level"] for values in row_values):
                show_status("Loading levels...")
                window.update_idletasks()
                row_values = fill_levels(row_values, title)
        else:
            # ---- New: read it from the wiki ----
            if not WIKI_AVAILABLE:
                show_status("Needs two libraries: pip install requests beautifulsoup4",
                            is_error=True)
                return

            # Show "Loading..." straight away. update_idletasks() redraws the
            # window now, before the download (which pauses the window briefly).
            show_status("Loading...")
            window.update_idletasks()

            try:
                title, artefacts, materials, relic_materials = fetch_collection(
                    collection.get())
            except WikiError as problem:
                show_status(str(problem), is_error=True)
                return

            row_values = artefacts_to_rows(artefacts)
            message = f"Loaded {len(artefacts)} artefacts from {title}."
            if len(artefacts) > NUM_ITEMS:
                message = (f"{title} has {len(artefacts)} artefacts; "
                           f"the first {NUM_ITEMS} were loaded.")

        # Relics typed in by hand don't belong to a collection, so they
        # can't be filed away under a name. Check before replacing them.
        if not current["title"] and tracker_has_data():
            confirmed = messagebox.askyesno(
                "Load collection",
                "The artefacts showing now aren't from a wiki collection, so they\n"
                f"can't be saved under one. Replace them with {title}?",
                parent=window,
            )
            if not confirmed:
                show_status("Load cancelled. Nothing was changed.")
                return

        # File away the collection we're leaving (already saved by auto-save,
        # but this makes sure), then show the new one. Icons not saved yet
        # are downloaded here, so a new collection can take a moment.
        save_everything()

        # Cultures: if a material isn't in the saved culture list, the wiki
        # may have added it since the list was downloaded, so download the
        # list again. Only for a new collection (or if there's no list at
        # all yet), so switching to a saved collection stays offline.
        missing = [m for m in materials if m["name"].lower() not in cultures]
        if missing and (saved is None or not cultures):
            show_status("Loading material cultures...")
            window.update_idletasks()
            update_cultures()

        if saved is None and materials:
            show_status("Loading material icons...")
            window.update_idletasks()
        put_on_screen(row_values, title, materials, relic_materials, download_icons=True)

        show_status(message)
        collection.set(title)  # tidy up a pasted link into just the title

    load_button = make_text_button(loader, "Load", load_collection)
    load_button.grid(row=0, column=2, ipady=3)

    # Pressing Enter in the collection box does the same as clicking Load
    collection_box.bind("<Return>", load_collection)

    use_dark_title_bar(window)
    window.mainloop()


if __name__ == "__main__":
    main()