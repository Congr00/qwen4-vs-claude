"""Filtered, sorted and paginated listing for ``GET /books`` (ticket BK-41)."""
import re
from urllib.parse import urlencode

ALLOWED_PARAMS = frozenset({"author", "q", "year_from", "year_to", "sort", "page", "per_page"})
# Filter params carried over into the "next" URL, in the prescribed order.
NEXT_PARAM_ORDER = ("author", "q", "year_from", "year_to", "sort")
SORT_FIELDS = ("id", "title", "year", "author")
DEFAULT_PER_PAGE = 10
MAX_PER_PAGE = 50

_POSITIVE_INT_RE = re.compile(r"^[0-9]+$")
_INT_RE = re.compile(r"^[+-]?[0-9]+$")


def _positive_int(value):
    """Return *value* as a positive int, or None if it is not a positive integer.

    Query values are strings as they come from the URL; real ints are accepted too.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value >= 1 else None
    if isinstance(value, str) and _POSITIVE_INT_RE.match(value):
        try:
            n = int(value)
        except ValueError:  # e.g. absurdly long digit strings
            return None
        return n if n >= 1 else None
    return None


def _int(value):
    """Return *value* as an int, or None if it is not an integer."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and _INT_RE.match(value):
        try:
            return int(value)
        except ValueError:
            return None
    return None


def _sort_key(field):
    if field == "title":
        return lambda b: b.title.lower()
    if field == "author":
        return lambda b: b.author.lower()
    if field == "year":
        return lambda b: b.year
    return lambda b: b.id


def list_books(store, query):
    """Handle ``GET /books`` with the given (string-valued) query params.

    Returns ``(status, body)``; body is the pagination envelope on success.
    Error checks happen in this order: unknown parameter, pagination, year, sort.
    """
    query = query or {}

    # Unknown query parameter; check alphabetically, report the first unknown one.
    for name in sorted(query):
        if name not in ALLOWED_PARAMS:
            return 400, {"error": f"unknown parameter: {name}"}

    # Pagination.
    page = _positive_int(query["page"]) if "page" in query else 1
    per_page = _positive_int(query["per_page"]) if "per_page" in query else DEFAULT_PER_PAGE
    if page is None or per_page is None or per_page > MAX_PER_PAGE:
        return 400, {"error": "invalid pagination"}

    # Year range (inclusive on both ends).
    year_from = _int(query["year_from"]) if "year_from" in query else None
    if "year_from" in query and year_from is None:
        return 400, {"error": "invalid year"}
    year_to = _int(query["year_to"]) if "year_to" in query else None
    if "year_to" in query and year_to is None:
        return 400, {"error": "invalid year"}
    if year_from is not None and year_to is not None and year_from > year_to:
        return 400, {"error": "invalid year range"}

    # Sort field; "-" prefix means descending.
    sort_field, descending = "id", False
    if "sort" in query:
        raw = query["sort"]
        if isinstance(raw, str) and raw.startswith("-"):
            descending = True
            raw = raw[1:]
        if not isinstance(raw, str) or raw not in SORT_FIELDS:
            return 400, {"error": "invalid sort"}
        sort_field = raw

    # Filtering: case-insensitive substring on author/title, inclusive year range.
    author_q = query.get("author")
    title_q = query.get("q")
    matches = []
    for b in store.all():  # id ascending
        if author_q is not None and author_q.lower() not in b.author.lower():
            continue
        if title_q is not None and title_q.lower() not in b.title.lower():
            continue
        if year_from is not None and b.year < year_from:
            continue
        if year_to is not None and b.year > year_to:
            continue
        matches.append(b)

    # Sort. The input order is id-ascending and the sort is stable, so ties in
    # the primary key keep id-ascending order regardless of direction.
    matches.sort(key=_sort_key(sort_field), reverse=descending)

    total = len(matches)
    pages = (total + per_page - 1) // per_page
    items = matches[(page - 1) * per_page:page * per_page]

    next_url = None
    if page < pages:
        # Keep the other given query parameters in the prescribed order, then
        # the new page number, then per_page (only if it was given).
        params = {k: query[k] for k in NEXT_PARAM_ORDER if k in query}
        params["page"] = page + 1
        if "per_page" in query:
            params["per_page"] = query["per_page"]
        next_url = "/books?" + urlencode(params)

    return 200, {
        "books": [b.to_dict() for b in items],
        "total": total,
        "page": page,
        "per_page": per_page,
        "pages": pages,
        "next": next_url,
    }