# LedgerMatch

A merchant receives two copies of a capture notification, a partial refund and a settlement with a differently formatted reference. Show the finance team which balances agree and which records need investigation.

## Start the browser app

Run `python3 app.py` from the repository root using Python 3.9 or newer (Windows: `py -3 app.py`). Open http://127.0.0.1:8765. See [STUDENT-START.md](STUDENT-START.md) for the full setup.

## Issue 1 · Prevent duplicate postings

Each tuple contains an event ID and signed integer paise. Return the sum of first occurrences. A repeated ID always has the same payload. Negative entries represent refunds.

## Issue 2 · Classify refunds and reversals

Given a positive capture and cumulative refund in paise, return captured, partial, refunded or invalid for negative or excessive refunds. A full reversal uses the full refunded amount.

## Issue 3 · Reconcile settlement records

For one merchant and currency, match the reference ignoring case, hyphens and outer whitespace. Sum distinct settlement rows supplied for that reference. Return missing, matched, short or excess. Inputs already have unique row IDs upstream.

## Your contribution

Fix the three workflows and build one original feature using HTML/CSS and Python. Keep the supplied tests intact and add regression tests. Follow [CONTRIBUTING.md](CONTRIBUTING.md) and the [issue briefs](ISSUES.md).
