"""Finds customer records that belong to the same mailbox and prints the duplicate groups.
Usage: python3 dedupe.py customers.csv > groups.txt"""
import csv, re, sys

_TAG = re.compile(r"\+.*$")


def normalize(email):
    email = email.strip().lower()
    local, _, domain = email.partition("@")
    local = _TAG.sub("", local)            # drop +tags
    if domain == "googlemail.com":
        domain = "gmail.com"
    if domain == "gmail.com":
        local = local.replace(".", "")              # gmail ignores dots
    return local + "@" + domain


def main(path):
    with open(path) as f:
        rows = list(csv.DictReader(f))
    n = len(rows)
    keys = [normalize(r["email"]) for r in rows] if n > 1 else []
    ids = [r["id"] for r in rows]
    buckets = {}
    for i, k in enumerate(keys):
        buckets.setdefault(k, []).append(i)
    multi = [b for b in buckets.values() if len(b) > 1]
    try:
        unique = len(set(map(int, ids))) == n and len(set(ids)) == n
    except ValueError:
        unique = False
    if unique:
        # distinct ids: every bucket of 2+ rows forms exactly one group
        out = [(sorted((ids[i] for i in b), key=int), b[0]) for b in multi]
    else:
        # ids may repeat: replay the original pairwise grouping, matching pairs only
        pairs = sorted((i, j) for b in multi for x, i in enumerate(b) for j in b[x + 1:])
        groups = []
        where = {}  # id -> ascending indexes of groups containing it

        def add(g, v):
            w = where.setdefault(v, [])
            if g not in w:
                w.append(g)
                w.sort()
            groups[g].append(v)

        for i, j in pairs:
            wi, wj = where.get(ids[i]), where.get(ids[j])
            if not wi and not wj:
                groups.append([])
                add(len(groups) - 1, ids[i])
                add(len(groups) - 1, ids[j])
            elif wi and not wj:
                add(wi[0], ids[j])
            elif wj and not wi:
                add(wj[0], ids[i])
        first = {}
        for i, v in enumerate(ids):
            first.setdefault(v, i)
        out = [(sorted(set(g), key=int), None) for g in groups]
        out = [(g, first[g[0]]) for g, _ in out]
    out.sort(key=lambda t: int(t[0][0]))
    w = sys.stdout.write
    for g, r in out:
        w(f"{keys[r]}\t{len(g)}\t{','.join(g)}\n")
    print(f"# {len(out)} groups, {sum(len(g) for g, _ in out)} records", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1])
