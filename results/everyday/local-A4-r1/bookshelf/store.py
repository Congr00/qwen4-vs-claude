import json, os
from .models import Book


class Store:
    def __init__(self, path=None):
        self.path = path
        self.books = {}
        self.next_id = 1
        if path and os.path.exists(path):
            data = json.load(open(path))
            for b in data["books"]:
                self.books[b["id"]] = Book(**b)
            self.next_id = data["next_id"]

    def save(self):
        if self.path:
            json.dump({"next_id": self.next_id, "books": [b.to_dict() for b in self.books.values()]}, open(self.path, "w"))

    def add(self, fields):
        b = Book(id=self.next_id, **fields)
        self.books[b.id] = b
        self.next_id += 1
        self.save()
        return b

    def get(self, book_id):
        return self.books.get(book_id)

    def delete(self, book_id):
        b = self.books.pop(book_id, None)
        self.save()
        return b

    def all(self):
        return sorted(self.books.values(), key=lambda b: b.id)

    def find_duplicate(self, fields):
        """True if a book with the same title and author (case-insensitive) exists."""
        title = fields["title"].lower()
        author = fields["author"].lower()
        return any(
            b.title.lower() == title and b.author.lower() == author
            for b in self.books.values()
        )
