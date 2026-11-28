# AI Tool Use

This work was human-directed. I set the requirements, supplied examples, guided the tools toward specific tasks, reviewed the proposed changes, and checked the results. The AI tools did not independently plan or complete the project.

## Copilot

I used Copilot for debugging and targeted implementation assistance on the duplicate-payment, refund-state, and settlement-reconciliation behavior, including related tests. I supplied the expected cases, corrected the direction when an event-ID-only approach did not cover different IDs for the same payment reference, and chose the final behavior. I verified the result with focused tests and `python3 -m unittest discover`.

## Antigravity IDE

I used Antigravity IDE while adding the CSV/PDF export feature. I directed the feature requirements and reviewed the implementation. The export feature is in commit [`3425630`](https://github.com/AI-with-Dev/ledgermatch-opensource-eval/commit/3425630).

## Verification

I ran `python3 -m unittest discover`; all **306 tests passed**. Export tests cover CSV structure, PDF structure and pagination, filenames, and the HTTP download routes.
