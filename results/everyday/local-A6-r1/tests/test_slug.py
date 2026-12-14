from textutils import slugify


def test_basic():
    assert slugify("Hello, World!") == "hello-world"


def test_polish():
    assert slugify("Zażółć gęślą jaźń") == "zazolc-gesla-jazn"


def test_max_len_word_boundary():
    assert slugify("Książki o programowaniu w Pythonie", max_len=20) == "ksiazki-o"
