"""Filtering, sorting and pagination for GET /books (ticket BK-41)."""
import math
import re
from urllib.parse import urlencode

FILTER_PARAMS = ("author", "q", "year_from", "year_to", "sort")
KNOWN_PARAMS = ("author", "q", "year_from", "year_to", "sort", "page", "per_page")
SORT_FIELDS = ("id", "title", "year", "author")
MAX_PER_PAGE = 50

_POS_INT = re.compile(r"[0-9]+")
_INT = re.compile(r"[+-]?[0-9]+")


def _positive(value):
    if value is None or not _POS_INT.fullmatch(value):
        return None
    n = int(value)
    return n if n > 0 else None


def list_books(store, query):
    """Returns (status, body) for GET /books given the query dict."""
    for name in sorted(query):
        if name not in KNOWN_PARAMS:
            return 400, {"error": f"unknown parameter: {name}"}

    page = _positive(query.get("page", "1"))
    per_page = _positive(query.get("per_page", "10"))
    if page is None or per_page is None or per_page > MAX_PER_PAGE:
        return 400, {"error": "invalid pagination"}

    for name in ("year_from", "year_to"):
        if name in query and not _INT.fullmatch(query[name]):
            return 400, {"error": "invalid year"}
    year_from = int(query["year_from"]) if "year_from" in query else None
    year_to = int(query["year_to"]) if "year_to" in query else None
    if year_from is not None and year_to is not None and year_from > year_to:
        return 400, {"error": "invalid year range"}

    sort = query.get("sort", "id")
    desc = sort.startswith("-")
    field = sort[1:] if desc else sort
    if field not in SORT_FIELDS:
        return 400, {"error": "invalid sort"}

    books = store.all()  # ordered by id ascending, which gives the tie-break order
    if "author" in query:
        needle = query["author"].lower()
        books = [b for b in books if needle in b.author.lower()]
    if "q" in query:
        needle = query["q"].lower()
        books = [b for b in books if needle in b.title.lower()]
    if year_from is not None:
        books = [b for b in books if b.year >= year_from]
    if year_to is not None:
        books = [b for b in books if b.year <= year_to]

    if field != "id":
        if field in ("title", "author"):
            key = lambda b: getattr(b, field).lower()
        else:
            key = lambda b: b.year
        # sort() with reverse=True keeps equal elements in their original order,
        # so ties stay in id-ascending order in both directions.
        books.sort(key=key, reverse=desc)
    elif desc:
        books.sort(key=lambda b: b.id, reverse=True)

    total = len(books)
    pages = math.ceil(total / per_page)
    start = (page - 1) * per_page
    chunk = books[start:start + per_page]

    next_link = None
    if page < pages:
        params = [(name, query[name]) for name in FILTER_PARAMS if name in query]
        params.append(("page", str(page + 1)))
        if "per_page" in query:
            params.append(("per_page", str(per_page)))
        next_link = "/books?" + urlencode(params)

    return 200, {
        "books": [b.to_dict() for b in chunk],
        "total": total,
        "page": page,
        "per_page": per_page,
        "pages": pages,
        "next": next_link,
    }
