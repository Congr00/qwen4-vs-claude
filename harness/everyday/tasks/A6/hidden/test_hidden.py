from textutils import slugify
import pytest


@pytest.mark.parametrize("src,kw,exp", [
    ("Zażółć gęślą jaźń", {}, "zazolc-gesla-jazn"),
    ("ŁÓDŹ Łabędzia", {}, "lodz-labedzia"),
    ("Książki o programowaniu w Pythonie", {"max_len": 20}, "ksiazki-o"),
    ("Książki o programowaniu w Pythonie", {"max_len": 25}, "ksiazki-o-programowaniu-w"),
    ("Książki o programowaniu w Pythonie", {"max_len": 23}, "ksiazki-o-programowaniu"),
    ("Konstantynopolitańczykowianeczka", {"max_len": 10}, "konstantyn"),
    ("Hello, World!", {}, "hello-world"),
    ("  --Ala ma kota--  ", {}, "ala-ma-kota"),
    ("Rok 2026: podsumowanie", {}, "rok-2026-podsumowanie"),
    ("abc def", {"max_len": 7}, "abc-def"),
    ("abc def", {"max_len": 6}, "abc"),
])
def test_cases(src, kw, exp):
    assert slugify(src, **kw) == exp
