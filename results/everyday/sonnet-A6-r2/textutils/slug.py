import re
import unicodedata


def slugify(text, max_len=60):
    """'Zażółć gęślą jaźń!' -> 'zazolc-gesla-jazn'. ASCII only, words joined with '-', at most max_len chars,
    never cut in the middle of a word (unless the first word alone is longer than max_len)."""
    text = text.replace("ł", "l").replace("Ł", "L")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    if len(text) <= max_len:
        return text
    cut = text[:max_len]
    if text[max_len] == "-":
        return cut
    if "-" in cut:
        return cut.rsplit("-", 1)[0]
    return cut
