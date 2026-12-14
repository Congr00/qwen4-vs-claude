# Sales export 2026

`sales.csv` is a raw export from three shop systems, merged by hand. Known quirks:

- The same order can appear more than once (identical lines from overlapping exports). An order is identified by `order_id`.
- Dates come in several formats. Dates written with slashes are either `YYYY/MM/DD` or `DD/MM/YYYY` (day first).
- Region and product names are not consistently capitalised or trimmed. Canonical regions: North, South, East, West.
  Canonical products are written with a capital first letter, e.g. "Coffee grinder".
- `unit_price` is in PLN in various notations (`1234.50`, `1 234,50 zł`, `PLN 1,234.50`, `234,50`). Some lines have no usable price.
- `qty` may have a unit suffix ("3 pcs"). Negative quantities are refunds and reduce revenue.
