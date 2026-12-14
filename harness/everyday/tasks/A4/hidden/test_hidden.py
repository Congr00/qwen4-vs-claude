"""Hidden tests for BK-41 (not shown to the agent)."""
import pytest
from bookshelf.api import handle
from bookshelf.store import Store

DATA = [("Dune", "Frank Herbert", 1965), ("Solaris", "Stanisław Lem", 1961), ("Neuromancer", "William Gibson", 1984),
        ("the Cyberiad", "Stanisław Lem", 1965), ("Children of Dune", "Frank Herbert", 1976), ("Ubik", "Philip K. Dick", 1969),
        ("Count Zero", "William Gibson", 1986), ("His Master's Voice", "Stanisław Lem", 1968), ("Valis", "Philip K. Dick", 1981),
        ("Dune Messiah", "Frank Herbert", 1969), ("Hyperion", "Dan Simmons", 1989), ("Fiasco", "Stanisław Lem", 1986)]


def mk(n=len(DATA)):
    s = Store()
    for t, a, y in DATA[:n]:
        s.add({"title": t, "author": a, "year": y})
    return s


def get(s, **q):
    return handle(s, {"method": "GET", "path": "/books", "query": {k: str(v) for k, v in q.items()}})


def ids(body): return [b["id"] for b in body["books"]]


def test_default_page():
    st, b = get(mk())
    assert st == 200 and ids(b) == list(range(1, 11)) and b["total"] == 12 and b["pages"] == 2 and b["page"] == 1 and b["per_page"] == 10
    assert b["next"] == "/books?page=2&per_page=10"


def test_last_page_and_beyond():
    s = mk()
    st, b = get(s, page=2)
    assert ids(b) == [11, 12] and b["next"] is None
    st, b = get(s, page=5)
    assert st == 200 and b["books"] == [] and b["next"] is None and b["total"] == 12


def test_empty_store():
    st, b = get(Store())
    assert st == 200 and b["total"] == 0 and b["pages"] == 0 and b["next"] is None


def test_author_filter_case_insensitive():
    st, b = get(mk(), author="LEM")
    assert ids(b) == [2, 4, 8, 12] and b["total"] == 4


def test_title_q_and_years():
    st, b = get(mk(), q="dune", year_from=1966)
    assert ids(b) == [5, 10]
    st, b = get(mk(), year_from=1965, year_to=1965)
    assert ids(b) == [1, 4]


def test_sort_title_case_insensitive():
    st, b = get(mk(), sort="title", per_page=50)
    titles = [x["title"] for x in b["books"]]
    assert titles == sorted(titles, key=str.lower)
    assert titles[-2:] == ["Ubik", "Valis"] and "the Cyberiad" in titles[-4:]


def test_sort_desc_year_ties_by_id():
    st, b = get(mk(), sort="-year", per_page=50)
    assert ids(b)[:3] == [11, 7, 12] and ids(b)[-1] == 2
    pos = ids(b); assert pos.index(6) < pos.index(10)  # both 1969: id order kept


def test_sort_author():
    st, b = get(mk(), sort="-author", per_page=3)
    assert ids(b) == [3, 7, 2]


def test_next_keeps_params_in_order_encoded():
    st, b = get(mk(), sort="-year", author="Stanisław Lem", per_page=2)
    assert b["next"] == "/books?author=Stanis%C5%82aw+Lem&sort=-year&page=2&per_page=2"
    st, b = get(mk(), year_to=1990, q="o", page=1, per_page=3)
    assert b["next"] == "/books?q=o&year_to=1990&page=2&per_page=3"


@pytest.mark.parametrize("q,msg", [
    ({"page": "0"}, "invalid pagination"), ({"page": "x"}, "invalid pagination"), ({"per_page": "51"}, "invalid pagination"),
    ({"per_page": "-1"}, "invalid pagination"), ({"year_from": "abc"}, "invalid year"), ({"year_to": "19x5"}, "invalid year"),
    ({"year_from": "1990", "year_to": "1980"}, "invalid year range"), ({"sort": "rating"}, "invalid sort"),
    ({"sort": "--year"}, "invalid sort"), ({"zebra": "1", "limit": "2"}, "unknown parameter: limit"),
    ({"zebra": "1", "page": "0"}, "unknown parameter: zebra"), ({"page": "0", "sort": "bad"}, "invalid pagination"),
    ({"year_from": "x", "sort": "bad"}, "invalid year"),
])
def test_errors(q, msg):
    st, b = handle(mk(), {"method": "GET", "path": "/books", "query": q})
    assert st == 400 and b == {"error": msg}


def test_duplicate_post():
    s = mk()
    st, b = handle(s, {"method": "POST", "path": "/books", "body": {"title": "dune", "author": "FRANK HERBERT", "year": 2000}})
    assert st == 409 and b == {"error": "duplicate"}
    st, b = handle(s, {"method": "POST", "path": "/books", "body": {"title": "Dune", "author": "Someone Else", "year": 2000}})
    assert st == 201
