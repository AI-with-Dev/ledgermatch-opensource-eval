# Approach

## Problem understood

LedgerMatch takes payment notifications, settlement lines, and refund-review data and shows whether the merchant's expected funds reconcile with the amount paid out. The three workflows need to handle repeated event IDs, classify cumulative refunds correctly, and compare totals across settlement lines even when references have different formatting. The browser app also needs to make the results easy to share.

## Codebase map

- [`app.py`](app.py) serves the local browser app, validates submitted CSV rows, calls the product evaluation, renders result tables, and handles CSV/PDF downloads.
- [`index.html`](index.html) and [`style.css`](style.css) provide the browser interface and styling.
- [`inputs.py`](inputs.py) parses rows and applies input converters.
- [`product.py`](product.py) defines the input fields and combines the workflow functions into the three result tables. It filters repeated event IDs and prevents multiple positive notifications for the same normalized payment reference from inflating the payment total.
- [`workflows.py`](workflows.py) contains the reusable `net`, `state`, and `match` calculations.
- [`exporter.py`](exporter.py) serializes result tables to CSV and creates paginated PDF output using the Python standard library.
- [`test_contract.py`](test_contract.py), [`test_extended_contract.py`](test_extended_contract.py), and [`test_scale_contract.py`](test_scale_contract.py) test the workflows. [`test_product.py`](test_product.py) and [`test_exporter.py`](test_exporter.py) cover the product-level regression and export behavior.

The request path is: browser form → `app.py` CSV validation → `product.evaluate()` → workflow functions → rendered tables. The export buttons submit the current form data to the matching export route, which evaluates the same inputs and serializes the result tables.

## Plan and decisions

1. Make `net(events)` count only the first occurrence of an event ID, preserving signed amounts so distinct refunds still affect the net.
2. In the product layer, also guard positive notifications by normalized payment reference. This handles repeated captures with distinct notification IDs for the same payment. Negative events remain identified by event ID.
3. Classify refunds by comparing cumulative refund with a positive capture: zero is `captured`, a value strictly between zero and capture is `partial`, equality is `refunded`, and negative or excessive values are `invalid`.
4. Normalize settlement references by stripping outer whitespace, removing hyphens, and ignoring case. Sum all matching settlement lines before comparing against the expected amount.
5. Keep matched rows visible in the Follow-up exceptions table as requested, as well as in All payments.
6. Add CSV and PDF downloads without adding third-party dependencies. The PDF uses a landscape page layout, repeats table headers when a table continues on another page, and includes page numbers.

## Implementation summary

- The workflow fixes and product behavior are in commit [`92af54d`](https://github.com/AI-with-Dev/ledgermatch-opensource-eval/commit/92af54d), including changes to `product.py` and `workflows.py`.
- The CSV/PDF export feature is in commit [`3425630`](https://github.com/AI-with-Dev/ledgermatch-opensource-eval/commit/3425630). It adds `exporter.py`, integrates download routes and buttons in `app.py`, adds a sample fixture, and tests the exports.
- No pull request link was provided.

## Verification

- The starter documentation records a baseline of 56 passing and 244 intentional failures out of 300 tests. During the work, the duplicate-payment, refund-state, settlement-match, and direct `net()` behaviors were tested against their contract cases.
- Final command: `python3 -m unittest discover` — **306 tests passed**.
- In the supplied browser example, payment A has a repeated 1,000-paise capture notification and two separate 500-paise settlement lines. The expected total is 1,000, the settled total is 1,000, the difference is zero, and the result is `matched`. Payment B remains short by 100 paise. The export tests also verify CSV/PDF contents and HTTP download responses.
