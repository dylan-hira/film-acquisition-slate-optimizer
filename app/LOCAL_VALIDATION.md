# Local validation, December 14, 2026

This is the initial local-run report. The subsequent runtime/UX and offline-brief
update, including actual desktop/mobile Chromium and WebSocket checks, is recorded
in `UX_VALIDATION.md` and the `ux_and_brief_2026_12_14` entry in `VALIDATION.json`.

The existing application was continued. Its three saved model artifacts and
`optimizer_core.py` were preserved. `DEPLOY.md` was missing from the supplied
folder. No Git repository or cloud service was created.

## Architecture and environment

`app.py` provides the Streamlit interface. `backend.py` joins slate rows to bundled
metadata by identifiers, then calls `prepare_worker.py` and two `score_worker.py`
processes. `feature_pipeline.py` recovers and verifies the original text basis and
builds raw metadata features. The revenue package loads the saved CatBoost /
histogram boosting blend. `optimizer_core.py` uses SciPy MILP to choose a slate
subject to budget and preference constraints and checks the returned solution.

The machine originally had only Python 3.14 on the Python launcher path. The app
accepts 3.12/3.13; a project-local Python 3.13.17 was installed and tested. The UI
uses pandas 2.2.3, NumPy 2.2.6, SciPy 1.15.3, openpyxl 3.1.5, and Streamlit 1.68.0.
Both model targets installed successfully with their original direct pins.
The actual scoring logs confirm scikit-learn 1.7.1 for awards/risk and 1.6.1 for
revenue. UI `pip check` reported no broken requirements.

Startup changes: the Windows batch file now prefers the local compatible Python;
Streamlit is pinned to the tested version; deprecated dataframe sizing arguments
were updated. No model weights, preprocessing formulas, or optimizer algorithm
were changed. `.gitignore` protects local environments, secrets, validation exports,
and bundled private assets from accidental commits.

## Measured results

- Streamlit starts on http://127.0.0.1:8501; health endpoint returns HTTP 200 / `ok`.
- Automated Streamlit AppTest executes the actual Cannes 2022 controls, preparation,
  all model workers, and the optimization form without displayed errors.
- All 21 lineup rows are preserved. Twenty receive revenue, Oscar nomination/win,
  and underperformance predictions: 18 use stored features and 2 are rebuilt.
- Nostalgia (`tt14034614`) is retained with `needs_release_runtime_or_genres` and
  no invented prediction. Required metadata is unavailable through its bundled match.
- Text-basis recovery checks all 15,170 rows: max absolute difference
  `4.359013150434521e-14`, below the `1e-8` threshold.
- Revenue predictions match all 1,314 saved test rows and 178 features: max absolute
  log difference `3.552713678800501e-15`, below `1e-9`.
- Twenty candidates reach the optimizer. With the UI defaults (three films, $10M,
  upper-price basis, equal priorities), the optimum selects Triangle of Sadness,
  Stars at Noon, and Forever Young. Base scenario cost: $6,486,211.20; upper cost:
  $9,729,316.80. These are hypothetical acquisition-price assumptions in 2025 USD.
- Enumeration of all feasible default triples finds 805 feasible slates and the
  same best objective, `1.4819579494043964`. An infeasible budget is rejected.
- SHA-256 comparisons before/after confirm all three model files are unchanged.

Run again from this folder after setup:

```powershell
.\.venv\Scripts\python.exe validate_local.py
```

Keep the local server running for the health check. Timestamped evidence under
`validation_runs/` includes `report.json`, worker logs, prediction rows, selected
films, and scenario settings. These exports are private and ignored by Git.

## Scope and unresolved issues

This proves execution and numerical reproduction for this scenario, not model
accuracy. All twenty Cannes revenue scores carry historical training-period or
training-reference labels (11 and 9 respectively). The recovered text basis still
contains full-corpus leakage. Current metadata and lifetime gross histories are
not verified acquisition-date snapshots. The previously documented risk-metric
discrepancy is unresolved. Acquisition-price coefficients are project assumptions,
not validated market prices.

The earlier 120-column feature-parity claim remains an inherited development
result; that full check was not independently rerun here. This run freshly checked
the text basis and revenue saved-prediction parity. Real browser rendering and
WebSockets were not automated; HTTP health and AppTest are narrower checks.
Other festivals, arbitrary uploads, all constraint combinations, simultaneous
users, and hosted/Linux behavior remain unverified. Authentication is absent.
