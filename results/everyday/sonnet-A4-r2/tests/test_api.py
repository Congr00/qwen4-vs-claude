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


def get(s, **q):
    return handle(s, {"method": "GET", "path": "/books", "query": q})


def big():
    s = Store()
    for i in range(23):
        s.add({"title": f"T{i:02d}", "author": "Ann" if i % 2 else "bob", "year": 2000 + i % 5})
    return s


def test_pagination_and_next():
    st, b = get(big(), page="2", per_page="10", author="a")
    assert st == 200 and b["total"] == 11 and b["pages"] == 2 and b["next"] is None
    st, b = get(big(), page="2")
    assert b["total"] == 23 and b["pages"] == 3 and len(b["books"]) == 10
    assert b["next"] == "/books?page=3&per_page=10"
    st, b = get(big(), q="t", sort="-year", per_page="5")
    assert b["next"] == "/books?q=t&sort=-year&page=2&per_page=5"
    assert get(big(), page="9")[1]["books"] == [] and get(big(), page="9")[1]["next"] is None


def test_filters_and_sort():
    s = big()
    assert get(s, author="BOB")[1]["total"] == 12
    assert get(s, year_from="2003", year_to="2003")[1]["total"] == 4
    ids = [x["id"] for x in get(s, sort="-year", per_page="50")[1]["books"]]
    assert ids[:2] == [5, 10]
    assert [x["title"] for x in get(mk(), sort="-title")[1]["books"]] == ["Solaris", "Neuromancer", "Dune"]
    assert get(Store())[1]["pages"] == 0


def test_errors():
    s = big()
    assert get(s, zzz="1", aaa="1")[1] == {"error": "unknown parameter: aaa"}
    assert get(s, page="0", sort="bad")[1] == {"error": "invalid pagination"}
    assert get(s, per_page="51")[1] == {"error": "invalid pagination"}
    assert get(s, page="x")[0] == 400
    assert get(s, year_from="x")[1] == {"error": "invalid year"}
    assert get(s, year_from="5", year_to="1")[1] == {"error": "invalid year range"}
    assert get(s, sort="foo")[1] == {"error": "invalid sort"}


def test_duplicate():
    s = mk()
    st, b = handle(s, {"method": "POST", "path": "/books", "body": {"title": "dune", "author": "FRANK HERBERT", "year": 1}})
    assert (st, b) == (409, {"error": "duplicate"})
