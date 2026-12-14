import csv, re, sys
from collections import OrderedDict
TAG = re.compile(r"\+.*$")
def normalize(email):
    email = email.strip().lower(); local, _, domain = email.partition("@"); local = TAG.sub("", local)
    if domain == "googlemail.com": domain = "gmail.com"
    if domain == "gmail.com": local = local.replace(".", "")
    return local + "@" + domain
def main(path):
    groups = OrderedDict()
    for r in csv.DictReader(open(path)):
        groups.setdefault(normalize(r["email"]), []).append(r["id"])
    out = [(k, sorted(set(v), key=int)) for k, v in groups.items() if len(v) > 1]
    out.sort(key=lambda kv: int(kv[1][0]))
    sys.stdout.write("".join(f"{k}\t{len(g)}\t{','.join(g)}\n" for k, g in out))
    print(f"# {len(out)} groups, {sum(len(g) for k, g in out)} records", file=sys.stderr)
if __name__ == "__main__": main(sys.argv[1])
