import sys, os, json, configparser, re

def load(d):
    secs, svc_file = {}, {}
    for f in sorted(x for x in os.listdir(d) if x.endswith(".ini")):
        cp = configparser.ConfigParser(interpolation=None); cp.optionxform = str.lower
        cp.read(os.path.join(d, f))
        for s in cp.sections():
            secs[s] = {k: v for k, v in cp.items(s)}  # later file wins entirely
    return secs

def resolve(secs, name, seen=()):
    own = dict(secs[name]); parent = own.pop("inherit", None); base = {}
    if parent: base = resolve(secs, parent.strip(), seen + (name,))
    base.update(own); return base

def boolv(v): return v.strip().lower() in ("yes", "true", "on", "1")

def ms(v):
    v = v.strip().lower(); m = re.fullmatch(r"([0-9.]+)\s*(ms|s|m|h)?", v)
    n = float(m.group(1)); u = m.group(2) or "s"
    return int(round(n * {"ms": 1, "s": 1000, "m": 60000, "h": 3600000}[u]))

def conv(raw):
    out = {}
    for k, v in raw.items():
        v = v.strip()
        if k == "hosts":
            hs = []
            for p in v.split(","):
                p = p.strip()
                if not p: continue
                h, _, port = p.partition(":"); e = {"host": h.strip(), "port": int(port) if port else 80}
                if e not in hs: hs.append(e)
            out["hosts"] = hs
        elif k == "timeout": out["timeout_ms"] = ms(v)
        elif k == "enabled": out["enabled"] = boolv(v)
        elif k == "retries": out["retries"] = None if v.lower() in ("-1", "unlimited") else int(v)
        elif k == "legacy_mode":
            if boolv(v): out["deprecated"] = True
        elif re.fullmatch(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}", v): out[k] = {"env": v[2:-1]}
        else: out[k] = v
    out.setdefault("enabled", True); out.setdefault("retries", 3)
    return dict(sorted(out.items()))

def migrate(d):
    secs = load(d); dfl = secs.get("defaults", {})
    res = {}
    for s in sorted(secs):
        if s.startswith("service:"):
            raw = dict(dfl); raw.update(resolve(secs, s)); res[s[8:]] = conv(raw)
    return {"version": 2, "services": dict(sorted(res.items()))}

if __name__ == "__main__":
    json.dump(migrate(sys.argv[1]), open(sys.argv[2], "w"), indent=2)
