# Changelog

## Unreleased
- tax.py: line totals and invoice totals are computed in Decimal and rounded half-up per line (fixes 1 grosz error from float rounding, e.g. order 1182: 1.50 × 1.23 = 1.845 was rounded to 1.84).

## 2026-11-28
- format.py: rewrote format_money (thousands separator is now a space, as on the printed form).

## 2026-10-02
- tax.py: added super_reduced rate (5%).
