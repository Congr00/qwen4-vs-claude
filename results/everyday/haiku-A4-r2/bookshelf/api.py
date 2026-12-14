"""Tiny request router used by the HTTP layer. A request is a dict:
{"method": "GET", "path": "/books", "query": {"k": "v"}, "body": {...}} and a response is (status, body_dict)."""
from .listing import ListingError, list_books
from .models import validate_book


def handle(store, req):
    method, path = req["method"], req["path"].rstrip("/")
    parts = path.split("/")[1:]
    if parts == ["books"]:
        if method == "GET":
            try:
                return 200, list_books(store.all(), req.get("query") or {})
            except ListingError as e:
                return 400, {"error": e.message}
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
