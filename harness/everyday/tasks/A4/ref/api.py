import math
from urllib.parse import urlencode
from .models import validate_book

ALLOWED = ["author", "page", "per_page", "q", "sort", "year_from", "year_to"]
ORDER = ["author", "q", "year_from", "year_to", "sort"]
SORTS = {"id", "title", "year", "author"}


def _int(v):
    try:
        return int(v) if str(v).strip().lstrip("-").isdigit() else None
    except ValueError:
        return None


def list_books(store, q):
    for k in sorted(q):
        if k not in ALLOWED:
            return 400, {"error": f"unknown parameter: {k}"}
    page, per = _int(q.get("page", "1")), _int(q.get("per_page", "10"))
    if page is None or per is None or page < 1 or per < 1 or per > 50:
        return 400, {"error": "invalid pagination"}
    yf = yt = None
    if "year_from" in q:
        yf = _int(q["year_from"])
        if yf is None: return 400, {"error": "invalid year"}
    if "year_to" in q:
        yt = _int(q["year_to"])
        if yt is None: return 400, {"error": "invalid year"}
    if yf is not None and yt is not None and yf > yt:
        return 400, {"error": "invalid year range"}
    sort = q.get("sort", "id"); desc = sort.startswith("-"); field = sort.lstrip("-") if desc else sort
    if field not in SORTS or sort.count("-") > 1:
        return 400, {"error": "invalid sort"}
    books = store.all()
    if "author" in q: books = [b for b in books if q["author"].lower() in b.author.lower()]
    if "q" in q: books = [b for b in books if q["q"].lower() in b.title.lower()]
    if yf is not None: books = [b for b in books if b.year >= yf]
    if yt is not None: books = [b for b in books if b.year <= yt]
    key = lambda b: (getattr(b, field).lower() if field in ("title", "author") else getattr(b, field))
    books = sorted(books, key=lambda b: b.id)
    books = sorted(books, key=key, reverse=desc)
    total = len(books); pages = math.ceil(total / per) if total else 0
    chunk = books[(page - 1) * per: page * per]
    nxt = None
    if page < pages:
        params = [(k, q[k]) for k in ORDER if k in q] + [("page", page + 1), ("per_page", per)]
        nxt = "/books?" + urlencode(params)
    return 200, {"books": [b.to_dict() for b in chunk], "total": total, "page": page, "per_page": per, "pages": pages, "next": nxt}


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
            for b in store.all():
                if b.title.lower() == fields["title"].lower() and b.author.lower() == fields["author"].lower():
                    return 409, {"error": "duplicate"}
            return 201, store.add(fields).to_dict()
    if len(parts) == 2 and parts[0] == "books" and parts[1].isdigit():
        b = store.get(int(parts[1]))
        if method == "GET":
            return (200, b.to_dict()) if b else (404, {"error": "not found"})
        if method == "DELETE":
            return (204, {}) if store.delete(int(parts[1])) else (404, {"error": "not found"})
    return 404, {"error": "no route"}
