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


def _find(par, q):
    """Smallest alive position >= q in a skip array (par[q] == q means alive)."""
    root = q
    while par[root] != root:
        root = par[root]
    while par[q] != root:
        par[q], q = root, par[q]
    return root


def main(path):
    rows = list(csv.DictReader(open(path)))
    n = len(rows)
    groups = []
    norms = []
    if n >= 2:
        norms = [normalize(r["email"]) for r in rows]

        # Only rows sharing a normalized email can ever be paired, so bucket by it.
        buckets = {}
        for idx, key in enumerate(norms):
            buckets.setdefault(key, []).append(idx)
        buckets = [b for b in buckets.values() if len(b) > 1]

        # Every row in a bucket: its bucket number and position in it.
        # id_pos maps a record id to the (bucket, position) slots it occupies.
        # Within a bucket, par is a skip array over positions: a position is
        # removed once its record id has been placed in a group.
        pos = {}
        id_pos = {}
        pars = []
        for b, members in enumerate(buckets):
            for p, idx in enumerate(members):
                pos[idx] = (b, p)
                id_pos.setdefault(rows[idx]["id"], []).append((b, p))
            pars.append(list(range(len(members) + 1)))

        grp = {}  # record id -> index into groups

        def mark(rid, gidx):
            grp[rid] = gidx
            for b, q in id_pos[rid]:
                pars[b][q] = q + 1

        # Pairs (i, j), i < j, are processed in order of i then j, as before:
        # - i ungrouped, first later mate j1 ungrouped: new group [i, j1].
        # - i ungrouped, j1 grouped: i joins j1's group.
        # - i grouped: every later mate j still ungrouped joins i's group.
        # Pairs with both sides already grouped do nothing.
        for i in range(n):
            if i not in pos:
                continue
            b, p = pos[i]
            members = buckets[b]
            par = pars[b]
            rid = rows[i]["id"]
            if grp.get(rid) is None:
                if p + 1 >= len(members):
                    continue
                j1 = members[p + 1]
                rid1 = rows[j1]["id"]
                g1 = grp.get(rid1)
                if g1 is None:
                    groups.append([rid, rid1])
                    gidx = len(groups) - 1
                    mark(rid, gidx)
                    mark(rid1, gidx)
                else:
                    groups[g1].append(rid)
                    mark(rid, g1)
            gidx = grp[rid]
            q = _find(par, p + 1)
            while q < len(members):
                ridj = rows[members[q]]["id"]
                groups[gidx].append(ridj)
                mark(ridj, gidx)
                q = _find(par, q + 1)

    out = []
    for g in groups:
        ids = sorted(set(g), key=int)
        out.append(ids)
    out.sort(key=lambda g: int(g[0]))
    if out:
        first_row = {}
        for idx, r in enumerate(rows):
            first_row.setdefault(r["id"], idx)
    for g in out:
        key = norms[first_row[g[0]]]
        print(f"{key}\t{len(g)}\t{','.join(g)}")
    print(f"# {len(out)} groups, {sum(len(g) for g in out)} records", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1])
