ANSWER: Python 3.15.0 final was released on October 9, 2026; the extra third release candidate (3.15.0rc3) was caused by last-minute lazy-import release blockers, which map to PEP 810 (Explicit lazy imports for faster startup times).

I checked the Python 3.15.0 release page, which gives the release date and lists PEP 810 as the lazy-imports feature. The 3.15.0rc3 announcement says "We got some last-minute lazy-import release blockers... this week's planned 3.15.0 final is postponed until next week, and here's an extra 3.15.0rc3" and gives its release date as Oct. 2, 2026. The announcement does not cite PEP 810 by number, so the PEP link is my inference from the 3.15.0 feature list, which names PEP 810 as explicit lazy imports. The PEP 790 schedule shows 3.15.0 final planned for 2026-10-09 with rc3 on 2026-10-02 and no extra RC listed, which is consistent with the postponement. The 3.15.0 page also notes it has since been superseded by 3.15.3, which is not relevant to the answer.

Sources:
- https://www.python.org/downloads/release/python-3150/ (final release date: Oct. 9, 2026; PEP 810 listed as lazy imports)
- https://www.python.org/downloads/release/python-3150rc3/ (extra rc3 due to lazy-import release blockers; postponement of final; rc3 date Oct. 2, 2026)
- https://peps.python.org/pep-0790/ (3.15 release schedule: rc3 2026-10-02, final 2026-10-09)
