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


def same_mailbox(a, b):
    return normalize(a["email"]) == normalize(b["email"])


def main(path):
    rows = list(csv.DictReader(open(path)))
    groups = []
    keys = []
    if len(rows) >= 2:
        keys = [normalize(r["email"]) for r in rows]
        # Rows with equal normalized email are exactly the pairs that match.
        # Members of each mailbox, in file order; mailboxes in order of first row.
        members = {}
        for idx, key in enumerate(keys):
            members.setdefault(key, []).append(idx)
        # Each id string sits in at most one group, so a dict maps id -> group index.
        group_of = {}
        # The original pairwise scan only changes state for pairs (first, later)
        # within a mailbox: every later pair (x, y) finds x and y already grouped.
        for idxs in members.values():
            if len(idxs) < 2:
                continue
            a = rows[idxs[0]]["id"]
            for j in idxs[1:]:
                b = rows[j]["id"]
                ga = group_of.get(a)
                gb = group_of.get(b)
                if ga is None and gb is None:
                    groups.append([a, b])
                    group_of[a] = group_of[b] = len(groups) - 1
                elif ga is not None and gb is None:
                    groups[ga].append(b)
                    group_of[b] = ga
                elif ga is None and gb is not None:
                    groups[gb].append(a)
                    group_of[a] = gb
    out = []
    for g in groups:
        ids = sorted(set(g), key=int)
        out.append(ids)
    out.sort(key=lambda g: int(g[0]))
    if out:
        first_key = {}
        for idx, r in enumerate(rows):
            first_key.setdefault(r["id"], keys[idx])
    for g in out:
        key = first_key[g[0]]
        print(f"{key}\t{len(g)}\t{','.join(g)}")
    print(f"# {len(out)} groups, {sum(len(g) for g in out)} records", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1])
