from urllib.parse import parse_qs, urlparse

from bookshelf.api import handle
from bookshelf.store import Store

BOOKS = [
    ("Dune", "Frank Herbert", 1965),
    ("Solaris", "Stanisław Lem", 1961),
    ("Neuromancer", "William Gibson", 1984),
    ("Foundation", "Isaac Asimov", 1951),
    ("I, Robot", "isaac asimov", 1950),
    ("Hyperion", "Dan Simmons", 1989),
    ("The Left Hand of Darkness", "Ursula K. Le Guin", 1969),
]


def mk(books=BOOKS):
    s = Store()
    for t, a, y in books:
        s.add({"title": t, "author": a, "year": y})
    return s


def get(s, **query):
    return handle(s, {"method": "GET", "path": "/books", "query": query})


def titles(body):
    return [b["title"] for b in body["books"]]


def err(s, **query):
    st, body = get(s, **query)
    assert st == 400
    return body["error"]


# --- defaults and response shape -------------------------------------------

def test_default_response_shape():
    st, body = get(mk())
    assert st == 200
    assert body["total"] == 7 and body["page"] == 1 and body["per_page"] == 10
    assert body["pages"] == 1 and body["next"] is None
    assert titles(body) == [b[0] for b in BOOKS]


def test_empty_store():
    st, body = get(mk([]))
    assert st == 200
    assert body == {"books": [], "total": 0, "page": 1, "per_page": 10, "pages": 0, "next": None}


def test_no_query_key_in_request():
    st, body = handle(mk(), {"method": "GET", "path": "/books"})
    assert st == 200 and body["total"] == 7


# --- filters ----------------------------------------------------------------

def test_author_filter_is_case_insensitive_substring():
    _, body = get(mk(), author="ASIMOV")
    assert titles(body) == ["Foundation", "I, Robot"]


def test_title_filter_is_case_insensitive_substring():
    _, body = get(mk(), q="the")
    assert titles(body) == ["The Left Hand of Darkness"]


def test_year_range_inclusive():
    _, body = get(mk(), year_from="1961", year_to="1969")
    assert titles(body) == ["Dune", "Solaris", "The Left Hand of Darkness"]


def test_year_from_only_and_year_to_only():
    assert titles(get(mk(), year_from="1984")[1]) == ["Neuromancer", "Hyperion"]
    assert titles(get(mk(), year_to="1950")[1]) == ["I, Robot"]


def test_filters_combine():
    _, body = get(mk(), author="asimov", year_to="1950")
    assert titles(body) == ["I, Robot"]


def test_filters_apply_before_pagination_and_total_counts_matches():
    _, body = get(mk(), author="asimov", per_page="1")
    assert body["total"] == 2 and body["pages"] == 2 and titles(body) == ["Foundation"]


# --- sorting ----------------------------------------------------------------

def test_sort_by_title_case_insensitive():
    _, body = get(mk(), sort="title")
    assert titles(body) == ["Dune", "Foundation", "Hyperion", "I, Robot",
                            "Neuromancer", "Solaris", "The Left Hand of Darkness"]


def test_sort_by_year_descending():
    _, body = get(mk(), sort="-year")
    assert titles(body)[:3] == ["Hyperion", "Neuromancer", "The Left Hand of Darkness"]


def test_sort_by_author_case_insensitive():
    _, body = get(mk(), sort="author")
    assert [b["author"] for b in body["books"]][:3] == ["Dan Simmons", "Frank Herbert", "Isaac Asimov"]
    # "Isaac Asimov" and "isaac asimov" compare equal, so the tie falls back to id ascending
    assert titles(body)[2:4] == ["Foundation", "I, Robot"]


def test_ties_broken_by_id_ascending_in_descending_sort():
    books = [("A", "X", 2000), ("B", "X", 2000), ("C", "Y", 1990)]
    _, body = get(mk(books), sort="-year")
    assert titles(body) == ["A", "B", "C"]


def test_sort_by_id_descending():
    _, body = get(mk(), sort="-id")
    assert titles(body)[:2] == ["The Left Hand of Darkness", "Hyperion"]


# --- pagination -------------------------------------------------------------

def test_pagination_pages_and_next_links():
    s = mk()
    _, p1 = get(s, per_page="3")
    assert titles(p1) == ["Dune", "Solaris", "Neuromancer"]
    assert p1["total"] == 7 and p1["pages"] == 3 and p1["page"] == 1
    assert p1["next"] == "/books?page=2&per_page=3"

    _, p2 = get(s, per_page="3", page="2")
    assert titles(p2) == ["Foundation", "I, Robot", "Hyperion"]
    assert p2["next"] == "/books?page=3&per_page=3"

    _, p3 = get(s, per_page="3", page="3")
    assert titles(p3) == ["The Left Hand of Darkness"]
    assert p3["next"] is None


def test_next_link_keeps_filters_in_order_and_only_given_params():
    s = mk()
    _, body = get(s, author="a", sort="-year", per_page="2")
    assert body["total"] == 7 and body["pages"] == 4 and body["next"] is not None
    url = urlparse(body["next"])
    assert url.path == "/books"
    assert list(parse_qs(url.query).keys()) == ["author", "sort", "page", "per_page"]
    assert parse_qs(url.query) == {"author": ["a"], "sort": ["-year"], "page": ["2"], "per_page": ["2"]}


def test_next_link_omits_per_page_when_not_given():
    _, body = get(mk(), sort="year")
    assert body["next"] is None  # 7 books fit on one default page

    _, body = get(mk([(f"Book {i}", "X", 2000 + i) for i in range(12)]), q="book")
    assert body["next"] == "/books?q=book&page=2"


def test_next_link_url_encodes_values():
    s = mk([("Tom & Jerry", "X", 1), ("Tom & Jerry 2", "X", 2)])
    _, body = get(s, q="tom & jerry", per_page="1")
    assert body["next"] == "/books?q=tom+%26+jerry&page=2&per_page=1"


def test_page_beyond_last_returns_empty_list():
    _, body = get(mk(), page="5", per_page="3")
    assert body["books"] == [] and body["next"] is None
    assert body["total"] == 7 and body["pages"] == 3 and body["page"] == 5


def test_empty_result_has_zero_pages():
    _, body = get(mk(), q="nothing matches this")
    assert body["total"] == 0 and body["pages"] == 0 and body["next"] is None


def test_last_page_has_no_next_even_if_partial():
    _, body = get(mk(), per_page="2", page="4")
    assert titles(body) == ["The Left Hand of Darkness"] and body["next"] is None


def test_per_page_max_50_accepted():
    _, body = get(mk(), per_page="50")
    assert body["per_page"] == 50


# --- errors -----------------------------------------------------------------

def test_invalid_pagination():
    s = mk()
    for q in ({"page": "0"}, {"page": "-1"}, {"page": "abc"}, {"page": "1.5"}, {"page": ""},
              {"per_page": "0"}, {"per_page": "51"}, {"per_page": "x"}):
        assert err(s, **q) == "invalid pagination", q


def test_invalid_year():
    s = mk()
    assert err(s, year_from="nineteen") == "invalid year"
    assert err(s, year_to="1.5") == "invalid year"
    assert err(s, year_from="") == "invalid year"


def test_invalid_year_range():
    assert err(mk(), year_from="1970", year_to="1960") == "invalid year range"


def test_equal_years_are_a_valid_range():
    _, body = get(mk(), year_from="1965", year_to="1965")
    assert titles(body) == ["Dune"]


def test_invalid_sort():
    s = mk()
    for v in ("name", "-", "--year", "", "Title"):
        assert err(s, sort=v) == "invalid sort", v


def test_unknown_parameter():
    assert err(mk(), zeta="1", color="red") == "unknown parameter: color"


def test_error_check_order():
    s = mk()
    # unknown parameter wins over everything else
    assert err(s, zzz="1", page="0", sort="bad") == "unknown parameter: zzz"
    # pagination wins over year and sort
    assert err(s, page="0", year_from="x", sort="bad") == "invalid pagination"
    # year wins over sort
    assert err(s, year_from="x", sort="bad") == "invalid year"
    assert err(s, year_from="1970", year_to="1960", sort="bad") == "invalid year range"


def test_unknown_parameters_reported_alphabetically():
    assert err(mk(), b="1", a="1") == "unknown parameter: a"


# --- POST duplicate detection ----------------------------------------------

def test_create_duplicate_is_rejected_case_insensitively():
    s = mk()
    st, body = handle(s, {"method": "POST", "path": "/books",
                          "body": {"title": "  dune ", "author": "FRANK HERBERT", "year": 1999}})
    assert st == 409 and body == {"error": "duplicate"}
    assert len(s.all()) == 7


def test_same_title_different_author_is_not_duplicate():
    s = mk()
    st, _ = handle(s, {"method": "POST", "path": "/books",
                       "body": {"title": "Dune", "author": "Brian Herbert", "year": 1999}})
    assert st == 201
