"""
xp_text.py
Rules for what can go in a restore xp box, and how that text becomes
a number. No Tkinter here: these functions only take text and give
back True/False or a number, so they're easy to test on their own.
"""

from settings import MAX_XP_DIGITS, MAX_XP_LENGTH


def is_valid_xp_text(text):
    """True if text is allowed in a restore xp box. That means:
      - only the characters 0-9, commas and a decimal point
      - at most one decimal point
      - no more than MAX_XP_DIGITS digits before the decimal point
    Examples that pass: "1234", "1,234", "2,566.7", "5,678,910", ""
    Examples that fail: "12a", "-5", "1.2.3", "1 234" """
    if text == "":
        return True
    if len(text) > MAX_XP_LENGTH:
        return False
    for character in text:
        if character not in "0123456789,.":
            return False
    if text.count(".") > 1:
        return False
    whole_part = text.split(".")[0].replace(",", "")
    return len(whole_part) <= MAX_XP_DIGITS


def xp_text_to_int(text):
    """Turns what's typed in a restore xp box into a whole number.
    Commas are removed and anything after the decimal point is dropped:
        "1,234"     -> 1234
        "5,678,910" -> 5678910
        "2,566.7"   -> 2566
        ".5"        -> 0
    Returns None if there are no digits at all (e.g. the box holds just ",")."""
    if not any(character.isdigit() for character in text):
        return None
    whole_part = text.split(".")[0].replace(",", "")
    if whole_part == "":
        return 0
    return int(whole_part)


def xp_characters_only(proposed_text):
    """Restore xp box: allow digits, commas and one decimal point.
    Typing a letter, space or minus sign is simply blocked.
    (Tkinter calls this on every keystroke; see main() in tracker.py.)"""
    return is_valid_xp_text(proposed_text)