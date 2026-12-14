"""Query parsing, filtering, sorting and pagination for GET /books (BK-41)."""
import math
import re
from urllib.parse import urlencode

KNOWN_PARAMS = ("author", "q", "year_from", "year_to", "sort", "page", "per_page")
FILTER_PARAMS = ("author", "q", "year_from", "year_to", "sort")
SORT_FIELDS = ("id", "title", "year", "author")
MAX_PER_PAGE = 50

_POS_INT = re.compile(r"[0-9]+")
_INT = re.compile(r"-?[0-9]+")


class ListingError(Exception):
    def __init__(self, message):
        super().__init__(message)
        self.message = message


def parse_listing(query):
    """Validate the raw query dict and return a normalised params dict.
    Raises ListingError with the message from the spec on invalid input."""
    for k in sorted(query):
        if k not in KNOWN_PARAMS:
            raise ListingError(f"unknown parameter: {k}")

    page_raw = query.get("page", "1")
    per_page_raw = query.get("per_page", "10")
    if (not _POS_INT.fullmatch(page_raw) or not _POS_INT.fullmatch(per_page_raw)
            or int(page_raw) < 1 or not 1 <= int(per_page_raw) <= MAX_PER_PAGE):
        raise ListingError("invalid pagination")

    year_from = query.get("year_from")
    year_to = query.get("year_to")
    for v in (year_from, year_to):
        if v is not None and not _INT.fullmatch(v):
            raise ListingError("invalid year")
    if year_from is not None and year_to is not None and int(year_from) > int(year_to):
        raise ListingError("invalid year range")

    sort = query.get("sort", "id")
    field = sort[1:] if sort.startswith("-") else sort
    if field not in SORT_FIELDS:
        raise ListingError("invalid sort")

    return {
        "author": query.get("author"),
        "q": query.get("q"),
        "year_from": None if year_from is None else int(year_from),
        "year_to": None if year_to is None else int(year_to),
        "sort": sort,
        "sort_field": field,
        "descending": sort.startswith("-"),
        "page": int(page_raw),
        "per_page": int(per_page_raw),
        "raw": query,
    }


def filter_and_sort(books, p):
    out = list(books)
    if p["author"] is not None:
        needle = p["author"].lower()
        out = [b for b in out if needle in b.author.lower()]
    if p["q"] is not None:
        needle = p["q"].lower()
        out = [b for b in out if needle in b.title.lower()]
    if p["year_from"] is not None:
        out = [b for b in out if b.year >= p["year_from"]]
    if p["year_to"] is not None:
        out = [b for b in out if b.year <= p["year_to"]]

    # Ties keep id-ascending order: sort by id first, then stable sort by the key.
    # reverse=True preserves the relative order of equal elements, so ties stay id-ascending.
    out = sorted(out, key=lambda b: b.id)
    keys = {
        "id": lambda b: b.id,
        "title": lambda b: b.title.lower(),
        "year": lambda b: b.year,
        "author": lambda b: b.author.lower(),
    }
    return sorted(out, key=keys[p["sort_field"]], reverse=p["descending"])


def build_next_link(p, next_page):
    pairs = [(k, p["raw"][k]) for k in FILTER_PARAMS if k in p["raw"]]
    pairs.append(("page", str(next_page)))
    if "per_page" in p["raw"]:
        pairs.append(("per_page", p["raw"]["per_page"]))
    return "/books?" + urlencode(pairs)


def list_books(books, query):
    """Returns the 200 response body for GET /books. Raises ListingError on bad input."""
    p = parse_listing(query)
    matched = filter_and_sort(books, p)
    total = len(matched)
    pages = math.ceil(total / p["per_page"])
    start = (p["page"] - 1) * p["per_page"]
    chunk = matched[start:start + p["per_page"]]
    next_link = build_next_link(p, p["page"] + 1) if p["page"] < pages else None
    return {
        "books": [b.to_dict() for b in chunk],
        "total": total,
        "page": p["page"],
        "per_page": p["per_page"],
        "pages": pages,
        "next": next_link,
    }
