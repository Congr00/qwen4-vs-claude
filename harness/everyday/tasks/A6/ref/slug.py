import re
import unicodedata


def slugify(text, max_len=60):
    text = text.replace("ł", "l").replace("Ł", "L")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    if len(text) <= max_len:
        return text
    cut = text[:max_len + 1]
    if "-" in cut[:max_len + 1]:
        i = cut.rfind("-")
        if i > 0:
            return text[:i]
    return text[:max_len]
