"""
wiki.py
Reading a collection page on the RuneScape Wiki and pulling out its
Artefacts table: each artefact's name and restore xp, plus the material
totals from the table's Total row. Also reads the Materials (Archaeology)
page to find which culture each material belongs to, and a material's own
page for its Sources table.

Needs two extra libraries, installed once with:
    pip install requests beautifulsoup4
If they're missing, the rest of the tracker still works; WIKI_AVAILABLE
is False and the Load button explains what to install.
"""

import re
from urllib.parse import quote, unquote, urljoin

from settings import WIKI_PAGE_ADDRESS, USER_AGENT, WIKI_TIMEOUT, MATERIALS_PAGE

# The wiki libraries are optional. If they aren't installed, the tracker
# still opens; only the Load button explains what's missing.
try:
    import requests
    from bs4 import BeautifulSoup
    WIKI_AVAILABLE = True
except ImportError:
    WIKI_AVAILABLE = False


class WikiError(Exception):
    """A problem loading from the wiki, with a message meant for the user.
    `class WikiError(Exception)` makes a new kind of error that behaves like
    any other Python error; it just lets us tell our own messages apart."""


def wiki_title_and_address(user_text):
    """Turns what was typed into a page title and its web address.
    Accepts a title or a full link:
        "Zarosian I"                            -> "Zarosian I"
        "https://runescape.wiki/w/Zarosian_I"   -> "Zarosian I"
    Wiki addresses use _ instead of spaces, and quote() makes any other
    unusual characters (like ') safe to put in a web address."""
    text = user_text.strip()
    if "/w/" in text:                        # a pasted link: keep the part after /w/
        text = text.split("/w/", 1)[1]
    text = text.split("#")[0].split("?")[0]  # drop "#Artefacts" or "?..." endings
    title = unquote(text).replace("_", " ").strip()
    title = title[:1].upper() + title[1:]   # the wiki capitalizes the first letter
    address = WIKI_PAGE_ADDRESS + quote(title.replace(" ", "_"))
    return title, address


# =====================================================================
# Turning an HTML table into a grid
# =====================================================================

def table_to_grid(table):
    """Turns an HTML table into a list of rows, each a list of cells.

    Each item is the cell itself (not just its text), because the
    Materials cells hold icons as well as text. cell_text() below gets
    the text out of a cell whenever that's all we need.

    Wiki tables often have one cell covering several rows (rowspan) or
    columns (colspan). On Zarosian I, two artefacts share one "Level 5"
    cell. If we just read each row's cells in order, the second row would
    be one cell short and every column after it would be shifted.
    So a cell that spans 2 rows is placed in both rows, and a cell that
    spans 2 columns is placed in both columns. After that, column 4 is
    always column 4 in every row."""
    grid = []
    carried = {}  # column number -> [rows still to fill, cell] for rowspans

    for tr in table.find_all("tr"):
        if tr.find_parent("table") is not table:
            continue  # this row belongs to a smaller table inside this one

        row = []

        def fill_carried_columns():
            """Fill any columns at the current position still covered
            by a cell from a row above."""
            while len(row) in carried:
                column = len(row)
                rows_left, carried_cell = carried[column]
                row.append(carried_cell)
                if rows_left == 1:
                    del carried[column]
                else:
                    carried[column] = [rows_left - 1, carried_cell]

        for cell in tr.find_all(["th", "td"], recursive=False):
            fill_carried_columns()
            columns = span_size(cell, "colspan")
            rows = span_size(cell, "rowspan")
            for _ in range(columns):
                if rows > 1:
                    carried[len(row)] = [rows - 1, cell]
                row.append(cell)
        fill_carried_columns()

        grid.append(row)
    return grid


def span_size(cell, attribute):
    """Reads a cell's colspan or rowspan, treating missing or odd values as 1."""
    try:
        return max(1, int(cell.get(attribute, 1)))
    except (TypeError, ValueError):
        return 1


def cell_text(cell):
    """All the text in a cell, with pieces separated by single spaces."""
    return cell.get_text(" ", strip=True)


# =====================================================================
# Finding and reading the Artefacts table
# =====================================================================

def read_collection(html):
    """Finds the table with "Artefact" and "XP" headers and returns
    (artefacts, materials, relic_materials):
        artefacts:       [("Venator dagger", "305.1", "5"), ...]
        materials:       the Total row's materials, each like
                         {"name": "Imperial steel", "quantity": 24,
                          "icon_url": "https://runescape.wiki/images/Imperial_steel.png"}
        relic_materials: one list of materials per artefact, in the same
                         order as artefacts: relic_materials[0] is what
                         artefacts[0] (Venator dagger) needs
    materials is an empty list if the table has no Materials total.
    Returns None if the page has no such table."""
    soup = BeautifulSoup(html, "html.parser")

    for table in soup.find_all("table"):
        grid = table_to_grid(table)

        # The header is normally the first row; look a little further
        # in case a title row sits above it.
        for header_index, header in enumerate(grid[:3]):
            headings = [cell_text(cell).lower() for cell in header]
            if "artefact" in headings and "xp" in headings:
                artefacts, relic_materials = read_artefact_rows(grid, header_index, headings)
                materials = read_material_totals(grid, header_index, headings)
                return artefacts, materials, relic_materials

    return None


def is_total_row(row):
    """True for the Total row at the bottom of the table."""
    return bool(row) and cell_text(row[0]).lower().startswith("total")


def read_artefact_rows(grid, header_index, headings):
    """Reads the name, xp and level out of every row under the header, and
    that artefact's own materials. Returns (artefacts, relic_materials), two
    lists in the same order (see read_collection). Each artefact is
    (name, xp, level), where level is text like "5" or "" if the page has none."""
    xp_column = headings.index("xp")
    artefact_column = headings.index("artefact")
    materials_column = headings.index("materials") if "materials" in headings else None
    # The Level column, if the table has one ("Level" in its header)
    level_column = next((column for column, heading in enumerate(headings)
                         if "level" in heading), None)

    # The name could be in the "Artefact" column or a blank-headed column
    # next to it (picture columns have blank headings too). These are the
    # columns to look through, from "Artefact" up to "XP".
    name_columns = [column for column in range(artefact_column, xp_column)
                    if headings[column] in ("artefact", "")]

    artefacts = []
    relic_materials = []
    for row in grid[header_index + 1:]:
        if len(row) <= xp_column:
            continue  # too short to be an artefact row
        if is_total_row(row):
            continue  # the Total row at the bottom

        # First non-empty text in the name columns, skipping the damaged
        # variant. Picture cells have no text, so they're skipped too.
        name = ""
        for column in name_columns:
            text = cell_text(row[column])
            if text and "damaged" not in text.lower():
                name = text
                break

        # The first number in the XP cell, e.g. "305.1" or "1,234.5".
        # This ignores anything else that might be in the cell (like a
        # footnote marker).
        xp_match = re.search(r"\d[\d,]*(?:\.\d+)?", cell_text(row[xp_column]))

        # The first number in the Level cell, e.g. "5". On Zarosian I one
        # Level cell covers two artefacts; table_to_grid() already copies it
        # into both rows, so each one reads it.
        level = ""
        if level_column is not None and level_column < len(row):
            level_match = re.search(r"\d+", cell_text(row[level_column]))
            if level_match:
                level = level_match.group()

        if name and xp_match:
            artefacts.append((name, xp_match.group(), level))
            # This artefact's materials, read the same way as the Total row's.
            # Added in the same step as the artefact, so the two lists can
            # never get out of step with each other.
            if materials_column is not None and materials_column < len(row):
                relic_materials.append(read_materials_cell(row[materials_column]))
            else:
                relic_materials.append([])

    return artefacts, relic_materials


# =====================================================================
# Reading the material totals
# =====================================================================

# One material in a Materials cell: a number, a × (or an x), then the name.
# The name runs until the next "number ×" or the end of the text, so
# "24 × Imperial steel 14 × Tyrian purple" splits into two materials.
MATERIAL_PATTERN = re.compile(r"(\d[\d,]*)\s*[×xX]\s*(.+?)(?=\s*\d[\d,]*\s*[×xX]\s|$)")

# The wiki describes each icon as "RuneScape inventory image of <name>"
ICON_DESCRIPTION_START = "runescape inventory image of "


def read_material_totals(grid, header_index, headings):
    """Finds the Materials cell in the Total row and reads every material
    in it. Returns [] if there's no Materials column or no Total row."""
    if "materials" not in headings:
        return []
    materials_column = headings.index("materials")

    for row in grid[header_index + 1:]:
        if is_total_row(row) and materials_column < len(row):
            return read_materials_cell(row[materials_column])
    return []


def read_materials_cell(cell):
    """Reads "24 × Imperial steel", "14 × Tyrian purple", ... out of one
    Materials cell, matching each material to its icon."""
    # First, collect the icons in the cell: material name -> icon address
    icon_urls = {}
    for image in cell.find_all("img"):
        # Pages that load images lazily keep the real address in data-src
        address = image.get("data-src") or image.get("src")
        name = icon_material_name(image)
        if address and name:
            icon_urls[name.lower()] = urljoin(WIKI_PAGE_ADDRESS, address)

    # Then read the text: the icons themselves have no text, so this is
    # just the numbers and names
    materials = []
    for match in MATERIAL_PATTERN.finditer(cell_text(cell)):
        quantity = int(match.group(1).replace(",", ""))
        name = match.group(2).strip(" ;,")
        icon_url = icon_urls.get(name.lower()) or standard_icon_url(name)
        materials.append({"name": name, "quantity": quantity, "icon_url": icon_url})
    return materials


def icon_material_name(image):
    """Works out which material an icon shows, from its description
    ("RuneScape inventory image of Third Age iron") or, failing that,
    its file name ("/images/Third_Age_iron.png?0ba66")."""
    description = (image.get("alt") or "").strip()
    if description.lower().startswith(ICON_DESCRIPTION_START):
        return description[len(ICON_DESCRIPTION_START):].strip()

    address = image.get("data-src") or image.get("src") or ""
    file_name = unquote(address.split("?")[0].rsplit("/", 1)[-1])
    if file_name.lower().endswith(".png"):
        return file_name[:-4].replace("_", " ")
    return ""


def standard_icon_url(name):
    """The wiki stores each item's icon at /images/<Name>.png, so this is
    where to look if the page itself didn't include one."""
    return urljoin(WIKI_PAGE_ADDRESS, "/images/" + quote(name.replace(" ", "_")) + ".png")


# =====================================================================
# Reading each material's culture
# =====================================================================

def read_material_cultures(html):
    """Reads the table on the Materials (Archaeology) page that has
    "Material" and "Culture" headers, and returns every material's culture:
        {"third age iron": "Agnostic", "imperial steel": "Zarosian",
         "keramos": "Saradominist", ...}
    Names are in lowercase so looking them up doesn't depend on capitals.
    Returns {} if the page has no such table."""
    soup = BeautifulSoup(html, "html.parser")
    cultures = {}

    for table in soup.find_all("table"):
        grid = table_to_grid(table)
        for header_index, header in enumerate(grid[:3]):
            headings = [cell_text(cell).lower() for cell in header]
            if "material" not in headings or "culture" not in headings:
                continue
            material_column = headings.index("material")
            culture_column = headings.index("culture")

            # The name is in the "Material" column or the blank-headed
            # column(s) right after it (one of them is the picture), the
            # same layout as the Artefact column on collection pages.
            name_columns = [material_column]
            column = material_column + 1
            while column < len(headings) and headings[column] in ("", "material"):
                name_columns.append(column)
                column += 1

            for row in grid[header_index + 1:]:
                if len(row) <= max(name_columns + [culture_column]):
                    continue
                name = ""
                for column in name_columns:
                    name = cell_text(row[column])
                    if name:
                        break
                culture = cell_text(row[culture_column])
                if name and culture:
                    cultures[name.lower()] = culture
            break  # this table is done; look at the next one

    return cultures


# =====================================================================
# Reading a material's Sources table
# =====================================================================

def read_material_sources(html):
    """Reads every Sources table on a material's page (the ones with
    "Source" and "Rarity" headers) and returns every source in them:
        [{"source": "Prodromoi remains", "level": 42, "rarity": "3/10"},
         {"source": "Material cache (keramos)", "level": 42, "rarity": "Always"},
         {"source": "Ancient casket", "level": None, "rarity": "1/81"}, ...]
    All of them are kept here; sources.py decides which ones to show.
    "level" is None when the page has no number for it (like "N/A")."""
    soup = BeautifulSoup(html, "html.parser")
    sources = []

    for table in soup.find_all("table"):
        grid = table_to_grid(table)
        for header_index, header in enumerate(grid[:3]):
            headings = [cell_text(cell).lower() for cell in header]
            if "source" not in headings or "rarity" not in headings:
                continue
            source_column = headings.index("source")
            rarity_column = headings.index("rarity")
            level_column = None
            for column, heading in enumerate(headings):
                if "level" in heading:          # "Level" or e.g. "Combat level"
                    level_column = column
                    break

            # The name is in the "Source" column or blank-headed column(s)
            # right after it, the same layout as the other tables.
            name_columns = [source_column]
            column = source_column + 1
            while column < len(headings) and headings[column] in ("", "source"):
                name_columns.append(column)
                column += 1

            for row in grid[header_index + 1:]:
                if len(row) <= max(name_columns + [rarity_column]):
                    continue
                name = ""
                for column in name_columns:
                    name = cell_text(row[column])
                    if name:
                        break
                if not name:
                    continue

                level = None
                if level_column is not None and level_column < len(row):
                    level_match = re.search(r"\d+", cell_text(row[level_column]))
                    if level_match:
                        level = int(level_match.group())

                sources.append({"source": name, "level": level,
                                "rarity": cell_text(row[rarity_column])})
            break  # this table is done; look at the next one

    return sources


# =====================================================================
# Downloading pages
# =====================================================================

def fetch_page(user_text):
    """Downloads a wiki page and returns (page title, page HTML).
    Only the page itself is requested, one at a time. The wiki's robots.txt
    doesn't block page addresses for programs like this one.
    Raises WikiError with a readable message if anything goes wrong."""
    title, address = wiki_title_and_address(user_text)
    if not title:
        raise WikiError("Type a collection name first, e.g. Zarosian I")

    try:
        response = requests.get(address, headers={"User-Agent": USER_AGENT},
                                timeout=WIKI_TIMEOUT)
    except requests.RequestException:
        raise WikiError("Couldn't reach the wiki. Check your internet connection.")

    if response.status_code == 404:
        raise WikiError(f'No wiki page called "{title}". Check the spelling.')
    if response.status_code != 200:
        raise WikiError(f"The wiki answered with error {response.status_code}. "
                        "Try again in a minute.")
    return title, response.text


def fetch_collection(user_text):
    """Downloads a collection page and returns
    (page title, artefacts, materials, relic_materials); see read_collection.
    Raises WikiError with a readable message if anything goes wrong."""
    title, html = fetch_page(user_text)
    collection = read_collection(html)
    if not collection or not collection[0]:
        raise WikiError(f'"{title}" has no Artefacts table with an XP column.')
    artefacts, materials, relic_materials = collection
    return title, artefacts, materials, relic_materials


def fetch_material_cultures():
    """Downloads the Materials (Archaeology) page and returns every
    material's culture (see read_material_cultures).
    Raises WikiError if the page can't be downloaded or read."""
    title, html = fetch_page(MATERIALS_PAGE)
    cultures = read_material_cultures(html)
    if not cultures:
        raise WikiError(f'"{title}" has no table with a Culture column.')
    return cultures


def fetch_material_sources(material_name):
    """Downloads a material's wiki page and returns every source in its
    Sources table (see read_material_sources).
    Raises WikiError if the page can't be downloaded."""
    title, html = fetch_page(material_name)
    return read_material_sources(html)