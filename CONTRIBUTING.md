# Contribution guide

1. Fork [Zenith-Opensource/ledgermatch](https://github.com/Zenith-Opensource/ledgermatch) and clone your fork. From the repository root, create your working branch with `git switch -c evaluation/YOUR_HANDLE`.
2. Read [README.md](README.md), [STUDENT-START.md](STUDENT-START.md) and [ISSUES.md](ISSUES.md). Start the browser app with `python3 app.py` and open http://127.0.0.1:8765. Use Python 3.9 or newer; on Windows replace `python3` with `py -3`.
3. In a second terminal, run `python3 -m unittest discover -v`. Record the starter result and reproduce one failure before editing. Preserve the supplied tests and input data.
4. Fix all three assigned workflows. Build one original feature using HTML/CSS and Python. Add your own regression tests for the fixes and the feature, including normal and boundary cases.
5. Complete `approach.md`, `challenges.md`, `optimizations.md` and `ai-usage.md` **in the root of your fork**, beside `app.py`. Use the existing root templates. Do not create a separate `submissions/YOUR_HANDLE/` documentation copy. Record decisions, unsuccessful attempts or checks, measured improvements and any AI assistance according to the evaluator's policy.
6. Commit focused changes, push with `git push -u origin HEAD`, and open one pull request from your fork branch to **`Zenith-Opensource/ledgermatch:main`**. Reference the assigned issues and include launch/test commands, before-and-after test counts, sample inputs, screenshots or observed results, and steps to reproduce your original feature. Respond to review on the same branch.
7. Demonstrate the required workflows and your original feature **in the running browser app**. Show a normal case and a boundary case, explain a design choice, and trace the visible result to Python. A CLI-only demonstration does not satisfy the browser-app requirement. Deployment is optional; a local browser demo is sufficient.

## Assessment

| Category | Marks | Evidence |
|---|---:|---|
| Codebase understanding | 15 | Trace an input from the browser through Python to the rendered result. |
| Problem solving | 25 | Correct the assigned issues, explain your reasoning and edge cases, and build a useful original feature. |
| Working prototype | 25 | Reproduce the setup, demonstrate the required workflows and show the original browser feature. |
| Code quality | 15 | Readable, maintainable code and focused Git changes. |
| Testing | 10 | Original regression coverage, boundary cases and reproducible test evidence. |
| Communication | 10 | A clear browser demo, technical viva and complete documentation. |
| **Total** | **100** | |

Code-only submissions are incomplete. Include the root documentation and evidence needed for a mentor to reproduce your work.
