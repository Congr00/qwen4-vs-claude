"""Finds customer records that belong to the same mailbox and prints the duplicate groups.
Usage: python3 dedupe.py customers.csv > groups.txt"""
import csv, re, sys


def normalize(email):
    email = email.strip().lower()
    local, _, domain = email.partition("@")
    local = re.sub(r"\+.*$", "", local)            # drop +tags
    if domain == "googlemail.com":
        domain = "gmail.com"
    if domain == "gmail.com":
        local = local.replace(".", "")              # gmail ignores dots
    return local + "@" + domain


def main(path):
    with open(path) as f:
        rows = list(csv.DictReader(f))
    # bucket rows by normalized mailbox (normalize each row once)
    keys = [normalize(r["email"]) for r in rows] if len(rows) > 1 else []
    buckets = {}
    for idx, k in enumerate(keys):
        buckets.setdefault(k, []).append(idx)
    groups = []
    where = {}  # id -> group list
    # same pair order as the original i<j scan, restricted to equal mailboxes
    for i in range(len(keys)):
        b = buckets[keys[i]]
        if len(b) < 2:
            continue
        idi = rows[i]["id"]
        for j in b:
            if j <= i:
                continue
            idj = rows[j]["id"]
            gi = where.get(idi)
            gj = where.get(idj)
            if gi is None and gj is None:
                g = [idi, idj]
                groups.append(g)
                where[idi] = g
                where[idj] = g
            elif gi is not None and gj is None:
                gi.append(idj)
                where[idj] = gi
            elif gi is None and gj is not None:
                gj.append(idi)
                where[idi] = gj
    out = []
    for g in groups:
        ids = sorted(set(g), key=int)
        out.append(ids)
    out.sort(key=lambda g: int(g[0]))
    first_by_id = {}
    for r in rows:
        first_by_id.setdefault(r["id"], r)
    for g in out:
        key = normalize(first_by_id[g[0]]["email"])
        print(f"{key}\t{len(g)}\t{','.join(g)}")
    print(f"# {len(out)} groups, {sum(len(g) for g in out)} records", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1])
