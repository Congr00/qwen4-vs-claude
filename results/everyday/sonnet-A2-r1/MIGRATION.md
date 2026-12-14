# Config v1 -> v2 migration

v1: one INI file per area in `legacy/` (any `*.ini`, read in alphabetical file order). Each `[service:NAME]` section is one service.
Sections with other names (e.g. `[defaults]`, `[base:...]`) are not services but may be inherited from.
v2: one JSON file: `{"version": 2, "services": {NAME: {...}, ...}}`, services sorted by name, keys inside a service sorted.

Rules for every service (after inheritance):

1. `inherit = SECTION` copies all keys from that section (which may itself inherit; chains of any length) before the
   service's own keys are applied. The `[defaults]` section, if present, is applied first to every service, under everything else.
   The `inherit` key itself does not appear in the output.
2. `hosts = a, b:5433 , a` -> `"hosts": [{"host": "a", "port": 80}, {"host": "b", "port": 5433}]`: split on commas, trim
   spaces, drop empty entries, drop duplicates (same host and port) keeping the first, default port 80.
3. `timeout` -> `"timeout_ms"` (integer milliseconds). v1 accepts `500ms`, `30s`, `2m`, `1h`, `1.5s` or a bare number (seconds).
4. `enabled` -> boolean. True: `yes`, `true`, `on`, `1`; false: `no`, `false`, `off`, `0` (any letter case). Missing -> true.
5. `retries` -> integer; missing -> 3; `-1` or `unlimited` -> `null`.
6. Any value of the form `${NAME}` (the whole value) -> `{"env": "NAME"}`. This applies to every key not covered by rules 2-5.
7. `legacy_mode` is removed. If it was true (rule 4 spelling), the service gets `"deprecated": true`; otherwise no `deprecated` key.
8. All other keys are copied as strings, with surrounding spaces trimmed. Key names are lower-cased.
9. If two files define the same service, the later file (alphabetical order) wins entirely (no merging).
