from bookshelf.api import handle
from bookshelf.store import Store


def mk():
    s = Store()
    for t, a, y in [("Dune", "Frank Herbert", 1965), ("Solaris", "Stanisław Lem", 1961), ("Neuromancer", "William Gibson", 1984)]:
        s.add({"title": t, "author": a, "year": y})
    return s


def test_list():
    st, body = handle(mk(), {"method": "GET", "path": "/books", "query": {}})
    assert st == 200 and [b["title"] for b in body["books"]] == ["Dune", "Solaris", "Neuromancer"]


def test_create_and_get():
    s = mk()
    st, b = handle(s, {"method": "POST", "path": "/books", "body": {"title": "Ubik", "author": "Philip K. Dick", "year": 1969}})
    assert st == 201 and b["id"] == 4
    assert handle(s, {"method": "GET", "path": "/books/4"})[1]["title"] == "Ubik"


def test_validation():
    st, b = handle(mk(), {"method": "POST", "path": "/books", "body": {"title": "X", "year": "1999"}})
    assert st == 400 and b["error"] == "missing field: author"


def test_delete():
    s = mk()
    assert handle(s, {"method": "DELETE", "path": "/books/2"})[0] == 204
    assert handle(s, {"method": "GET", "path": "/books/2"})[0] == 404


def test_persistence(tmp_path):
    p = tmp_path / "db.json"
    s = Store(str(p)); s.add({"title": "A", "author": "B", "year": 2000})
    assert Store(str(p)).get(1).title == "A"
