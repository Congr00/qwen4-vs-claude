from bookshelf.api import handle
from bookshelf.store import Store


def mk():
    s = Store()
    rows = [
        ("Dune", "Frank Herbert", 1965),
        ("Solaris", "Stanisław Lem", 1961),
        ("Neuromancer", "William Gibson", 1984),
        ("Count Zero", "william gibson", 1986),
        ("Foundation", "Isaac Asimov", 1951),
        ("Ubik", "Philip K. Dick", 1969),
        ("Ender's Game", "Orson Scott Card", 1985),
        ("Hyperion", "Dan Simmons", 1989),
        ("Gateway", "Frederik Pohl", 1977),
        ("Roadside Picnic", "Arkady Strugatsky", 1972),
        ("Blindsight", "Peter Watts", 2006),
    ]
    for t, a, y in rows:
        s.add({"title": t, "author": a, "year": y})
    return s


def get(s, query, path="/books"):
    return handle(s, {"method": "GET", "path": path, "query": query})


def titles(body):
    return [b["title"] for b in body["books"]]


def test_default_response_shape_and_order():
    st, body = get(mk(), {})
    assert st == 200
    assert body["total"] == 11 and body["page"] == 1 and body["per_page"] == 10 and body["pages"] == 2
    assert titles(body)[0] == "Dune" and len(body["books"]) == 10
    assert body["next"] == "/books?page=2"


def test_last_page_has_null_next():
    st, body = get(mk(), {"page": "2"})
    assert st == 200 and titles(body) == ["Blindsight"] and body["next"] is None


def test_page_beyond_last_is_empty():
    st, body = get(mk(), {"page": "9"})
    assert st == 200 and body["books"] == [] and body["next"] is None and body["total"] == 11


def test_empty_result_has_zero_pages():
    st, body = get(mk(), {"q": "nomatch"})
    assert st == 200 and body["total"] == 0 and body["pages"] == 0 and body["next"] is None


def test_author_filter_case_insensitive_substring():
    st, body = get(mk(), {"author": "GIBSON"})
    assert st == 200 and titles(body) == ["Neuromancer", "Count Zero"]


def test_title_filter_case_insensitive_substring():
    st, body = get(mk(), {"q": "UN"})
    assert st == 200 and titles(body) == ["Dune", "Count Zero", "Foundation"]


def test_year_range_inclusive():
    st, body = get(mk(), {"year_from": "1965", "year_to": "1972"})
    assert st == 200 and titles(body) == ["Dune", "Ubik", "Roadside Picnic"]


def test_year_from_only():
    st, body = get(mk(), {"year_from": "2000"})
    assert st == 200 and titles(body) == ["Blindsight"]


def test_sort_by_year_descending():
    st, body = get(mk(), {"sort": "-year"})
    assert st == 200 and titles(body)[:3] == ["Blindsight", "Hyperion", "Count Zero"]


def test_sort_by_title_case_insensitive():
    s = Store()
    for t in ["banana", "Apple", "cherry"]:
        s.add({"title": t, "author": "X", "year": 2000})
    st, body = get(s, {"sort": "title"})
    assert titles(body) == ["Apple", "banana", "cherry"]


def test_sort_by_author_case_insensitive():
    st, body = get(mk(), {"sort": "author", "author": "gibson"})
    assert st == 200 and titles(body) == ["Neuromancer", "Count Zero"]  # both authors equal ignoring case, so id order


def test_sort_by_author_orders_across_authors():
    st, body = get(mk(), {"sort": "-author", "per_page": "3"})
    assert st == 200 and titles(body) == ["Neuromancer", "Count Zero", "Solaris"]


def test_ties_broken_by_id_ascending_even_when_descending():
    s = Store()
    for t in ["A", "B", "C"]:
        s.add({"title": t, "author": "Same", "year": 1999})
    assert [b["id"] for b in get(s, {"sort": "-year"})[1]["books"]] == [1, 2, 3]
    assert [b["id"] for b in get(s, {"sort": "year"})[1]["books"]] == [1, 2, 3]


def test_pagination_pages_and_next_links_keep_params():
    st, body = get(mk(), {"author": "gibson", "sort": "-year", "per_page": "1"})
    assert st == 200 and body["total"] == 2 and body["pages"] == 2
    assert titles(body) == ["Count Zero"]
    assert body["next"] == "/books?author=gibson&sort=-year&page=2&per_page=1"


def test_next_link_keeps_params_in_canonical_order():
    st, body = get(mk(), {"per_page": "2", "q": "e", "sort": "title"})
    assert body["next"] == "/books?q=e&sort=title&page=2&per_page=2"


def test_next_link_encodes_special_characters():
    s = Store()
    for i in range(3):
        s.add({"title": f"Book {i}", "author": "A & B", "year": 2000})
    st, body = get(s, {"author": "a & b", "per_page": "2"})
    assert body["next"] == "/books?author=a+%26+b&page=2&per_page=2"


def test_next_link_omits_unsent_params():
    st, body = get(mk(), {"year_to": "2100"})
    assert body["next"] == "/books?year_to=2100&page=2"


def test_path_with_trailing_slash_and_no_query_key():
    st, body = handle(mk(), {"method": "GET", "path": "/books/"})
    assert st == 200 and body["total"] == 11


def test_invalid_pagination():
    for q in [{"page": "0"}, {"page": "-1"}, {"page": "x"}, {"per_page": "0"},
              {"per_page": "51"}, {"per_page": ""}, {"page": "1.5"}]:
        st, body = get(mk(), q)
        assert st == 400 and body == {"error": "invalid pagination"}, q


def test_per_page_maximum_allowed():
    st, body = get(mk(), {"per_page": "50"})
    assert st == 200 and body["per_page"] == 50 and body["pages"] == 1


def test_invalid_year():
    for q in [{"year_from": "abc"}, {"year_to": "19.5"}, {"year_from": ""}]:
        st, body = get(mk(), q)
        assert st == 400 and body == {"error": "invalid year"}, q


def test_invalid_year_range():
    st, body = get(mk(), {"year_from": "2000", "year_to": "1999"})
    assert st == 400 and body == {"error": "invalid year range"}


def test_invalid_sort():
    for q in ["nope", "-", "--year", ""]:
        st, body = get(mk(), {"sort": q})
        assert st == 400 and body == {"error": "invalid sort"}, q


def test_unknown_parameter_reports_first_alphabetically():
    st, body = get(mk(), {"zeta": "1", "beta": "1", "page": "0"})
    assert st == 400 and body == {"error": "unknown parameter: beta"}


def test_error_order_unknown_param_before_pagination_before_year_before_sort():
    st, body = get(mk(), {"bogus": "1", "page": "0", "year_from": "x", "sort": "nope"})
    assert body == {"error": "unknown parameter: bogus"}
    st, body = get(mk(), {"page": "0", "year_from": "x", "sort": "nope"})
    assert body == {"error": "invalid pagination"}
    st, body = get(mk(), {"year_from": "x", "sort": "nope"})
    assert body == {"error": "invalid year"}
    st, body = get(mk(), {"sort": "nope"})
    assert body == {"error": "invalid sort"}


def test_get_single_book_unaffected_by_query():
    st, body = get(mk(), {"sort": "bogus"}, path="/books/2")
    assert st == 200 and body["title"] == "Solaris"


def test_post_duplicate_rejected_case_insensitively():
    s = mk()
    st, body = handle(s, {"method": "POST", "path": "/books",
                          "body": {"title": "  dune ", "author": "FRANK HERBERT", "year": 2001}})
    assert st == 409 and body == {"error": "duplicate"}
    assert len(s.all()) == 11


def test_post_same_title_different_author_allowed():
    st, body = handle(mk(), {"method": "POST", "path": "/books",
                             "body": {"title": "Dune", "author": "Someone Else", "year": 2001}})
    assert st == 201
