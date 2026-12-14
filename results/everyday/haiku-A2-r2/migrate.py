#!/usr/bin/env python3
"""Migrate legacy v1 INI service config to v2 JSON, following MIGRATION.md.

Usage: python3 migrate.py <legacy dir> <output.json>

Standard library only. All input is validated and converted in memory first,
so the output file is only written when the whole migration succeeds.
"""
import configparser
import glob
import json
import os
import re
import sys
from decimal import Decimal

SERVICE_PREFIX = "service:"
DEFAULTS_SECTION = "defaults"
DEFAULT_PORT = 80
DEFAULT_RETRIES = 3

BOOL_TRUE = {"yes", "true", "on", "1"}
BOOL_FALSE = {"no", "false", "off", "0"}
ENV_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
TIMEOUT_RE = re.compile(r"([0-9]+(?:\.[0-9]+)?)(ms|s|m|h)?")
# Milliseconds per unit; a bare number is seconds.
UNIT_MS = {"ms": 1, "s": 1000, "m": 60_000, "h": 3_600_000, None: 1000}


class MigrationError(Exception):
    pass


def load_sections(legacy_dir):
    """Return {section name: {key: value}} for all *.ini files.

    Files are read in alphabetical order; a section defined in a later file
    replaces the earlier definition entirely (MIGRATION.md rule 9).
    """
    paths = sorted(glob.glob(os.path.join(legacy_dir, "*.ini")),
                   key=os.path.basename)
    if not paths:
        raise MigrationError(f"no *.ini files found in {legacy_dir!r}")

    sections = {}
    for path in paths:
        # default_section is set to a value that cannot be a real header, so
        # that a [DEFAULT] section is treated as an ordinary section.
        parser = configparser.RawConfigParser(
            interpolation=None, strict=True, default_section="\x00")
        parser.optionxform = str.lower  # key names are lower-cased (rule 8)
        try:
            with open(path, encoding="utf-8-sig") as fh:
                parser.read_file(fh, source=path)
        except (configparser.Error, UnicodeDecodeError) as exc:
            raise MigrationError(str(exc)) from exc
        for name in parser.sections():
            sections[name] = dict(parser.items(name))
    return sections


def resolve(name, sections, stack=()):
    """Return the section's keys with `inherit` applied (rule 1)."""
    if name not in sections:
        raise MigrationError(f"section [{name}] not found")
    if name in stack:
        raise MigrationError(
            "inheritance cycle: " + " -> ".join(stack + (name,)))
    raw = sections[name]
    own = {k: v for k, v in raw.items() if k != "inherit"}
    if "inherit" not in raw:
        return own
    merged = resolve(raw["inherit"], sections, stack + (name,))
    merged.update(own)
    return merged


def parse_hosts(value):
    hosts = []
    seen = set()
    for entry in value.split(","):
        entry = entry.strip()
        if not entry:
            continue
        host, sep, port_text = entry.partition(":")
        host = host.strip()
        if not host:
            raise MigrationError(f"empty host in hosts entry {entry!r}")
        if sep:
            port_text = port_text.strip()
            if not re.fullmatch(r"[0-9]+", port_text):
                raise MigrationError(f"invalid port in hosts entry {entry!r}")
            port = int(port_text)
        else:
            port = DEFAULT_PORT
        if (host, port) in seen:
            continue
        seen.add((host, port))
        hosts.append({"host": host, "port": port})
    return hosts


def parse_timeout_ms(value):
    text = value.strip()
    match = TIMEOUT_RE.fullmatch(text)
    if not match:
        raise MigrationError(f"invalid timeout {value!r}")
    ms = Decimal(match.group(1)) * UNIT_MS[match.group(2)]
    if ms != ms.to_integral_value():
        raise MigrationError(f"timeout {value!r} is not whole milliseconds")
    return int(ms)


def parse_bool(key, value):
    text = value.strip().lower()
    if text in BOOL_TRUE:
        return True
    if text in BOOL_FALSE:
        return False
    raise MigrationError(f"invalid boolean for {key}: {value!r}")


def parse_retries(value):
    text = value.strip()
    if text == "-1" or text.lower() == "unlimited":
        return None
    if re.fullmatch(r"[0-9]+", text):
        return int(text)
    raise MigrationError(f"invalid retries {value!r}")


def convert_service(raw):
    """Convert merged raw key/values of one service to its v2 form."""
    out = {}
    deprecated = False
    for key, value in raw.items():
        if key == "hosts":
            out["hosts"] = parse_hosts(value)
        elif key == "timeout":
            out["timeout_ms"] = parse_timeout_ms(value)
        elif key == "enabled":
            out["enabled"] = parse_bool(key, value)
        elif key == "retries":
            out["retries"] = parse_retries(value)
        elif key == "legacy_mode":
            deprecated = parse_bool(key, value)  # removed; sets deprecated
        else:
            text = value.strip()
            env = ENV_RE.fullmatch(text)
            out[key] = {"env": env.group(1)} if env else text
    out.setdefault("enabled", True)
    out.setdefault("retries", DEFAULT_RETRIES)
    if deprecated:
        out["deprecated"] = True
    return out


def build(legacy_dir):
    sections = load_sections(legacy_dir)
    defaults = resolve(DEFAULTS_SECTION, sections) \
        if DEFAULTS_SECTION in sections else {}

    services = {}
    for section in sections:
        if not section.startswith(SERVICE_PREFIX):
            continue  # non-service sections are only used for inheritance
        name = section[len(SERVICE_PREFIX):]
        if not name:
            raise MigrationError(f"section [{section}] has no service name")
        try:
            # Defaults sit under everything else (rule 1).
            merged = {**defaults, **resolve(section, sections)}
            services[name] = convert_service(merged)
        except MigrationError as exc:
            raise MigrationError(f"service {name!r}: {exc}") from exc

    return {
        "version": 2,
        "services": {
            name: dict(sorted(services[name].items()))
            for name in sorted(services)
        },
    }


def main(argv):
    if len(argv) != 3:
        print("usage: python3 migrate.py <legacy dir> <output.json>",
              file=sys.stderr)
        return 2
    try:
        data = build(argv[1])
        text = json.dumps(data, indent=2) + "\n"
        with open(argv[2], "w", encoding="utf-8") as fh:
            fh.write(text)
    except (MigrationError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
