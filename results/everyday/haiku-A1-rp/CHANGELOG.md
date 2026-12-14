# Changelog

## 2026-12-10
- tax.py: line totals are now computed in Decimal and rounded half-up per line (float `round()` gave 1.84 for 1.50 × 1.23 = 1.845, so order 1182 printed 57,32 instead of 57,33).
- format.py: format_money rounds half-up via Decimal instead of relying on float formatting.

## 2026-11-28
- format.py: rewrote format_money (thousands separator is now a space, as on the printed form).

## 2026-10-02
- tax.py: added super_reduced rate (5%).
