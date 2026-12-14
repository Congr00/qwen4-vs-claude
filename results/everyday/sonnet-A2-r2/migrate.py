#!/usr/bin/env python3
"""Migrate v1 INI config directory to v2 JSON. Usage: migrate.py <legacy dir> <output.json>"""
import configparser, glob, json, os, re, sys
from fractions import Fraction

TRUE = {"yes", "true", "on", "1"}
FALSE = {"no", "false", "off", "0"}
ENV_RE = re.compile(r"^\$\{([^}]*)\}$")


def load(legacy_dir):
    sections = {}   # section name -> dict of lowercase key -> value
    services = {}   # service name -> section dict (later file wins entirely)
    for path in sorted(glob.glob(os.path.join(legacy_dir, "*.ini"))):
        cp = configparser.RawConfigParser(delimiters=("=",), interpolation=None,
                                          strict=False, default_section="\0none")
        cp.optionxform = lambda k: k.strip().lower()
        with open(path, encoding="utf-8") as f:
            cp.read_file(f)
        for name in cp.sections():
            data = {k: v.strip() for k, v in cp.items(name)}
            name = name.strip()
            sections[name] = data
            if name.startswith("service:"):
                services[name[len("service:"):].strip()] = data
    return sections, services


def resolve(data, sections, seen=()):
    inh = data.get("inherit")
    out = {}
    if inh:
        inh = inh.strip()
        if inh in seen:
            raise SystemExit("inheritance cycle at %r" % inh)
        if inh not in sections:
            raise SystemExit("unknown inherit target %r" % inh)
        out.update(resolve(sections[inh], sections, seen + (inh,)))
    out.update(data)
    out.pop("inherit", None)
    return out


def parse_bool(v):
    v = v.strip().lower()
    if v in TRUE:
        return True
    if v in FALSE:
        return False
    raise SystemExit("bad boolean %r" % v)


def parse_timeout(v):
    m = re.fullmatch(r"\s*([0-9]*\.?[0-9]+)\s*(ms|s|m|h)?\s*", v)
    if not m:
        raise SystemExit("bad timeout %r" % v)
    mult = {"ms": Fraction(1), None: Fraction(1000), "s": Fraction(1000),
            "m": Fraction(60000), "h": Fraction(3600000)}[m.group(2)]
    ms = Fraction(m.group(1)) * mult
    return int(ms + Fraction(1, 2)) if ms.denominator != 1 else int(ms)


def parse_hosts(v):
    res, seen = [], set()
    for part in v.split(","):
        part = part.strip()
        if not part:
            continue
        if ":" in part:
            h, p = part.rsplit(":", 1)
            h, p = h.strip(), int(p.strip())
        else:
            h, p = part, 80
        if (h, p) not in seen:
            seen.add((h, p))
            res.append({"host": h, "port": p})
    return res


def convert(raw):
    svc = {}
    for k, v in raw.items():
        v = v.strip()
        if k in ("hosts", "timeout", "enabled", "retries", "legacy_mode"):
            continue
        m = ENV_RE.match(v)
        svc[k] = {"env": m.group(1)} if m else v
    if "hosts" in raw:
        svc["hosts"] = parse_hosts(raw["hosts"])
    if "timeout" in raw:
        svc["timeout_ms"] = parse_timeout(raw["timeout"])
    svc["enabled"] = parse_bool(raw["enabled"]) if "enabled" in raw else True
    r = raw.get("retries")
    if r is None:
        svc["retries"] = 3
    elif r.strip().lower() == "unlimited" or int(r) == -1:
        svc["retries"] = None
    else:
        svc["retries"] = int(r)
    if "legacy_mode" in raw and parse_bool(raw["legacy_mode"]):
        svc["deprecated"] = True
    return dict(sorted(svc.items()))


def main():
    if len(sys.argv) != 3:
        sys.exit("usage: migrate.py <legacy dir> <output.json>")
    sections, services = load(sys.argv[1])
    defaults = sections.get("defaults", {})
    result = {}
    for name in sorted(services):
        raw = dict(defaults)
        raw.update(resolve(services[name], sections, ("service:" + name,)))
        result[name] = convert(raw)
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump({"version": 2, "services": result}, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
