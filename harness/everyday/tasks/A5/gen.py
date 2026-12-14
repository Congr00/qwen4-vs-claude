import random, csv, sys
def gen(path, n, seed):
    rnd = random.Random(seed)
    first = ["anna", "jan", "piotr", "kasia", "marek", "ola", "tomasz", "ewa", "pawel", "zofia", "adam", "maria"]
    last = ["nowak", "kowalski", "wisniewska", "wojcik", "kaminski", "lewandowska", "zielinski", "szymanska", "dabrowski"]
    doms = ["gmail.com", "googlemail.com", "wp.pl", "onet.pl", "example.com", "o2.pl"]
    people = []
    for i in range(n):
        if people and rnd.random() < 0.3:
            f, l, d, tag = rnd.choice(people)  # same person, differently written email
        else:
            f, l, d, tag = rnd.choice(first), rnd.choice(last) + str(rnd.randint(1, 999)), rnd.choice(doms), ""
            people.append((f, l, d, tag))
        local = f + "." + l
        if d in ("gmail.com", "googlemail.com") and rnd.random() < 0.5:
            local = local.replace(".", "") if rnd.random() < 0.5 else local[:3] + "." + local[3:]
            d2 = rnd.choice(["gmail.com", "googlemail.com"])
        else:
            d2 = d
        if rnd.random() < 0.3: local += "+" + rnd.choice(["news", "shop", "x1"])
        email = local + "@" + d2
        if rnd.random() < 0.3: email = email.upper() if rnd.random() < 0.3 else email.capitalize()
        if rnd.random() < 0.1: email = "  " + email + " "
        yield {"id": i + 1, "name": f"{f.title()} {l.title()}", "email": email}
if __name__ == "__main__":
    path, n, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["id", "name", "email"]); w.writeheader(); w.writerows(gen(path, n, seed))
