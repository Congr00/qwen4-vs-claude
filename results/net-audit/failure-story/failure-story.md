# Failure story: sympy__sympy-19040 (Qwen 137 kroków vs Sonnet 12)

> **Uwaga dla narratora (ważne):** w danych NIE MA wyniku „resolved" per instancja (`preds.eval.json` zawiera tylko patche, nie werdykty). Nie wiem więc, czy Qwen to zadanie zaliczył. Jego patch jest identyczny z upstreamowym (patrz niżej), więc prawdopodobnie tak – ale to wniosek, nie fakt z plików. To jest historia „kręcenia się w kółko", a nie „porażki" w sensie testów.
> Dwa kandydaci z największą liczbą kroków (psf__requests-6028: 150, matplotlib__matplotlib-25775: 148) to NIE pętle w kodzie – to awaria Dockera („No such container"), model tylko czekał `sleep 300`. Odrzucone.

## Historia

Błąd w sympy: `factor((x-1)*(y-1), extension=[I])` gubi czynnik `(y-1)`. Przyczyna to jedna literka – w `dmp_ext_factor` wywołanie `dmp_sqf_norm(f, …)` powinno dostać `F`, czyli oryginalny wielomian, a nie jego „część bezkwadratową".

Sonnet w 12 krokach (ok. 1 minuta) zajrzał do `dmp_ext_factor`, zrobił jeden eksperyment, uznał, że wina leży w `dmp_gcd`/`dmp_sqf_part`, poprawił `dmp_sqf_part`, odpalił testy i oddał patch.

Qwen przez 93 kroki schodził coraz głębiej: `sqfreetools`, `densetools`, `rings`, `compatibility`, `euclidtools`. Pisał kolejne jednorazowe skrypty (ponad 50 z pierwszych 93 poleceń to ad-hoc Python) i podkładał własne debug-printy. W kroku 47 uznał, że to „wstrzyknięty bug". W kroku 78 ogłosił, że GCD jest błędny – po czym w kroku 86 sam się poprawił: pomylił się w pochodnej, GCD był dobry. Po 93 krokach zmienił taktykę: ściągnął z internetu sympy 1.6, zrobił `diff` i znalazł jednolinijkową poprawkę. Potem jeszcze przeczytał przez API GitHuba pull request #19040 – numer zgodny z id zadania – i wkleił tę poprawkę. Resztę kroków (110–137) zajęły testy, w tym pułapka: po `git stash` Python używał starego `.pyc`.

Finał: `Submitted`, patch to dokładnie ta jedna linia z upstreamu.

## Cytaty

1. krok 47 (tekst): `This looks like an injected bug. Let me check git history of these files.`
2. krok 86 (rozumowanie): `Wait, is gcd = (x-1)(y-1)² really wrong? … Hmm, wait — let me recompute h.`
3. krok 94 (tekst): `Let me check if I can access the internet to find the actual upstream fix.`
4. krok 108 (komenda, skrót): `url = "https://api.github.com/repos/sympy/sympy/pulls/19040/files"`
5. krok 109 (tekst): `Confirmed. The merged fix is a one-line change in `factortools.py`. Let me apply it.`
6. krok 128 (tekst): `Classic mtime collision issue — the `.pyc` was compiled from the stashed (reverted) source within the same second.`

## Liczby

| | Qwen | Sonnet |
|---|---|---|
| kroki (tury asystenta) | 137 | 12 |
| czas (pierwszy→ostatni timestamp) | ok. 46,6 min | ok. 1,2 min |
| tokeny wyjściowe (suma) | 68 892 | 2 758 |
| tokeny wejściowe (suma po wszystkich wywołaniach) | 7 409 250 (z czego 7 374 004 z cache) | 83 303 |
| koszt w trajektorii | 0.0 (model lokalny) | 0.0606 USD |
| status | Submitted | Submitted |

Kroki 1–93 to szukanie na własną rękę, 94–109 to sięgnięcie po upstream, 110–137 to weryfikacja. Pliki: `out/loop.txt` (lista komend), `out/steps.csv`.

## Runner-upy

- **mwaskom__seaborn-3187** – 112 kroków vs 6 u Sonneta; Qwen miał poprawkę w kroku 15 (z pobranego seaborn 0.13.2), potem kontener padł i do końca (`TimeExceeded`) słał `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT`, patch pusty.
- **psf__requests-6028** – 150 kroków (limit) vs 4; po `git clone` w kroku 12 kontener zniknął („No such container"), ~130 kroków `sleep`/`echo`; awaria infrastruktury, nie pętla w kodzie.
- **matplotlib__matplotlib-25775** – 148 kroków vs 10; Qwen pobrał diff upstreamowego PR #25775, kontener padł przy `git apply`, reszta to `sleep 300`.
