"""Tests for ticket BK-41: filtered/sorted/paginated listing and duplicate rejection."""
import pytest

from bookshelf.api import handle
from bookshelf.store import Store


def mk(books):
    s = Store()
    for t, a, y in books:
        s.add({"title": t, "author": a, "year": y})
    return s


BASE = [
    ("Dune", "Frank Herbert", 1965),
    ("Solaris", "Stanisław Lem", 1961),
    ("Neuromancer", "William Gibson", 1984),
]


def many(n):
    return mk([(f"Book {i}", f"Author {i}", 2000 + i) for i in range(1, n + 1)])


def get(store, query=None):
    return handle(store, {"method": "GET", "path": "/books", "query": query or {}})


def post(store, body):
    return handle(store, {"method": "POST", "path": "/books", "body": body})


# --- response envelope / pagination -----------------------------------------


def test_default_envelope():
    st, body = get(mk(BASE))
    assert st == 200
    assert [b["title"] for b in body["books"]] == ["Dune", "Solaris", "Neuromancer"]
    assert body["total"] == 3
    assert body["page"] == 1
    assert body["per_page"] == 10
    assert body["pages"] == 1
    assert body["next"] is None


def test_pagination_middle_page():
    st, body = get(many(12), {"page": "2", "per_page": "5"})
    assert st == 200
    assert [b["id"] for b in body["books"]] == [6, 7, 8, 9, 10]
    assert body["total"] == 12
    assert body["pages"] == 3
    assert body["next"] == "/books?page=3&per_page=5"


def test_pagination_last_page_has_no_next():
    st, body = get(many(12), {"page": "3", "per_page": "5"})
    assert [b["id"] for b in body["books"]] == [11, 12]
    assert body["next"] is None


def test_page_beyond_last_is_empty_200():
    st, body = get(many(12), {"page": "9", "per_page": "5"})
    assert st == 200
    assert body["books"] == []
    assert body["total"] == 12
    assert body["pages"] == 3
    assert body["next"] is None


def test_default_per_page():
    st, body = get(many(12))
    assert len(body["books"]) == 10
    assert body["per_page"] == 10
    assert body["pages"] == 2
    # per_page was not given in the request, so it is not added to `next`.
    assert body["next"] == "/books?page=2"


def test_per_page_boundary():
    assert get(many(12), {"per_page": "50"})[0] == 200
    st, body = get(many(12), {"per_page": "51"})
    assert st == 400 and body == {"error": "invalid pagination"}


# --- filters -----------------------------------------------------------------


def test_author_filter_is_case_insensitive_substring():
    st, body = get(mk(BASE), {"author": "HERBERT"})
    assert st == 200
    assert [b["title"] for b in body["books"]] == ["Dune"]
    assert body["total"] == 1


def test_no_match_gives_empty_envelope():
    st, body = get(mk(BASE), {"author": "nobody"})
    assert st == 200
    assert body["books"] == []
    assert body["total"] == 0
    assert body["pages"] == 0
    assert body["next"] is None


def test_q_filter_matches_title_substring():
    st, body = get(mk(BASE), {"q": "sola"})
    assert st == 200
    assert [b["title"] for b in body["books"]] == ["Solaris"]


def test_year_range_is_inclusive():
    st, body = get(mk(BASE), {"year_from": "1962", "year_to": "1984"})
    assert sorted(b["title"] for b in body["books"]) == ["Dune", "Neuromancer"]

    st, body = get(mk(BASE), {"year_from": "1965", "year_to": "1965"})
    assert [b["title"] for b in body["books"]] == ["Dune"]

    st, body = get(mk(BASE), {"year_to": "1961"})
    assert [b["title"] for b in body["books"]] == ["Solaris"]

    st, body = get(mk(BASE), {"year_from": "1984"})
    assert [b["title"] for b in body["books"]] == ["Neuromancer"]


def test_combined_filters():
    st, body = get(mk(BASE), {"author": "gibson", "q": "rom", "year_from": "1980"})
    assert st == 200
    assert [b["title"] for b in body["books"]] == ["Neuromancer"]


def test_total_counts_filters_before_pagination():
    st, body = get(many(12), {"q": "book", "page": "1", "per_page": "4"})
    assert body["total"] == 12
    assert body["pages"] == 3
    assert len(body["books"]) == 4


# --- sorting ------------------------------------------------------------------


def test_sort_title_is_case_insensitive():
    s = mk([("cherry", "A", 2000), ("Apple", "B", 2001), ("banana", "C", 2002)])
    st, body = get(s, {"sort": "title"})
    assert st == 200
    assert [b["title"] for b in body["books"]] == ["Apple", "banana", "cherry"]
    st, body = get(s, {"sort": "-title"})
    assert [b["title"] for b in body["books"]] == ["cherry", "banana", "Apple"]


def test_sort_ties_broken_by_id_ascending():
    s = mk([("A", "x", 2000), ("B", "y", 2000), ("C", "z", 1999)])
    st, body = get(s, {"sort": "-year"})
    assert [b["title"] for b in body["books"]] == ["A", "B", "C"]
    st, body = get(s, {"sort": "year"})
    assert [b["title"] for b in body["books"]] == ["C", "A", "B"]


def test_sort_author_and_year():
    s = mk([("X", "zed", 1970), ("Y", "alice", 2001)])
    assert [b["title"] for b in get(s, {"sort": "author"})[1]["books"]] == ["Y", "X"]
    assert [b["title"] for b in get(s, {"sort": "-author"})[1]["books"]] == ["X", "Y"]
    assert [b["title"] for b in get(s, {"sort": "-year"})[1]["books"]] == ["Y", "X"]


def test_default_sort_is_id():
    st, body = get(mk(BASE))
    assert [b["id"] for b in body["books"]] == [1, 2, 3]
    st, body = get(mk(BASE), {"sort": "id"})
    assert [b["id"] for b in body["books"]] == [1, 2, 3]


def test_valid_sort_fields_accepted():
    for sort in ["id", "title", "year", "author", "-id", "-title", "-year", "-author"]:
        st, _ = get(mk(BASE), {"sort": sort})
        assert st == 200, sort


# --- next URL -----------------------------------------------------------------


def test_next_keeps_given_params_in_order():
    s = mk([("Dune", "Frank Herbert", 1965), ("Dune Messiah", "Frank Herbert", 1969)])
    st, body = get(s, {
        "sort": "-year", "per_page": "1", "page": "1",
        "year_to": "1970", "year_from": "1960", "q": "dune", "author": "Frank Herbert",
    })
    assert st == 200
    assert body["total"] == 2 and body["pages"] == 2
    assert body["next"] == (
        "/books?author=Frank+Herbert&q=dune&year_from=1960&year_to=1970"
        "&sort=-year&page=2&per_page=1"
    )


def test_next_url_encodes_values():
    s = mk([("T1", "A&B", 2000), ("T2", "A&B", 2001)])
    st, body = get(s, {"author": "A&B", "per_page": "1"})
    assert st == 200
    assert body["next"] == "/books?author=A%26B&page=2&per_page=1"


# --- error handling ------------------------------------------------------------


@pytest.mark.parametrize("query", [
    {"page": "0"}, {"page": "-1"}, {"page": "abc"}, {"page": ""}, {"page": "1.5"},
    {"per_page": "0"}, {"per_page": "-3"}, {"per_page": "abc"}, {"per_page": ""},
])
def test_invalid_pagination(query):
    st, body = get(mk(BASE), query)
    assert st == 400
    assert body == {"error": "invalid pagination"}


@pytest.mark.parametrize("query", [
    {"year_from": "abc"}, {"year_from": ""}, {"year_to": "12.5"}, {"year_to": "x"},
])
def test_invalid_year(query):
    st, body = get(mk(BASE), query)
    assert st == 400
    assert body == {"error": "invalid year"}


def test_invalid_year_range():
    st, body = get(mk(BASE), {"year_from": "1970", "year_to": "1960"})
    assert st == 400
    assert body == {"error": "invalid year range"}


@pytest.mark.parametrize("query", [
    {"sort": "bogus"}, {"sort": "-bogus"}, {"sort": ""}, {"sort": "-"}, {"sort": "title,x"},
])
def test_invalid_sort(query):
    st, body = get(mk(BASE), query)
    assert st == 400
    assert body == {"error": "invalid sort"}


def test_unknown_parameter():
    st, body = get(mk(BASE), {"foo": "1"})
    assert st == 400
    assert body == {"error": "unknown parameter: foo"}


def test_unknown_parameter_reports_first_alphabetically():
    st, body = get(mk(BASE), {"zzz": "1", "aaa": "2", "mmm": "3"})
    assert st == 400
    assert body == {"error": "unknown parameter: aaa"}


def test_error_check_order():
    s = mk(BASE)
    # unknown parameter beats pagination
    assert get(s, {"page": "0", "foo": "1"})[1] == {"error": "unknown parameter: foo"}
    # pagination beats year
    assert get(s, {"page": "0", "year_from": "x"})[1] == {"error": "invalid pagination"}
    # year beats sort
    assert get(s, {"year_from": "x", "sort": "bogus"})[1] == {"error": "invalid year"}
    # year range beats sort
    assert get(s, {"year_from": "2", "year_to": "1", "sort": "bogus"})[1] == {"error": "invalid year range"}
    # pagination beats sort
    assert get(s, {"per_page": "51", "sort": "bogus"})[1] == {"error": "invalid pagination"}


# --- duplicate rejection (POST /books) ------------------------------------------


def test_duplicate_rejected_case_insensitively():
    s = mk(BASE)
    st, body = post(s, {"title": "dune", "author": "FRANK HERBERT", "year": 1990})
    assert st == 409
    assert body == {"error": "duplicate"}
    # the store is unchanged
    assert get(s)[1]["total"] == 3


def test_duplicate_ignores_surrounding_whitespace():
    s = mk(BASE)
    st, body = post(s, {"title": "  Dune  ", "author": " Frank Herbert ", "year": 1990})
    assert st == 409
    assert body == {"error": "duplicate"}


def test_same_title_different_author_is_ok():
    s = mk(BASE)
    st, body = post(s, {"title": "Dune", "author": "Someone Else", "year": 1990})
    assert st == 201
    assert body["id"] == 4


def test_same_author_different_title_is_ok():
    s = mk(BASE)
    st, _ = post(s, {"title": "Dune Messiah", "author": "Frank Herbert", "year": 1969})
    assert st == 201


def test_validation_runs_before_duplicate_check():
    s = mk(BASE)
    st, body = post(s, {"title": "dune", "author": "frank herbert"})
    assert st == 400
    assert body == {"error": "missing field: year"}