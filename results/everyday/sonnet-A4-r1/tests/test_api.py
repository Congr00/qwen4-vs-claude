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


def test_pagination_next():
    st, b = get(big(), page="2", author="a n")
    assert st == 200 and b["total"] == 0 and b["pages"] == 0 and b["books"] == [] and b["next"] is None
    st, b = get(big(), page="2", sort="-year")
    assert b["total"] == 23 and b["pages"] == 3 and len(b["books"]) == 10
    assert b["next"] == "/books?sort=-year&page=3&per_page=10"
    assert get(big(), page="3")[1]["next"] is None
    assert get(big(), page="9")[1]["books"] == []


def test_filters_sort():
    s = mk()
    assert [x["title"] for x in get(s, author="WILL")[1]["books"]] == ["Neuromancer"]
    assert [x["title"] for x in get(s, q="o", year_from="1962")[1]["books"]] == ["Neuromancer"]
    assert [x["title"] for x in get(s, sort="-year")[1]["books"]] == ["Neuromancer", "Dune", "Solaris"]
    assert [x["title"] for x in get(s, sort="title", year_to="1965")[1]["books"]] == ["Dune", "Solaris"]
    b = get(big(), sort="year")[1]["books"]
    assert [x["id"] for x in b[:3]] == [1, 6, 11]


def test_errors():
    s = mk()
    for q, msg in [({"page": "0"}, "invalid pagination"), ({"per_page": "51"}, "invalid pagination"),
                   ({"page": "x"}, "invalid pagination"), ({"year_from": "a"}, "invalid year"),
                   ({"year_from": "5", "year_to": "1"}, "invalid year range"), ({"sort": "foo"}, "invalid sort"),
                   ({"zz": "1", "aa": "1", "page": "0"}, "unknown parameter: aa")]:
        assert get(s, **q) == (400, {"error": msg})


def test_duplicate():
    s = mk()
    r = handle(s, {"method": "POST", "path": "/books", "body": {"title": "dune", "author": "FRANK herbert", "year": 1}})
    assert r == (409, {"error": "duplicate"})
