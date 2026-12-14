"""Finds customer records that belong to the same mailbox and prints the duplicate groups.
Usage: python3 dedupe.py customers.csv > groups.txt"""
import csv, re, sys

_PLUS = re.compile(r"\+.*$")  # same pattern as the old inline re.sub, precompiled


def normalize(email):
    email = email.strip().lower()
    local, _, domain = email.partition("@")
    local = _PLUS.sub("", local)            # drop +tags
    if domain == "googlemail.com":
        domain = "gmail.com"
    if domain == "gmail.com":
        local = local.replace(".", "")              # gmail ignores dots
    return local + "@" + domain


def main(path):
    rows = list(csv.DictReader(open(path)))
    n = len(rows)
    if n < 2:
        # The old code only ever normalized emails inside pairwise comparisons,
        # so with fewer than two rows nothing is compared and nothing is printed.
        print("# 0 groups, 0 records", file=sys.stderr)
        return

    # Normalize every row's email exactly once, memoized on the raw string.
    cache = {}
    norm = []
    for r in rows:
        e = r["email"]
        v = cache.get(e)
        if v is None:
            v = cache[e] = normalize(e)
        norm.append(v)

    # .get, not []: the old code only touched r["id"] inside the pairwise
    # loop, so a file with no id column and no matching pair never raised.
    ids = [r.get("id") for r in rows]

    if len(set(ids)) == n:
        # Fast path: every id belongs to exactly one row, so the old code's
        # "find the group containing this id" lookups can never confuse rows.
        # Its pairwise merging then reduces to: all rows sharing a normalized
        # email form one group (the first pair of a class creates it, every
        # later pair just joins it), and classes of one row never appear.
        classes = {}
        for i, e in enumerate(norm):
            if e in classes:
                classes[e].append(i)
            else:
                classes[e] = [i]
        out = []
        for e, idxs in classes.items():
            if len(idxs) < 2:
                continue
            gids = sorted({ids[i] for i in idxs}, key=int)
            # Classes enter `out` in first-appearance order, which is exactly
            # the order the old code created its groups in; the sort below is
            # stable, matching the old sort key int(g[0]).
            out.append((int(gids[0]), e, gids))
        out.sort(key=lambda t: t[0])
        for _, e, gids in out:
            print(f"{e}\t{len(gids)}\t{','.join(gids)}")
        print(f"# {len(out)} groups, {sum(len(g) for _, _, g in out)} records",
              file=sys.stderr)
        return

    # Fallback: the file contains duplicate ids. The old code tracked groups by
    # id, so an id appearing in rows with different emails can end up in the
    # "wrong" group, and a pair whose two ids already sit in two different
    # groups is skipped instead of merged. Reproduce that exactly with a
    # union-find over ids plus a per-root "is a group" flag, visiting pairs in
    # the old code's order (i ascending, then j ascending):
    #   - both ids ungrouped      -> new group            (union + group)
    #   - exactly one grouped     -> join that group      (union + group)
    #   - both grouped, same group-> nothing
    #   - both grouped, different -> nothing (the old code never merged groups)
    parent = {x: x for x in ids}
    size = dict.fromkeys(parent, 1)
    grouped = set()  # roots whose component is currently a group

    def find(x):
        r = x
        while parent[r] != r:
            r = parent[r]
        while parent[x] != r:  # path compression
            parent[x], x = r, parent[x]
        return r

    classes = {}
    for i, e in enumerate(norm):
        if e in classes:
            classes[e].append(i)
        else:
            classes[e] = [i]

    # Per-class cursor so each row's partner list starts where the last one
    # left off; members are stored in row order, so this yields exactly the
    # old code's (i, j>i) pair order without rescanning earlier members.
    ptr = dict.fromkeys(classes, 0)
    for i in range(n):
        e = norm[i]
        members = classes[e]
        p = ptr[e]
        mlen = len(members)
        while p < mlen and members[p] <= i:
            p += 1
        ptr[e] = p
        if p == mlen:
            continue
        id_i = ids[i]
        for j in members[p:]:
            id_j = ids[j]
            a = find(id_i)
            b = find(id_j)
            if a == b:
                # Same component: a no-op unless it is still an ungrouped
                # singleton, i.e. id_i == id_j seen for the first time, where
                # the old code created the group [id, id].
                grouped.add(a)
            elif a in grouped and b in grouped:
                pass  # both already grouped: old code did nothing
            else:
                if size[a] < size[b]:
                    a, b = b, a
                parent[b] = a
                size[a] += size[b]
                grouped.add(a)

    first_row = {}
    for i, x in enumerate(ids):
        if x not in first_row:
            first_row[x] = i

    comps = {}
    for x in ids:
        r = find(x)
        if r in grouped:
            if r in comps:
                comps[r].append(x)
            else:
                comps[r] = [x]

    out = [sorted(set(members), key=int) for members in comps.values()]
    out.sort(key=lambda g: int(g[0]))
    for g in out:
        key = norm[first_row[g[0]]]
        print(f"{key}\t{len(g)}\t{','.join(g)}")
    print(f"# {len(out)} groups, {sum(len(g) for g in out)} records", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1])