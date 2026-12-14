"""Tiny request router used by the HTTP layer. A request is a dict:
{"method": "GET", "path": "/books", "query": {"k": "v"}, "body": {...}} and a response is (status, body_dict)."""
import re
from urllib.parse import urlencode

from .models import validate_book

FILTER_PARAMS = ["author", "q", "year_from", "year_to", "sort"]
KNOWN_PARAMS = set(FILTER_PARAMS) | {"page", "per_page"}
SORT_FIELDS = {
    "id": lambda b: b.id,
    "title": lambda b: b.title.casefold(),
    "year": lambda b: b.year,
    "author": lambda b: b.author.casefold(),
}


def _pos_int(s):
    if not re.fullmatch(r"[0-9]+", s) or int(s) < 1:
        return None
    return int(s)


def _int(s):
    try:
        return int(s)
    except ValueError:
        return None


def list_books(store, query):
    for name in sorted(query):
        if name not in KNOWN_PARAMS:
            return 400, {"error": f"unknown parameter: {name}"}
    page = _pos_int(query["page"]) if "page" in query else 1
    per_page = _pos_int(query["per_page"]) if "per_page" in query else 10
    if page is None or per_page is None or per_page > 50:
        return 400, {"error": "invalid pagination"}
    year_from = year_to = None
    if "year_from" in query:
        year_from = _int(query["year_from"])
    if "year_to" in query:
        year_to = _int(query["year_to"])
    if ("year_from" in query and year_from is None) or ("year_to" in query and year_to is None):
        return 400, {"error": "invalid year"}
    if year_from is not None and year_to is not None and year_from > year_to:
        return 400, {"error": "invalid year range"}
    sort = query.get("sort", "id")
    desc = sort.startswith("-")
    field = sort[1:] if desc else sort
    if field not in SORT_FIELDS:
        return 400, {"error": "invalid sort"}

    books = store.all()  # ordered by id ascending
    if "author" in query:
        books = [b for b in books if query["author"].casefold() in b.author.casefold()]
    if "q" in query:
        books = [b for b in books if query["q"].casefold() in b.title.casefold()]
    if year_from is not None:
        books = [b for b in books if b.year >= year_from]
    if year_to is not None:
        books = [b for b in books if b.year <= year_to]
    books.sort(key=SORT_FIELDS[field], reverse=desc)
    total = len(books)
    pages = -(-total // per_page)
    start = (page - 1) * per_page
    nxt = None
    if page < pages:
        params = [(k, query[k]) for k in FILTER_PARAMS if k in query]
        params += [("page", page + 1), ("per_page", per_page)]
        nxt = "/books?" + urlencode(params)
    return 200, {"books": [b.to_dict() for b in books[start:start + per_page]],
                 "total": total, "page": page, "per_page": per_page, "pages": pages, "next": nxt}


def handle(store, req):
    method, path = req["method"], req["path"].rstrip("/")
    parts = path.split("/")[1:]
    if parts == ["books"]:
        if method == "GET":
            return list_books(store, req.get("query") or {})
        if method == "POST":
            fields, err = validate_book(req.get("body") or {})
            if err:
                return 400, {"error": err}
            if any(b.title.casefold() == fields["title"].casefold()
                   and b.author.casefold() == fields["author"].casefold() for b in store.all()):
                return 409, {"error": "duplicate"}
            return 201, store.add(fields).to_dict()
    if len(parts) == 2 and parts[0] == "books" and parts[1].isdigit():
        b = store.get(int(parts[1]))
        if method == "GET":
            return (200, b.to_dict()) if b else (404, {"error": "not found"})
        if method == "DELETE":
            return (204, {}) if store.delete(int(parts[1])) else (404, {"error": "not found"})
    return 404, {"error": "no route"}
