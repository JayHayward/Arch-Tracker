"""
icons.py
Material icons: each one is downloaded from the wiki the first time it's
needed, saved into the icons folder, and read from there after that.
Materials are shared between collections (Third Age iron shows up in many),
so most icons are only ever downloaded once.

No Tkinter here: these functions only deal with files on your computer.
widgets.py turns a file into a picture in the window.
"""

import re

from settings import ICONS_FOLDER, USER_AGENT, WIKI_TIMEOUT
from wiki import WIKI_AVAILABLE

if WIKI_AVAILABLE:
    import requests

# Every PNG image file starts with these 8 bytes. Checking for them makes
# sure we only save real pictures, not an error page.
PNG_START = b"\x89PNG\r\n\x1a\n"


def icon_file_name(material_name):
    """A safe file name for a material's icon:
        "Third Age iron" -> "Third_Age_iron.png"
    Anything other than letters, numbers, - and _ becomes _, so odd
    characters in a name can't cause trouble on Windows."""
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", material_name.strip().replace(" ", "_"))
    return safe + ".png"


def icon_file_for(material_name, icon_url, download=True):
    """Returns where this material's icon is saved on your computer,
    downloading it first if it isn't saved yet.
    With download=False it only looks in the icons folder (used when the
    tracker opens, so starting up never waits on the internet).
    Returns None if there's no icon to show."""
    path = ICONS_FOLDER / icon_file_name(material_name)
    if path.exists():
        return path
    if not download or not WIKI_AVAILABLE or not icon_url:
        return None

    try:
        response = requests.get(icon_url, headers={"User-Agent": USER_AGENT},
                                timeout=WIKI_TIMEOUT)
    except requests.RequestException:
        return None
    if response.status_code != 200 or not response.content.startswith(PNG_START):
        return None

    try:
        ICONS_FOLDER.mkdir(exist_ok=True)  # create the folder the first time
        path.write_bytes(response.content)
    except OSError:
        return None  # e.g. the folder can't be written to; just show no icon
    return path