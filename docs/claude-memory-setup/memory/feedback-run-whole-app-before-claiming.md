---
name: feedback-run-whole-app-before-claiming
description: Never say a change works until the whole app and the tests have been executed
type: feedback
---

Run the complete app script and the test suite before reporting success.

**Why:** a redesign step deleted two helper functions (alert_row, empty_state) because only one tab had been
exercised; the user hit a NameError at runtime.

**How to apply:** after every edit to app.py run `uv run pytest`, scan for undefined names, and execute the whole
script with every tab switched on. Say clearly what could NOT be verified (real Streamlit rendering, fonts).
