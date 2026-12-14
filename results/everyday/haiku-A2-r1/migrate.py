#!/usr/bin/env python3
"""Migrate v1 INI service configuration to v2 JSON, following MIGRATION.md.

Usage: python3 migrate.py <legacy dir> <output.json>

Reads every *.ini file in <legacy dir> in alphabetical order and writes the
v2 JSON document. Nothing is written unless the whole migration succeeds.
Standard library only.
"""
import argparse
import configparser
import json
import os
import re
import sys
from decimal import Decimal

SERVICE_PREFIX = "service:"
DEFAULTS_SECTION = "defaults"
NO_DEFAULT_SECTION = "__no_default_section__"  # keep configparser from treating [DEFAULT] specially
DEFAULT_PORT = 80
DEFAULT_RETRIES = 3
TRUE_WORDS = {"yes", "true", "on", "1"}
FALSE_WORDS = {"no", "false", "off", "0"}
TIMEOUT_RE = re.compile(r"^(\d+(?:\.\d+)?|\.\d+)(ms|s|m|h)?$")
TIMEOUT_UNIT_MS = {"ms": 1, "s": 1000, "m": 60_000, "h": 3_600_000, None: 1000}
ENV_RE = re.compile(r"^\$\{([A-Za-z_][A-Za-z0-9_]*)\}$")
INT_RE = re.compile(r"^[+-]?\d+$")
# Output keys produced by the rules below; a raw key with the same name would collide.
RESERVED_OUTPUT_KEYS = {"deprecated", "timeout_ms", "hosts", "enabled", "retries"}


class MigrationError(Exception):
    pass


def parse_bool(value, where):
    v = value.strip().lower()
    if v in TRUE_WORDS:
        return True
    if v in FALSE_WORDS:
        return False
    raise MigrationError(f"{where}: not a boolean: {value!r}")


def parse_hosts(value, where):
    """Rule 2: split on commas, trim, drop empties, dedupe (host, port) keeping first, default port 80."""
    hosts = []
    seen = set()
    for item in value.split(","):
        item = item.strip()
        if not item:
            continue
        host, sep, port_text = item.partition(":")
        host = host.strip()
        if not host:
            raise MigrationError(f"{where}: empty host in hosts: {value!r}")
        if sep:
            port_text = port_text.strip()
            if not port_text.isdigit() or int(port_text) > 65535:
                raise MigrationError(f"{where}: bad port in hosts entry {item!r}")
            port = int(port_text)
        else:
            port = DEFAULT_PORT
        if (host, port) in seen:
            continue
        seen.add((host, port))
        hosts.append({"host": host, "port": port})
    return hosts


def parse_timeout_ms(value, where):
    """Rule 3: <number>[ms|s|m|h], bare number means seconds; result must be whole milliseconds."""
    m = TIMEOUT_RE.match(value.strip())
    if not m:
        raise MigrationError(f"{where}: bad timeout: {value!r}")
    ms = Decimal(m.group(1)) * TIMEOUT_UNIT_MS[m.group(2)]
    if ms != ms.to_integral_value():
        raise MigrationError(f"{where}: timeout is not a whole number of milliseconds: {value!r}")
    return int(ms)


def parse_retries(value, where):
    """Rule 5: integer; -1 or 'unlimited' means null."""
    v = value.strip()
    if v == "-1" or v.lower() == "unlimited":
        return None
    if not INT_RE.match(v):
        raise MigrationError(f"{where}: bad retries: {value!r}")
    return int(v)


def convert_other(value):
    """Rule 6 (whole value ${NAME} -> env reference) and rule 8 (copy as trimmed string)."""
    v = value.strip()
    m = ENV_RE.match(v)
    if m:
        return {"env": m.group(1)}
    return v


def load_sections(legacy_dir):
    """Map section name -> {lower-cased key: raw value}. Files in alphabetical order; a later
    definition of the same section replaces the earlier one entirely (rule 9)."""
    sections = {}
    for name in sorted(os.listdir(legacy_dir)):
        path = os.path.join(legacy_dir, name)
        if not name.endswith(".ini") or not os.path.isfile(path):
            continue
        parser = configparser.ConfigParser(
            delimiters=("=",),  # ':' must not split keys, since values like hosts contain ':'
            interpolation=None,  # keep '%' and '${...}' literal
            default_section=NO_DEFAULT_SECTION,
            strict=True,
        )
        try:
            with open(path, encoding="utf-8") as fh:
                parser.read_file(fh, source=path)
        except (configparser.Error, UnicodeDecodeError) as exc:
            raise MigrationError(f"{name}: {exc}") from exc
        for section in parser.sections():
            sections[section] = {k: v for k, v in parser.items(section, raw=True)}
    return sections


def resolve(sections, name, stack=()):
    """Rule 1: return the raw key/value view of a section, with its inherit chain applied first."""
    if name in stack:
        raise MigrationError(f"inherit cycle: {' -> '.join(stack + (name,))}")
    if name not in sections:
        raise MigrationError(f"inherit target [{name}] not found")
    raw = sections[name]
    merged = {}
    target = raw.get("inherit")
    if target is not None:
        merged.update(resolve(sections, target.strip(), stack + (name,)))
    merged.update((k, v) for k, v in raw.items() if k != "inherit")
    return merged


def convert_service(raw, where):
    raw = dict(raw)
    out = {}

    # Rule 7: legacy_mode is removed; true -> deprecated.
    legacy = raw.pop("legacy_mode", None)
    if legacy is not None and parse_bool(legacy, f"{where} legacy_mode"):
        out["deprecated"] = True

    if "hosts" in raw:
        out["hosts"] = parse_hosts(raw.pop("hosts"), where)
    if "timeout" in raw:
        out["timeout_ms"] = parse_timeout_ms(raw.pop("timeout"), where)
    out["enabled"] = parse_bool(raw.pop("enabled"), where) if "enabled" in raw else True
    out["retries"] = parse_retries(raw.pop("retries"), where) if "retries" in raw else DEFAULT_RETRIES

    for key, value in raw.items():
        if key in out or key in RESERVED_OUTPUT_KEYS:
            raise MigrationError(f"{where}: key {key!r} collides with a migrated key")
        out[key] = convert_other(value)

    return dict(sorted(out.items()))


def migrate(sections):
    services = {}
    for section in sections:
        if not section.startswith(SERVICE_PREFIX):
            continue  # defaults and inheritable sections are not services
        name = section[len(SERVICE_PREFIX):].strip()
        if not name:
            raise MigrationError(f"[{section}]: empty service name")
        if name in services:
            raise MigrationError(f"duplicate service name {name!r}")
        merged = {}
        if DEFAULTS_SECTION in sections:
            merged.update(resolve(sections, DEFAULTS_SECTION))
        merged.update(resolve(sections, section))
        services[name] = convert_service(merged, f"[{section}]")
    return {"version": 2, "services": {n: services[n] for n in sorted(services)}}


def main():
    ap = argparse.ArgumentParser(description="Migrate v1 INI config (legacy dir) to v2 JSON.")
    ap.add_argument("legacy_dir")
    ap.add_argument("output")
    args = ap.parse_args()
    try:
        config = migrate(load_sections(args.legacy_dir))
    except (MigrationError, OSError) as exc:
        print(f"migrate.py: error: {exc}", file=sys.stderr)
        return 1
    with open(args.output, "w", encoding="utf-8") as fh:
        json.dump(config, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    print(f"wrote {len(config['services'])} services to {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
