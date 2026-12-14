import re
import unicodedata


def slugify(text, max_len=60):
    """'Zażółć gęślą jaźń!' -> 'zazolc-gesla-jazn'. ASCII only, words joined with '-', at most max_len chars,
    never cut in the middle of a word (unless the first word alone is longer than max_len)."""
    # Polish ł/Ł have no Unicode decomposition, so map them explicitly before NFKD drops them.
    text = text.replace("ł", "l").replace("Ł", "L")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    if len(text) <= max_len:
        return text
    words = text.split("-")
    result = words[0]
    if len(result) > max_len:
        # The first word alone is too long: the docstring allows cutting it.
        return result[:max_len]
    for word in words[1:]:
        if len(result) + 1 + len(word) > max_len:
            break
        result += "-" + word
    return result
