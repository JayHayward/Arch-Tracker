"""
settings.py
Every value you might want to tweak, in one place.
The other files import what they need from here, so a change here
applies across the whole tracker.
"""

from pathlib import Path

# ---------- Sizes and limits ----------
NUM_ITEMS = 9             # how many relics
MAX_RELIC_LENGTH = 30     # max characters in each relic box
MAX_XP_DIGITS = 7         # max whole-number digits in restore xp (up to 9,999,999)
MAX_XP_LENGTH = 20        # max characters in a restore xp box, commas/decimals included
MAX_COUNT = 99            # counter won't go above this
BUTTON_SIZE = 28          # width/height of the square buttons, in pixels
SHOW_XP_AT_START = False  # True = the Restored xp lines show when the tracker opens
SHOW_MATERIALS_AT_START = False  # True = the materials panel is open when the tracker opens
ICON_SIZE = 36            # width/height of the space each material icon sits in, in pixels

# ---------- Colors (dark grey theme) ----------
BG = "#262624"            # window background
FIELD_BG = "#30302e"      # text box background
BUTTON_BG = "#3a3a37"     # button background
BUTTON_HOVER = "#4a4a46"  # button background when the mouse is over it
BORDER = "#4a4a46"        # text box outline
TEXT = "#ffffff"          # all text, numbers and symbols
MUTED = "#a8a8a3"         # quieter text for status messages
ERROR = "#f08c7a"         # status messages when something goes wrong

# ---------- Save file ----------
# Path(__file__).parent is the folder this file lives in (arch_tracker),
# so the save file always sits next to the program no matter where
# you run it from.
SAVE_FILE = Path(__file__).parent / "item_tracker_data.json"

# The loaded collection's material totals, kept separate so the relic
# save file above stays exactly the same shape it has always been.
MATERIALS_FILE = Path(__file__).parent / "materials_data.json"

# Every collection you've loaded, each with its own relics, counts, restore
# xp, totals and materials, so switching back to one brings them all back.
COLLECTIONS_FILE = Path(__file__).parent / "collections_data.json"

# Every material's culture, read once from the wiki's Materials page
CULTURES_FILE = Path(__file__).parent / "cultures_data.json"

# Each material's sources, read from its wiki page the first time you click it
SOURCES_FILE = Path(__file__).parent / "sources_data.json"

# Material icons are downloaded once into this folder and reused after that
ICONS_FOLDER = Path(__file__).parent / "icons"

# ---------- Wiki ----------
WIKI_PAGE_ADDRESS = "https://runescape.wiki/w/"
# The wiki asks tools to say who they are, so it can tell them apart from browsers
USER_AGENT = "ArchTracker/1.1 (personal Python tool; https://github.com/JayHayward)"
WIKI_TIMEOUT = 10         # seconds to wait for the wiki before giving up

# The wiki page that lists every material's culture
MATERIALS_PAGE = "Materials (Archaeology)"
# The culture for materials that don't belong to one, and for anything the
# Materials page doesn't list (like Sapphire)
AGNOSTIC = "Agnostic"

# Clicking a non-agnostic material lists its sources whose rarity is a
# number from SOURCE_RARITY_MIN to SOURCE_RARITY_MAX (both included)
SOURCE_RARITY_MIN = 1 / 10
SOURCE_RARITY_MAX = 1 / 2