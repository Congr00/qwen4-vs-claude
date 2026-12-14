from dataclasses import dataclass, asdict


@dataclass
class Book:
    id: int
    title: str
    author: str
    year: int

    def to_dict(self):
        return asdict(self)


def validate_book(data):
    """Returns (Book fields dict, None) or (None, error message)."""
    for k, t in (("title", str), ("author", str), ("year", int)):
        if k not in data:
            return None, f"missing field: {k}"
        if not isinstance(data[k], t) or (t is str and not data[k].strip()):
            return None, f"invalid field: {k}"
    return {"title": data["title"].strip(), "author": data["author"].strip(), "year": data["year"]}, None
