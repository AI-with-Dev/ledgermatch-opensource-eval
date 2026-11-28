# Challenges

## Challenge 1: Distinguishing an event ID from a payment reference

- **What happened?** The first duplicate-notification example repeated the same event ID, so filtering by event ID prevented that amount from being counted twice. A later example had the same positive payment reference with two different event IDs, which still produced a doubled expected amount.
- **What did you try first, and what did you observe?** We first deduplicated by event ID. The later input showed that event-ID deduplication alone did not cover repeated positive notifications for the same payment reference.
- **How did you find the cause?** We compared the payment reference and event-ID columns in the submitted rows and traced the amount used to build the expected payment total.
- **What change resolved it?** The product layer now counts a positive notification once per normalized payment reference while still filtering repeated event IDs. Distinct negative refund events are retained by their event IDs. Separately, `net()` itself now enforces first-occurrence event-ID behavior when called directly.
- **What would you do differently next time?** Establish and test the roles of the payment reference and event ID up front, including a case where one reference has different event IDs and a case with repeated refund IDs.

## Challenge 2: Settlement lines are separate transfers

- **What happened?** A payment expected to total 1,000 paise had two settlement lines of 500 paise each. Checking whether one line exactly equaled the expected total incorrectly reported the payment as missing.
- **What did you try first, and what did you observe?** The initial matching logic compared the expected amount with individual rows instead of the sum of all matching rows.
- **How did you find the cause?** We traced the screenshot's two 500-paise settlement lines and compared their combined amount with the expected total.
- **What change resolved it?** `match()` now normalizes references and sums all matching settlement amounts before returning `matched`, `short`, or `excess`; it returns `missing` when no line matches.
- **What would you do differently next time?** Include split settlement lines and differently formatted references in the first reconciliation test set.

## Challenge 3: Refund states need amount boundaries

- **What happened?** The original state logic treated any nonzero refund as a full refund. A 200-paise refund against a 1,000-paise capture therefore appeared as `refunded`.
- **What did you try first, and what did you observe?** We checked the refund-state examples and found the logic tested truthiness rather than the relationship between the refund and capture.
- **How did you find the cause?** A concrete 1,000-paise capture with a cumulative refund of 200 exposed the incorrect result; negative and over-capture values also needed invalid handling.
- **What change resolved it?** `state()` now checks invalid boundaries first, then distinguishes zero, partial, and full refunds.
- **What would you do differently next time?** Write down the boundary table (negative, zero, partial, equal, greater-than-capture) before changing the implementation.

## Other challenges

The documented starter suite had 300 tests, with 56 passing and 244 intentional failures. After the workflow fixes and the export feature were completed, `python3 -m unittest discover` passed all 306 tests. No other major blockers were encountered.
