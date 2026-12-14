import re
import unicodedata


def slugify(text, max_len=60):
    """'Zażółć gęślą jaźń!' -> 'zazolc-gesla-jazn'. ASCII only, words joined with '-', at most max_len chars,
    never cut in the middle of a word (unless the first word alone is longer than max_len)."""
    # 'ł' / 'Ł' have no Unicode decomposition, so NFKD would drop them; map them explicitly.
    text = text.replace("ł", "l").replace("Ł", "L")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    if len(slug) <= max_len:
        return slug
    if slug[max_len] == "-":
        # The cut falls exactly on a word boundary.
        return slug[:max_len]
    # Cut would split a word: back up to the last word boundary that fits.
    boundary = slug.rfind("-", 0, max_len)
    if boundary > 0:
        return slug[:boundary]
    # The first word alone is longer than max_len: hard-cut it, as the docstring allows.
    return slug[:max_len]
