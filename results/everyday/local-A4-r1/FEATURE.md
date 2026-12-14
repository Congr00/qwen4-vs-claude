# Feature: listing with filters, sorting and pagination (ticket BK-41)

`GET /books` gets query parameters (all optional, values are strings as they come from the URL):

| param | meaning |
|---|---|
| `author` | case-insensitive substring match on author |
| `q` | case-insensitive substring match on title |
| `year_from`, `year_to` | inclusive year range |
| `sort` | `id` (default), `title`, `year`, `author`; prefix `-` for descending (e.g. `-year`). Ties are broken by id ascending. Title/author sorting is case-insensitive. |
| `page` | 1-based page number, default 1 |
| `per_page` | default 10, maximum 50 |

Response 200 body:
```json
{"books": [...], "total": 23, "page": 2, "per_page": 10, "pages": 3, "next": "/books?page=3&per_page=10"}
```
- `total` = number of books matching the filters (before pagination), `pages` = ceil(total / per_page) (0 when total is 0).
- `next` = path for the next page, or `null` on the last page. It must keep the other query parameters
  (in this order: author, q, year_from, year_to, sort, then page, per_page; only those given in the request), URL-encoded.
- A `page` beyond the last page returns 200 with an empty `books` list (and `next` null).

Errors, status 400 with body `{"error": MESSAGE}`:
- `page` or `per_page` not a positive integer, or `per_page` > 50: `"invalid pagination"`
- `year_from`/`year_to` not an integer: `"invalid year"`; `year_from` > `year_to`: `"invalid year range"`
- unknown `sort` field: `"invalid sort"`
- unknown query parameter: `"unknown parameter: NAME"` (check parameters in alphabetical order, report the first unknown one)

Error checks happen in this order: unknown parameter, pagination, year, sort.

Also: `POST /books` must reject a duplicate (same title and author, case-insensitive) with status 409 and `{"error": "duplicate"}`.
