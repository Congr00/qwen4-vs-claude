#!/usr/bin/env python3
"""Migrate v1 INI service configurations to the v2 JSON format.

Usage:
    python3 migrate.py <legacy dir> <output.json>

Implements the rules described in MIGRATION.md, using only the Python 3
standard library.
"""

import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

TRUE_VALUES = {"yes", "true", "on", "1"}
FALSE_VALUES = {"no", "false", "off", "0"}

ENV_RE = re.compile(r"^\$\{(.+)\}$")
TIMEOUT_RE = re.compile(r"^(-?\d+(?:\.\d+)?)\s*(ms|s|m|h)?$", re.IGNORECASE)
UNIT_MS = {"ms": Decimal(1), "s": Decimal(1000), "m": Decimal(60000), "h": Decimal(3600000)}


class MigrationError(Exception):
    """Raised for malformed or inconsistent legacy input."""


def parse_ini_files(ini_paths):
    """Parse INI files into {section: {key: value}}.

    Key names are lower-cased and values trimmed (rule 8). Re-declaring a
    section replaces it entirely, so a later file wins over an earlier one
    with no merging (rule 9). Files must be passed in alphabetical order.
    """
    sections = {}
    for path in ini_paths:
        current = None
        text = path.read_text(encoding="utf-8")
        for lineno, raw_line in enumerate(text.splitlines(), 1):
            line = raw_line.strip()
            if not line or line.startswith(("#", ";")):
                continue
            if line.startswith("["):
                if not line.endswith("]"):
                    raise MigrationError(
                        f"{path}:{lineno}: malformed section header: {raw_line!r}"
                    )
                current = line[1:-1].strip()
                sections[current] = {}
                continue
            if current is None:
                raise MigrationError(
                    f"{path}:{lineno}: key outside of any section: {raw_line!r}"
                )
            if "=" not in line:
                raise MigrationError(
                    f"{path}:{lineno}: expected 'key = value': {raw_line!r}"
                )
            key, value = line.split("=", 1)
            key = key.strip().lower()
            if not key:
                raise MigrationError(f"{path}:{lineno}: empty key: {raw_line!r}")
            sections[current][key] = value.strip()
    return sections


def resolve_section(name, sections, stack=()):
    """Effective raw key/value map of a section, following `inherit` chains.

    The inherited section's keys are copied first (chains of any length),
    then the section's own keys; the `inherit` key itself is not data
    (rule 1).
    """
    if name not in sections:
        raise MigrationError(f"inherit target not found: [{name}]")
    if name in stack:
        raise MigrationError("inheritance cycle: " + " -> ".join(stack + (name,)))
    section = sections[name]
    resolved = {}
    inherit = section.get("inherit")
    if inherit:
        resolved.update(resolve_section(inherit, sections, stack + (name,)))
    for key, value in section.items():
        if key != "inherit":
            resolved[key] = value
    return resolved


def parse_hosts(value, where):
    """Rule 2: 'a, b:5433 , a' -> list of {host, port} objects."""
    hosts = []
    seen = set()
    for entry in value.split(","):
        entry = entry.strip()
        if not entry:
            continue
        host, port = entry, 80
        if ":" in entry:
            head, _, tail = entry.rpartition(":")
            if tail.isdigit():
                host, port = head, int(tail)
        if (host, port) in seen:
            continue
        seen.add((host, port))
        hosts.append({"host": host, "port": port})
    return hosts


def parse_timeout(value, where):
    """Rule 3: '500ms', '30s', '2m', '1h', '1.5s' or bare seconds -> int ms."""
    match = TIMEOUT_RE.match(value)
    if not match:
        raise MigrationError(f"{where}: invalid timeout: {value!r}")
    unit = (match.group(2) or "s").lower()
    milliseconds = Decimal(match.group(1)) * UNIT_MS[unit]
    return int(milliseconds.to_integral_value(rounding=ROUND_HALF_UP))


def parse_bool(value, where, key):
    """Rule 4: yes/true/on/1 vs no/false/off/0, any letter case."""
    lowered = value.lower()
    if lowered in TRUE_VALUES:
        return True
    if lowered in FALSE_VALUES:
        return False
    raise MigrationError(f"{where}: invalid {key} value: {value!r}")


def parse_retries(value, where):
    """Rule 5: integer; '-1' or 'unlimited' -> None (JSON null)."""
    if value.lower() == "unlimited" or value == "-1":
        return None
    try:
        return int(value)
    except ValueError:
        raise MigrationError(f"{where}: invalid retries value: {value!r}")


def convert_service(raw, where):
    """Convert one service's effective raw keys to its v2 output dict."""
    out = {}
    for key, value in raw.items():
        if key == "legacy_mode":
            # Rule 7: removed; true spelling adds "deprecated": true.
            if value.lower() in TRUE_VALUES:
                out["deprecated"] = True
            continue
        if key == "hosts":
            out[key] = parse_hosts(value, where)
        elif key == "timeout":
            out["timeout_ms"] = parse_timeout(value, where)
        elif key == "enabled":
            out[key] = parse_bool(value, where, key)
        elif key == "retries":
            out[key] = parse_retries(value, where)
        else:
            env = ENV_RE.match(value)
            if env:
                # Rule 6: whole-value ${NAME} -> {"env": "NAME"}.
                out[key] = {"env": env.group(1)}
            else:
                out[key] = value
    out.setdefault("enabled", True)  # rule 4: missing -> true
    out.setdefault("retries", 3)     # rule 5: missing -> 3
    return dict(sorted(out.items()))  # keys inside a service sorted


def migrate(legacy_dir, output_path):
    legacy_dir = Path(legacy_dir)
    if not legacy_dir.is_dir():
        raise MigrationError(f"not a directory: {legacy_dir}")
    ini_paths = sorted(
        p for p in legacy_dir.iterdir() if p.is_file() and p.name.endswith(".ini")
    )
    sections = parse_ini_files(ini_paths)

    services = {}
    for name in sorted(sections):
        if not name.startswith("service:"):
            continue
        service_name = name.split(":", 1)[1]
        if not service_name:
            raise MigrationError(f"empty service name in section [{name}]")
        raw = {}
        if "defaults" in sections:
            raw.update(resolve_section("defaults", sections))  # rule 1: first
        raw.update(resolve_section(name, sections))
        services[service_name] = convert_service(raw, f"[{name}]")

    result = {
        "version": 2,
        "services": {s: services[s] for s in sorted(services)},
    }
    output_path = Path(output_path)
    if not output_path.parent.exists():
        output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return result


def main(argv):
    if len(argv) != 3:
        prog = argv[0] if argv else "migrate.py"
        print(f"usage: {prog} <legacy dir> <output.json>", file=sys.stderr)
        return 2
    try:
        migrate(argv[1], argv[2])
    except MigrationError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))