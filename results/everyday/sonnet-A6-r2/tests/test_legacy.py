from textutils import slugify


def test_numbers():
    assert slugify("Rok 2026: podsumowanie") == "rok-2026-podsumowanie"
