#!/usr/bin/env python3
"""Command-line expense tracker using SQLite (standard library only)."""

import argparse
import os
import re
import sqlite3
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path

AMOUNT_RE = re.compile(r"^\d+(?:\.\d{1,2})?$")
DATE_FMT = "%Y-%m-%d"
MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")

SCHEMA = """
CREATE TABLE IF NOT EXISTS expenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    amount_cents INTEGER NOT NULL,
    category TEXT NOT NULL,
    note TEXT,
    date TEXT NOT NULL
)
"""


def get_db_path():
    """Return the database path: EXPENSES_DB env var, else expenses.db next to this script."""
    return os.environ.get("EXPENSES_DB") or str(Path(__file__).resolve().parent / "expenses.db")


def connect():
    conn = sqlite3.connect(get_db_path())
    conn.execute(SCHEMA)
    conn.commit()
    return conn


def parse_amount(text):
    """Validate an amount string; return integer cents. Raises ValueError on bad input."""
    if not AMOUNT_RE.match(text):
        raise ValueError(
            f"invalid amount: {text!r} (expected a positive number with at most 2 decimals)"
        )
    value = Decimal(text)
    if value <= 0:
        raise ValueError(f"invalid amount: {text!r} (must be greater than zero)")
    return int(value * 100)


def parse_date(text):
    """Validate a YYYY-MM-DD date string. Raises ValueError on bad input."""
    try:
        datetime.strptime(text, DATE_FMT)
    except ValueError:
        raise ValueError(f"invalid date: {text!r} (expected YYYY-MM-DD)")
    return text


def parse_month(text):
    """Validate a YYYY-MM month string. Raises ValueError on bad input."""
    if not MONTH_RE.match(text):
        raise ValueError(f"invalid month: {text!r} (expected YYYY-MM)")
    return text


def format_cents(cents):
    return f"{cents // 100}.{cents % 100:02d}"


def cmd_add(args):
    cents = parse_amount(args.amount)
    date = parse_date(args.date) if args.date else datetime.now().strftime(DATE_FMT)
    conn = connect()
    try:
        cur = conn.execute(
            "INSERT INTO expenses (amount_cents, category, note, date) VALUES (?, ?, ?, ?)",
            (cents, args.category, args.note, date),
        )
        conn.commit()
    finally:
        conn.close()
    print(f"Added expense {cur.lastrowid}: {format_cents(cents)} {args.category} on {date}")


def cmd_list(args):
    query = "SELECT id, date, amount_cents, category, note FROM expenses"
    params = []
    clauses = []
    if args.category:
        clauses.append("category = ?")
        params.append(args.category)
    if args.month:
        clauses.append("date LIKE ?")
        params.append(args.month + "-%")
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY date, id"
    conn = connect()
    try:
        rows = conn.execute(query, params).fetchall()
    finally:
        conn.close()
    if not rows:
        print("No expenses found.")
        return
    for row_id, date, cents, category, note in rows:
        note_part = f"  {note}" if note else ""
        print(f"{row_id:>4}  {date}  {format_cents(cents):>10}  {category}{note_part}")


def cmd_report(args):
    month = parse_month(args.month)
    conn = connect()
    try:
        rows = conn.execute(
            "SELECT category, SUM(amount_cents) FROM expenses "
            "WHERE date LIKE ? GROUP BY category ORDER BY category",
            (month + "-%",),
        ).fetchall()
    finally:
        conn.close()
    if not rows:
        print(f"No expenses found for {month}.")
        return
    print(f"Report for {month}")
    width = max(len(category) for category, _ in rows)
    total = 0
    for category, cents in rows:
        total += cents
        print(f"  {category:<{width}}  {format_cents(cents):>12}")
    print(f"  {'-' * width}  {'-' * 12}")
    print(f"  {'TOTAL':<{width}}  {format_cents(total):>12}")


def cmd_delete(args):
    conn = connect()
    try:
        cur = conn.execute("DELETE FROM expenses WHERE id = ?", (args.id,))
        conn.commit()
    finally:
        conn.close()
    if cur.rowcount == 0:
        raise ValueError(f"no expense with id {args.id}")
    print(f"Deleted expense {args.id}.")


def build_parser():
    parser = argparse.ArgumentParser(prog="expenses", description="Track expenses in SQLite.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="Add an expense.")
    p_add.add_argument("amount", help="Positive amount with at most 2 decimals, e.g. 12.50")
    p_add.add_argument("category", help="Category name")
    p_add.add_argument("--note", help="Optional note")
    p_add.add_argument("--date", help="Date as YYYY-MM-DD (default: today)")
    p_add.set_defaults(func=cmd_add)

    p_list = sub.add_parser("list", help="List expenses.")
    p_list.add_argument("--category", help="Only this category")
    p_list.add_argument("--month", help="Only this month (YYYY-MM)")
    p_list.set_defaults(func=cmd_list)

    p_report = sub.add_parser("report", help="Show totals per category for a month.")
    p_report.add_argument("--month", required=True, help="Month as YYYY-MM")
    p_report.set_defaults(func=cmd_report)

    p_delete = sub.add_parser("delete", help="Delete an expense by id.")
    p_delete.add_argument("id", type=int, help="Expense id")
    p_delete.set_defaults(func=cmd_delete)

    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        args.func(args)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())