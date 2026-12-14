# Changelog

## 2026-12-10
- tax.py: line totals and invoice totals now use exact decimal arithmetic with half-up rounding to 1 grosz (fixes order 1182, where float error turned 1.845 into 1.84).
- format.py: format_money rounds half-up on the decimal value.

## 2026-11-28
- format.py: rewrote format_money (thousands separator is now a space, as on the printed form).

## 2026-10-02
- tax.py: added super_reduced rate (5%).
