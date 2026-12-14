#!/usr/bin/env python3
"""Migrate v1 INI service configs to v2 JSON. Usage: migrate.py <legacy dir> <output.json>"""
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

TRUE = {"yes", "true", "on", "1"}
FALSE = {"no", "false", "off", "0"}
UNITS = {"ms": Decimal(1), "s": Decimal(1000), "m": Decimal(60000), "h": Decimal(3600000)}


def parse_ini(path):
    sections, cur = {}, None
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        s = line.strip()
        if not s or s[0] in "#;":
            continue
        if s.startswith("[") and s.endswith("]"):
            cur = {}
            sections[s[1:-1].strip()] = cur  # redefinition within a file: last wins
        elif cur is not None and "=" in s:
            k, v = s.split("=", 1)
            cur[k.strip().lower()] = v.strip()
    return sections


def parse_timeout(v):
    m = re.fullmatch(r"([0-9]*\.?[0-9]+)\s*(ms|s|m|h)?", v.strip(), re.I)
    if not m:
        raise ValueError(f"bad timeout: {v!r}")
    unit = (m.group(2) or "s").lower()
    return int((Decimal(m.group(1)) * UNITS[unit]).quantize(Decimal(1), ROUND_HALF_UP))


def parse_bool(v):
    l = v.strip().lower()
    if l in TRUE:
        return True
    if l in FALSE:
        return False
    raise ValueError(f"bad boolean: {v!r}")


def parse_hosts(v):
    out, seen = [], set()
    for part in v.split(","):
        part = part.strip()
        if not part:
            continue
        host, port = part, 80
        if ":" in part:
            h, p = part.rsplit(":", 1)
            host, port = h.strip(), int(p.strip())
        if (host, port) not in seen:
            seen.add((host, port))
            out.append({"host": host, "port": port})
    return out


def env_or(v):
    m = re.fullmatch(r"\$\{([^}]*)\}", v)
    return {"env": m.group(1)} if m else v


def resolve(name, sections, stack=()):
    if name in stack:
        raise ValueError("inheritance cycle: " + " -> ".join(stack + (name,)))
    if name not in sections:
        raise ValueError(f"unknown section to inherit: {name!r}")
    sec = sections[name]
    merged = {}
    if "inherit" in sec:
        merged.update(resolve(sec["inherit"].strip(), sections, stack + (name,)))
    merged.update(sec)
    merged.pop("inherit", None)
    return merged


def convert(raw):
    out = {}
    for k, v in raw.items():
        if k in ("timeout", "enabled", "retries", "hosts", "legacy_mode"):
            continue
        out[k] = env_or(v.strip())
    if "hosts" in raw:
        out["hosts"] = parse_hosts(raw["hosts"])
    if "timeout" in raw:
        out["timeout_ms"] = parse_timeout(raw["timeout"])
    out["enabled"] = parse_bool(raw["enabled"]) if "enabled" in raw else True
    if "retries" in raw:
        r = raw["retries"].strip()
        out["retries"] = None if r.lower() == "unlimited" or r == "-1" else int(r)
    else:
        out["retries"] = 3
    if "legacy_mode" in raw and parse_bool(raw["legacy_mode"]):
        out["deprecated"] = True
    return dict(sorted(out.items()))


def main(argv):
    if len(argv) != 3:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    src, dst = Path(argv[1]), Path(argv[2])
    files = sorted(src.glob("*.ini"), key=lambda p: p.name)
    sections, svc_names = {}, {}
    for f in files:
        for name, body in parse_ini(f).items():
            sections[name] = body  # later file wins entirely
    defaults = sections.get("defaults", {})
    services = {}
    for name in sections:
        if name.startswith("service:"):
            raw = dict(defaults)
            raw.update(resolve(name, sections))
            services[name[len("service:"):].strip()] = convert(raw)
    result = {"version": 2, "services": dict(sorted(services.items()))}
    dst.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
