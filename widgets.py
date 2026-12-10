"""
widgets.py
The building blocks of the window: labels, text boxes, square buttons,
the two lines for each relic, the materials and sources panels,
and the dark title bar.
main() in tracker.py puts these together into the full window.
"""

import sys
import tkinter as tk

from settings import (
    MAX_RELIC_LENGTH, MAX_COUNT, BUTTON_SIZE, ICON_SIZE,
    BG, FIELD_BG, BUTTON_BG, BUTTON_HOVER, BORDER, TEXT, MUTED, AGNOSTIC,
)
from xp_text import is_valid_xp_text, xp_text_to_int


# =====================================================================
# Input checks (run on every keystroke or paste)
# =====================================================================

def limit_relic_length(proposed_text):
    """Relic box: allow anything up to MAX_RELIC_LENGTH characters."""
    return len(proposed_text) <= MAX_RELIC_LENGTH


def paste_cleaned(event):
    """Replaces the normal Ctrl+V paste in a restore xp box.
    Text copied from a web page often carries hidden spaces or a line break
    (e.g. "2,566.7 " or "2,566.7\\n"). Those would make the whole paste get
    rejected, so they're stripped out before the text goes in."""
    box = event.widget
    try:
        clipboard = box.clipboard_get()
    except tk.TclError:
        return "break"  # clipboard empty or not text

    cleaned = "".join(clipboard.split())  # removes every kind of whitespace

    # Work out where the paste goes. If text is highlighted, the paste
    # replaces it (like normal pasting); otherwise it goes at the cursor.
    current = box.get()
    if box.selection_present():
        start = box.index("sel.first")
        end = box.index("sel.last")
    else:
        start = end = box.index("insert")
    result = current[:start] + cleaned + current[end:]

    # Only change the box if the result is allowed, so a bad paste
    # leaves whatever was already there untouched.
    if is_valid_xp_text(result):
        box.delete(0, "end")
        box.insert(0, result)
        box.icursor(start + len(cleaned))  # cursor ends after the pasted text

    return "break"  # stop Tkinter's own paste from also running


# =====================================================================
# Building the window
# =====================================================================

def make_label(parent, text, bold=False):
    """A plain white text label on the dark background."""
    weight = "bold" if bold else "normal"
    return tk.Label(parent, text=text, bg=BG, fg=TEXT, font=("Segoe UI", 10, weight))


def make_text_box(parent, variable, validate_cmd):
    """A dark text box linked to `variable`, checked by `validate_cmd`."""
    return tk.Entry(
        parent,
        textvariable=variable,
        width=MAX_RELIC_LENGTH,
        bg=FIELD_BG,
        fg=TEXT,
        insertbackground=TEXT,       # the blinking cursor color
        relief="flat",
        font=("Segoe UI", 10),
        highlightthickness=1,
        highlightbackground=BORDER,  # outline when not selected
        highlightcolor=TEXT,         # outline when you're typing in it
        validate="key",
        validatecommand=validate_cmd,
    )


def make_square_button(parent, symbol, command, symbol_size=12):
    """Builds a square button. Tkinter sizes buttons by text, not pixels,
    so the button sits inside a fixed-size frame that forces it square.
    symbol_size is the symbol's font size; the chevrons use a bigger one
    because › and ‹ are thin."""
    holder = tk.Frame(parent, width=BUTTON_SIZE, height=BUTTON_SIZE, bg=BG)
    holder.pack_propagate(False)  # stop the frame shrinking to fit the button

    button = tk.Button(
        holder,
        text=symbol,
        command=command,
        bg=BUTTON_BG,
        fg=TEXT,
        activebackground=BUTTON_HOVER,
        activeforeground=TEXT,
        relief="flat",
        bd=0,
        font=("Segoe UI", symbol_size, "bold"),
        cursor="hand2",
    )
    button.pack(fill="both", expand=True)

    # Simple hover effect
    button.bind("<Enter>", lambda event: button.config(bg=BUTTON_HOVER))
    button.bind("<Leave>", lambda event: button.config(bg=BUTTON_BG))
    return holder


def make_text_button(parent, text, command, width=None):
    """A button sized to its text, like Clear, Load and Show XP.
    `width` (in characters) is optional; give one when the text changes,
    so the button doesn't change size. Returns the button itself, so its
    text can be changed later with button.config(text=...)."""
    button = tk.Button(
        parent,
        text=text,
        command=command,
        width=width,
        bg=BUTTON_BG,
        fg=TEXT,
        activebackground=BUTTON_HOVER,
        activeforeground=TEXT,
        relief="flat",
        bd=0,
        padx=10,
        font=("Segoe UI", 10, "bold"),
        cursor="hand2",
    )
    button.bind("<Enter>", lambda event: button.config(bg=BUTTON_HOVER))
    button.bind("<Leave>", lambda event: button.config(bg=BUTTON_BG))
    return button


def make_relic_block(parent, index, relic_check, xp_check, saved_row, show_xp,
                     on_pool_click, first_row):
    """Builds the two lines for one relic, using the grid's columns like this:

        col 0           col 1            col 2   col 3        col 4   col 5
        Relic:        [ relic box     ]   [-]     count        [+]     [›]
        Restored xp:  [ restore xp box]   [✓]     Total XP: 1,234 ....

    The chevron at the end of the Relic line runs on_pool_click(index).
    It shows › while this relic is not in the pool (click to add its
    materials) and ‹ once it is (click to remove them). The caller tells
    it which by calling the show_in_pool function returned below.

    `show_xp` is a True/False Tkinter variable shared by every relic.
    Each relic watches it and hides or shows its own Restored xp line,
    so one click of the Show XP button updates all of them.

    Returns a dictionary holding this relic's four Tkinter variables
    (so main() can save them) plus its calculate function (so the
    grand total's ✓ can run every relic's calculation at once)."""
    relic_line = first_row + index * 2   # grid row for the "Artefact:" line
    xp_line = relic_line + 1             # grid row for the "Restored xp:" line

    # Tkinter variables. Each widget linked to one stays in sync with it.
    level = tk.StringVar(value=saved_row["level"])  # from the wiki; not typed in
    relic = tk.StringVar(value=saved_row["relic"])
    count = tk.IntVar(value=saved_row["count"])
    restore_xp = tk.StringVar(value=saved_row["restore_xp"])
    total_xp = tk.StringVar(value=saved_row["total_xp"])  # "" = not calculated

    # ---------- Line 1: Artefact ----------
    # The level is shown in the leftmost column (its heading is above the
    # first relic). It only shows; it can't be typed over.
    level_label = tk.Label(parent, textvariable=level, width=4,
                           bg=BG, fg=TEXT, font=("Segoe UI", 10, "bold"))
    level_label.grid(row=relic_line, column=0, padx=(12, 6), pady=(4, 2))

    relic_label = make_label(parent, "Artefact:")
    relic_label.grid(row=relic_line, column=1, sticky="e", padx=(0, 6), pady=(4, 2))

    relic_box = make_text_box(parent, relic, relic_check)
    relic_box.grid(row=relic_line, column=2, sticky="ew", padx=(0, 10), pady=(4, 2), ipady=4)

    def decrease():
        if count.get() > 0:  # at 0, do nothing
            count.set(count.get() - 1)

    def increase():
        if count.get() < MAX_COUNT:  # at 99, do nothing
            count.set(count.get() + 1)

    minus_button = make_square_button(parent, "−", decrease)  # proper minus sign
    minus_button.grid(row=relic_line, column=3, pady=(4, 2))

    count_label = tk.Label(parent, textvariable=count, width=3,
                           bg=BG, fg=TEXT, font=("Segoe UI", 12, "bold"))
    count_label.grid(row=relic_line, column=4, padx=4, pady=(4, 2))

    plus_button = make_square_button(parent, "+", increase)
    plus_button.grid(row=relic_line, column=5, padx=(0, 6), pady=(4, 2))

    # The chevron. `index` is this function's own argument (not a loop
    # variable), so the lambda always gets the right one.
    pool_button = make_square_button(
        parent, "\u203a", lambda: on_pool_click(index), symbol_size=18)
    pool_button.grid(row=relic_line, column=6, sticky="w", padx=(0, 12), pady=(4, 2))

    # make_square_button returns a holder frame; the button itself is inside it
    pool_chevron = pool_button.winfo_children()[0]

    def show_in_pool(in_pool):
        """\u203a while this relic isn't in the pool, \u2039 once it is."""
        pool_chevron.config(text="\u2039" if in_pool else "\u203a")

    # Kept in a list so their spacing can change when the xp line is hidden
    relic_line_widgets = [level_label, relic_label, relic_box, minus_button,
                          count_label, plus_button, pool_button]

    # ---------- Line 2: Restored xp ----------
    # The bottom padding of 16 is the gap before the next relic starts.
    xp_label = make_label(parent, "Restored xp:")
    xp_label.grid(row=xp_line, column=1, sticky="e", padx=(0, 6), pady=(2, 16))

    xp_box = make_text_box(parent, restore_xp, xp_check)
    xp_box.grid(row=xp_line, column=2, sticky="ew", padx=(0, 10), pady=(2, 16), ipady=4)
    xp_box.bind("<<Paste>>", paste_cleaned)  # Ctrl+V strips stray spaces first

    def calculate_total():
        """Check button: restore xp (as an int) times the current count.
        "2,566.7" is read as 2566 before multiplying."""
        xp = xp_text_to_int(restore_xp.get())
        if xp is None:
            return  # no digits typed, nothing to calculate
        total_xp.set(str(xp * count.get()))

    check_button = make_square_button(parent, "✓", calculate_total)  # ✓
    check_button.grid(row=xp_line, column=3, pady=(2, 16))

    # Fixed width so the window doesn't jump in size when a total appears.
    # columnspan=3 lets it stretch across columns 4, 5 and 6.
    total_label = make_label(parent, "", bold=True)
    total_label.config(width=22, anchor="w")
    total_label.grid(row=xp_line, column=4, columnspan=3, sticky="w",
                     padx=(4, 12), pady=(2, 16))

    # Show "Total XP: ..." whenever total_xp changes (and blank if it's "")
    def update_total_label(*args):
        text = total_xp.get()
        if text == "":
            total_label.config(text="")
        else:
            total_label.config(text=f"Total XP: {int(text):,}")  # 1234 -> 1,234

    # Only show the check button when the xp line is showing AND something
    # is typed in the restore xp box.
    # grid_remove() hides a widget but remembers where it goes;
    # grid() with no arguments puts it back in the same spot.
    def update_check_button(*args):
        if show_xp.get() and restore_xp.get() != "":
            check_button.grid()
        else:
            check_button.grid_remove()

    # Show or hide the whole Restored xp line to match show_xp.
    # The values stay in their variables while hidden, so nothing is lost:
    # counts, xp and totals are all still there (and still saved).
    def update_xp_line(*args):
        if show_xp.get():
            for widget in (xp_label, xp_box, total_label):
                widget.grid()
            for widget in relic_line_widgets:
                widget.grid_configure(pady=(4, 2))   # xp line provides the gap
        else:
            for widget in (xp_label, xp_box, total_label):
                widget.grid_remove()
            for widget in relic_line_widgets:
                widget.grid_configure(pady=(4, 16))  # relic line provides the gap
        update_check_button()

    total_xp.trace_add("write", update_total_label)
    restore_xp.trace_add("write", update_check_button)
    show_xp.trace_add("write", update_xp_line)
    update_total_label()   # run once now so loaded values show straight away
    update_xp_line()       # start hidden or shown, to match show_xp

    # "calculate" is this relic's check-button function itself (no brackets,
    # so it isn't run here). main() can call row["calculate"]() later to
    # do exactly what clicking this relic's ✓ does. "show_in_pool" sets
    # this relic's chevron, as described above.
    return {"level": level, "relic": relic, "count": count,
            "restore_xp": restore_xp, "total_xp": total_xp,
            "calculate": calculate_total, "show_in_pool": show_in_pool}


def group_by_culture(materials):
    """Splits materials into sections, one per culture, in the order the
    panel shows them: every named culture first (in the order they first
    appear), then Agnostic last. Returns a list of (culture, materials):
        [("Zarosian", [imperial steel, tyrian purple, ...]),
         ("Agnostic", [third age iron, goldrune, ...])]
    Cultures with no materials don't appear at all."""
    sections = {}   # culture -> its materials; dictionaries keep the order
                    # in which things were first added
    for material in materials:
        culture = material.get("culture") or AGNOSTIC
        sections.setdefault(culture, []).append(material)
    # setdefault(key, []) means "give me the list for this culture, making
    # an empty one first if there isn't one yet"

    agnostic = sections.pop(AGNOSTIC, [])   # take Agnostic out...
    ordered = list(sections.items())
    if agnostic:
        ordered.append((AGNOSTIC, agnostic))  # ...and put it back at the end
    return ordered


def make_materials_panel(parent, on_material_click=None, on_close=None):
    """Builds the materials panel that opens on the right, divided by
    culture, with that collection's culture on top and Agnostic below:

        | Materials
        | Zarosian I
        |
        | Zarosian
        | [icon]  Imperial steel      24
        | [icon]  Tyrian purple       14
        | ──────────────────────────────
        | Agnostic
        | [icon]  Third Age iron      74
        | ...

    The same panel is used twice: for the whole collection (Show Materials),
    and for the pool of relics' materials. If on_close is given, an × button
    at the top right runs it. It only hides the panel; the pool itself is
    kept.

    on_material_click is a function to run when a material is clicked,
    given the material's name. Only materials marked "clickable" (the
    non-agnostic ones) respond; the rest do nothing when clicked.

    Returns (panel, fill_panel):
        panel       the frame itself, for main() to show or hide
        fill_panel  a function: fill_panel(subtitle, materials,
                    empty_message="Nothing loaded yet.") replaces whatever
                    the panel is showing. The subtitle (the collection or
                    relic name) shows under "Materials"; if there are no
                    materials, empty_message shows instead. Each material
                    is a dictionary with "name", "quantity", "culture",
                    "clickable" and "icon_file" (where its icon is saved,
                    or None)."""
    panel = tk.Frame(parent, bg=BG)

    # A thin vertical line down the left edge, separating it from the relics
    tk.Frame(panel, bg=BORDER, width=1).pack(side="left", fill="y", pady=12)

    inside = tk.Frame(panel, bg=BG)
    inside.pack(side="left", fill="both", expand=True, padx=12, pady=12)
    inside.columnconfigure(1, minsize=150)  # room for long material names

    # Tkinter only shows a picture while Python still has hold of it. If the
    # only reference is inside a function that has finished, Python throws
    # the picture away and the icon goes blank. Keeping every picture in
    # this list (which lives as long as the panel) prevents that.
    pictures = []

    def add_material_line(line, material):
        """One material: icon, name and the number needed, on grid row `line`."""
        # The icon sits in a fixed-size frame (the same holder idea as
        # the square buttons), so the names line up even if an icon
        # is missing or a different size.
        holder = tk.Frame(inside, width=ICON_SIZE, height=ICON_SIZE, bg=BG)
        holder.pack_propagate(False)
        holder.grid(row=line, column=0, pady=2)

        if material.get("icon_file"):
            try:
                picture = tk.PhotoImage(file=str(material["icon_file"]))
            except tk.TclError:
                picture = None  # the file isn't a picture Tkinter can read
            if picture is not None:
                pictures.append(picture)
                tk.Label(holder, image=picture, bg=BG).pack(expand=True)

        name_label = make_label(inside, material["name"])
        name_label.grid(row=line, column=1, sticky="w", padx=(8, 12))
        make_label(inside, f"{material['quantity']:,}", bold=True).grid(
            row=line, column=2, sticky="e")

        if on_material_click and material.get("clickable"):
            # Clicking the name (or the icon) runs on_material_click.
            # name=material["name"] stores this material's name in the
            # lambda now. Without it, every lambda made in the loop would
            # look up `material` when clicked, and they'd all get the
            # LAST material in the list.
            def clicked(event, name=material["name"]):
                on_material_click(name)

            for widget in [name_label, holder] + holder.winfo_children():
                widget.bind("<Button-1>", clicked)
                widget.config(cursor="hand2")

            # Underline the name while the mouse is over it, like a link
            name_label.bind("<Enter>", lambda event: name_label.config(
                font=("Segoe UI", 10, "underline")))
            name_label.bind("<Leave>", lambda event: name_label.config(
                font=("Segoe UI", 10)))

    def fill_panel(subtitle, materials, empty_message="Nothing loaded yet."):
        # Remove whatever was showing before, then build it again
        for widget in inside.winfo_children():
            widget.destroy()
        pictures.clear()

        # The \u00d7 (if there is one) sits on the heading row, so it never
        # overlaps the subtitle underneath
        make_label(inside, "Materials", bold=True).grid(
            row=0, column=0, columnspan=2 if on_close else 3, sticky="w")
        if on_close:
            make_square_button(inside, "\u00d7", on_close, symbol_size=14).grid(
                row=0, column=2, sticky="ne")

        if not materials:
            subtitle = f"{subtitle}: {empty_message}" if subtitle else empty_message
        tk.Label(inside, text=subtitle, bg=BG, fg=MUTED, font=("Segoe UI", 9),
                 anchor="w", justify="left", wraplength=230).grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(0, 6))

        line = 2  # the next free grid row
        for section_number, (culture, section) in enumerate(group_by_culture(materials)):
            if section_number > 0:
                # A thin line between sections
                tk.Frame(inside, bg=BORDER, height=1).grid(
                    row=line, column=0, columnspan=3, sticky="ew", pady=(8, 4))
                line += 1

            make_label(inside, culture, bold=True).grid(
                row=line, column=0, columnspan=3, sticky="w", pady=(4, 2))
            line += 1

            for material in section:
                add_material_line(line, material)
                line += 1

    fill_panel("", [])  # start empty until main() fills it
    return panel, fill_panel


def make_sources_panel(parent, on_close):
    """Builds the panel that opens to the right of the materials panel
    when a material is clicked:

        | Keramos
        | Sources:
        | Prodromoi remains      Level 42
        | Monoceros remains      Level 48
        | ...
        | [Close]

    on_close is the function the Close button runs.

    Returns (panel, fill_panel):
        panel       the frame itself, for main() to show or hide
        fill_panel  a function: fill_panel(material_name, sources, message="")
                    replaces whatever the panel is showing. Each source is
                    a dictionary with "source" and "level". `message` is an
                    optional line shown under "Sources:", such as
                    "Loading..." or why nothing is listed."""
    panel = tk.Frame(parent, bg=BG)

    # A thin vertical line down the left edge, like the materials panel
    tk.Frame(panel, bg=BORDER, width=1).pack(side="left", fill="y", pady=12)

    inside = tk.Frame(panel, bg=BG)
    inside.pack(side="left", fill="both", expand=True, padx=12, pady=12)

    def fill_panel(material_name, sources, message=""):
        for widget in inside.winfo_children():
            widget.destroy()

        make_label(inside, material_name, bold=True).grid(
            row=0, column=0, columnspan=2, sticky="w")
        make_label(inside, "Sources:").grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(6, 4))

        line = 2  # the next free grid row
        if message:
            tk.Label(inside, text=message, bg=BG, fg=MUTED, font=("Segoe UI", 9),
                     anchor="w", justify="left", wraplength=220).grid(
                row=line, column=0, columnspan=2, sticky="w", pady=(0, 4))
            line += 1

        for source in sources:
            level = source["level"] if source["level"] is not None else "N/A"
            make_label(inside, source["source"]).grid(
                row=line, column=0, sticky="w", pady=2)
            # padx=(24, 0) is the space between the source and its level
            make_label(inside, f"Level {level}").grid(
                row=line, column=1, sticky="e", padx=(24, 0), pady=2)
            line += 1

        make_text_button(inside, "Close", on_close).grid(
            row=line, column=0, columnspan=2, sticky="w", pady=(12, 0), ipady=3)

    return panel, fill_panel


def use_dark_title_bar(window):
    """On Windows 11, switches the window's title bar to dark mode too.
    Safely does nothing on other systems or older Windows versions."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        window.update()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        dark = ctypes.c_int(1)
        DWMWA_USE_IMMERSIVE_DARK_MODE = 20
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, ctypes.byref(dark), ctypes.sizeof(dark)
        )
    except Exception:
        pass