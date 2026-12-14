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
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            if same_mailbox(rows[i], rows[j]):
                gi = next((g for g in groups if rows[i]["id"] in g), None)
                gj = next((g for g in groups if rows[j]["id"] in g), None)
                if gi is None and gj is None:
                    groups.append([rows[i]["id"], rows[j]["id"]])
                elif gi is not None and gj is None:
                    gi.append(rows[j]["id"])
                elif gi is None and gj is not None:
                    gj.append(rows[i]["id"])
    out = []
    for g in groups:
        ids = sorted(set(g), key=int)
        out.append(ids)
    out.sort(key=lambda g: int(g[0]))
    for g in out:
        key = normalize(next(r for r in rows if r["id"] == g[0])["email"])
        print(f"{key}\t{len(g)}\t{','.join(g)}")
    print(f"# {len(out)} groups, {sum(len(g) for g in out)} records", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1])
