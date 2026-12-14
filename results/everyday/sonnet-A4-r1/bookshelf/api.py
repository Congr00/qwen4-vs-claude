"""Tiny request router used by the HTTP layer. A request is a dict:
{"method": "GET", "path": "/books", "query": {"k": "v"}, "body": {...}} and a response is (status, body_dict)."""
from urllib.parse import urlencode
from .models import validate_book


KNOWN = ("author", "q", "year_from", "year_to", "sort", "page", "per_page")
SORTS = {"id": lambda b: b.id, "title": lambda b: b.title.lower(),
         "year": lambda b: b.year, "author": lambda b: b.author.lower()}


def _int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def list_books(store, query):
    for k in sorted(query):
        if k not in KNOWN:
            return 400, {"error": f"unknown parameter: {k}"}
    page = _int(query.get("page", "1"))
    per_page = _int(query.get("per_page", "10"))
    if page is None or per_page is None or page < 1 or per_page < 1 or per_page > 50:
        return 400, {"error": "invalid pagination"}
    yf = yt = None
    if "year_from" in query:
        yf = _int(query["year_from"])
    if "year_to" in query:
        yt = _int(query["year_to"])
    if (("year_from" in query and yf is None) or ("year_to" in query and yt is None)):
        return 400, {"error": "invalid year"}
    if yf is not None and yt is not None and yf > yt:
        return 400, {"error": "invalid year range"}
    sort = query.get("sort", "id")
    desc = sort.startswith("-")
    field = sort[1:] if desc else sort
    if field not in SORTS:
        return 400, {"error": "invalid sort"}

    books = store.all()
    if "author" in query:
        books = [b for b in books if query["author"].lower() in b.author.lower()]
    if "q" in query:
        books = [b for b in books if query["q"].lower() in b.title.lower()]
    if yf is not None:
        books = [b for b in books if b.year >= yf]
    if yt is not None:
        books = [b for b in books if b.year <= yt]
    books = sorted(books, key=lambda b: b.id)  # tie-break: id ascending
    books = sorted(books, key=SORTS[field], reverse=desc)
    total = len(books)
    pages = -(-total // per_page)
    start = (page - 1) * per_page
    nxt = None
    if page < pages:
        params = [(k, query[k]) for k in KNOWN[:5] if k in query]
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
            key = (fields["title"].lower(), fields["author"].lower())
            if any((b.title.lower(), b.author.lower()) == key for b in store.all()):
                return 409, {"error": "duplicate"}
            return 201, store.add(fields).to_dict()
    if len(parts) == 2 and parts[0] == "books" and parts[1].isdigit():
        b = store.get(int(parts[1]))
        if method == "GET":
            return (200, b.to_dict()) if b else (404, {"error": "not found"})
        if method == "DELETE":
            return (204, {}) if store.delete(int(parts[1])) else (404, {"error": "not found"})
    return 404, {"error": "no route"}
