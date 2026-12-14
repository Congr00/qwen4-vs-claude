ANSWER: Python 3.15.0 (final) was released on October 9, 2026; the extra third release candidate (3.15.0rc3, issued October 2, 2026) and the one-week postponement of the final were caused by last-minute release blockers in PEP 810 (Explicit lazy imports).

I fetched the official python.org release page for 3.15.0, which states "Release date: Oct. 9, 2026", and the Python Insider (blog.python.org) post "Python 3.15.0 (final) is here!" dated October 9, 2026, confirming the date. The key evidence is the rc3 announcement post "Python 3.15.0 candidate 3 is here!" (October 2, 2026), which explains: "We got some last-minute lazy-import release blockers, and it makes sense to include them in 3.15.0 final... so this week's planned 3.15.0 final is postponed until next week, and here's an extra 3.15.0rc3." The What's New in Python 3.15 documentation confirms the lazy-imports feature is PEP 810 ("Explicit lazy imports for faster startup times"), and PEP 790 (the 3.15 release schedule) lists 3.15.0 candidate 3 on 2026-10-02 and the final on 2026-10-09.

Sources:
- https://www.python.org/downloads/release/python-3150/ (release date: Oct. 9, 2026)
- https://blog.python.org/2026/10/python-3150-rc3/ (extra rc3 and postponed final due to last-minute lazy-import release blockers)
- https://blog.python.org/2026/10/python-3150-final-is-here/ (final release, October 9, 2026)
- https://docs.python.org/3.15/whatsnew/3.15.html (PEP 810: Explicit lazy imports)
- https://peps.python.org/pep-0790/ (3.15 release schedule: rc3 2026-10-02, final 2026-10-09)