# Changelog

## 2026-12-10
- tax.py: line totals are now computed with Decimal and rounded half-up to 1 grosz
  (was: binary floats + banker's rounding, which lost 1 grosz on exact .xx5 cases,
  e.g. order 1182); invoice totals sum the rounded lines exactly.

## 2026-11-28
- format.py: rewrote format_money (thousands separator is now a space, as on the printed form).

## 2026-10-02
- tax.py: added super_reduced rate (5%).
