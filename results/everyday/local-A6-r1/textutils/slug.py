import re
import unicodedata

# Letters that have no NFKD decomposition into an ASCII base letter, so
# encode("ascii", "ignore") would silently drop them (issue #87: Polish ł/Ł).
# Map them explicitly; add further non-decomposing letters here if needed.
_TRANSLITERATE = str.maketrans({"ł": "l", "Ł": "L"})


def slugify(text, max_len=60):
    """'Zażółć gęślą jaźń!' -> 'zazolc-gesla-jazn'. ASCII only, words joined with '-', at most max_len chars,
    never cut in the middle of a word (unless the first word alone is longer than max_len)."""
    text = unicodedata.normalize("NFKD", text).translate(_TRANSLITERATE)
    text = text.encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    if len(text) > max_len:
        # Back up to the last separator at or before the cut point so a word
        # is never cut in half. A separator at index max_len means the word
        # ends exactly at the budget, so text[:max_len] already fits. If there
        # is no separator in range, the first word alone exceeds max_len and a
        # hard cut is the only option (per the docstring).
        separator = text.rfind("-", 0, max_len + 1)
        text = text[:separator] if separator != -1 else text[:max_len]
    return text
