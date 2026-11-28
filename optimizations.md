# Optimizations

## Implemented

- `net()` uses a set of seen event IDs and a single pass through the events. This enforces idempotency in the workflow itself; the product layer also filters duplicate notifications before grouping payment totals.
- Settlement reconciliation normalizes each reference and sums matching lines, avoiding false mismatches when transfers are split across rows or references differ in case, hyphens, or surrounding whitespace.
- Refund validation now checks the capture/refund boundaries explicitly, preventing partial or invalid refunds from being mislabeled as fully refunded.
- CSV and PDF downloads improve usability by allowing the displayed results to be saved. Both formats use the Python standard library; no dependency was added. The PDF writer handles page breaks, repeated table headings, and page numbers.

No runtime or memory benchmark was taken, so these changes are described as correctness and usability improvements rather than measured speed gains.

## Considered but not implemented

No alternative export libraries or performance implementations were benchmarked. The current standard-library exporter meets the tested output requirements; there is no measured comparison to claim.

## Future improvements

- Benchmark CSV/PDF generation and memory use with larger result tables before optimizing.
- Consider streaming CSV output if future usage exceeds the current request-size and row limits.
- Add browser-level download tests in addition to the current exporter and HTTP handler tests.
