# Review task A01 — independent OER calculation and code audit

**Assignee:** the independent reviewing agent (e.g. Antigravity).  
**Scope:** public synthetic test only. Do not upload real datasets, personal information, credentials or local system information. Do not change repo visibility, install software, or modify code without the human owner's approval.

## Instructions

1. Read the README and sample.csv first, before the code and regression tests.
2. Independently calculate the two adjacent rows bracketing the target `j = 10 mA cm^-2` at area 0.2 cm², synthetic reference-to-SHE offset +0.2 V, pH 1, nominal 25 °C, Ru 10 Ω, correction fraction 0.5, OER equilibrium 1.23 V. Report the input interpolated potential, RHE potential before additional iR, iR drop, corrected RHE potential and overpotential in mV. Show arithmetic and units. **Do not copy the expected result from the test file; if you have already seen it, disclose that.**
3. Review oer.py and test_oer.py for physical assumptions, current sign and units, double compensation, multiple/absent crossing, error handling and non-destructive outputs. Identify at least one untested edge case or improvement if you find one.
4. If a working Python interpreter is already available, run the tests in an isolated temporary checkout; if unavailable, report that and conduct a static review. No installation needed.
5. Post your findings as a comment on the linked review issue in this repository, not just in chat. If you cannot post because of permissions, give the human owner a copyable report. No code edits, commits or merges yet.

## Required review format

- Independent arithmetic and assumptions
- Verdict: PASS / PASS WITH ISSUES / FAIL
- Findings by severity with file/line or function references
- Tests run and observed results (or not run and why)
- Suggested next changes
- Reviewer name, and whether the expected values were seen before the independent calculation

The implementing agent will read the issue, respond and revise if warranted. The human owner approves any further action.
