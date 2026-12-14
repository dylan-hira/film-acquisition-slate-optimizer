# FilmSlate application integration — December 14, 2026

This records the original integration commit. Later Docker/Render preparation,
costs, and its separate verification boundary are documented in `../app/DEPLOY.md`.

## Repository and preservation

The existing repository is `dylan-hira/film-acquisition-slate-optimizer`.
The supplied working `filmslate` folder was not a Git checkout. A separate existing
OneDrive checkout was found clean on `main`, tracking `origin/main` at `7e01787`
(`Add files via upload`), with the requested GitHub URL as `origin`.

An independent local clone was created from that checkout, using `--no-hardlinks`,
under the selected workspace. Its `origin` was set to the same GitHub repository,
and integration work uses `feature/filmslate-working-app`. Both the standalone
working app and the original OneDrive checkout remain unchanged. No repository
was created on GitHub. After normal Git Credential Manager authentication, an
authenticated fetch confirmed that GitHub's `origin/main` still matches the
baseline commit `7e017879c50ba638788f4122a05c0853b39eadc3`.

## Comparison and placement

The existing `app/` folder contained only a one-line README placeholder,
`Dashboard code will go here`. It contained no app code, models, or inference
assets to reconcile. The latest working app was compared against that folder
before copying. Its code, saved estimators, inference datasets, revenue scoring
package, theme, launchers, tests, and documentation now live together under `app/`.

The existing root `data/`, `scripts/`, `notebooks/`, `src/`, and existing documentation
are preserved. In particular, the team's database preparation script and its
incoming/database-ready datasets were not replaced by inference assets.
Keeping bundled inference data in `app/data/` preserves the working backend's
relative paths without changing model or optimizer behavior.

## Changes

- `app/app.py`, `backend.py`, `feature_pipeline.py`, `prepare_worker.py`,
  `score_worker.py`, and `optimizer_core.py`: existing working application and
  prediction/optimization logic, copied without algorithm changes.
- `app/brief_parser.py`, `.streamlit/config.toml`, and tests: reviewed offline
  acquisition brief, runtime controls, recommendation cards, and comparison UX.
- `app/models/`, `app/data/`, `app/revenue/`: exact supplied inference assets and
  revenue package. All 31 asset/package files were hash-compared to the working
  source with no differences before testing. The optimizer also matches byte for
  byte. Model-file hashes are included in the Cannes validation evidence.
- `app/launch.py`, `setup.py`, requirements, and Windows batch launcher: existing
  isolated setup. The batch launcher additionally reuses a compatible `app/.venv`
  when there is no project-local `.python` installation.
- `app/validate_local.py`: health-check URL can be set with
  `FILMSLATE_TEST_BASE_URL`, so the integrated server is checked on port 8502
  instead of accidentally checking the original app on port 8501.
- Root/application READMEs and `app/DEPLOY.md`: repository-relative setup and
  honest Docker-readiness instructions. Prior standalone validation records are
  retained as historical checks, not evidence of this integration run.
- Root and app `.gitignore`: exclude Python installations/environments, caches,
  validation exports, temporary uploads, logs, and secrets while intentionally
  tracking the owner-authorized inference bundle.
- `.gitattributes`: preserve exact asset bytes without automatic line-ending
  conversion. Existing team data rules are not changed.

The application payload initially comprises 54 files and about 56.5 MiB. Its
largest file is `app/data/film_features_v2.csv` (25.6 MiB); no application file
exceeds 50 MiB. Required assets are not replaced by Git LFS pointer files.

## Validation

Fresh Python 3.13.17 UI and isolated model targets were installed in the integrated
checkout, and its launcher started a separate server at http://127.0.0.1:8502.
The original standalone app remained on port 8501.

- **Cannes 2022:** all 21 rows retained, 20 fully scored, 18 stored feature rows and
  2 rebuilt rows. Nostalgia remains unscored with missing required metadata.
- **Text recovery:** all 15,170 rows pass at `atol=1e-8`; maximum absolute difference
  `4.359013150434521e-14`.
- **Revenue parity:** 1,314 saved test rows and 178 features pass at `atol=1e-9`;
  maximum absolute log difference `3.552713678800501e-15`.
- **Default optimization:** Triangle of Sadness, Stars at Noon, and Forever Young;
  assumed upper acquisition cost $9,729,316.80 under the $10M budget. The objective
  matches exhaustive enumeration of 805 feasible triples. An infeasible budget
  is rejected. These prices remain hypothetical assumptions in 2025 USD.
- **Preservation:** all three model hashes are unchanged before/after scoring,
  the optimizer matches the working source, the standalone app's 54 source/asset
  files retain their original hashes, and the OneDrive checkout stays clean on main.
- **UI/parser regressions:** all 11 unittest tests pass, including runtime bounds,
  brief review/application/manual override, conflicts, and scenario comparisons.
- **Actual browser:** Chromium desktop 1440×1050 and mobile 390×844 pass through
  WebSocket startup, real Cannes scoring, brief extraction/application, and three
  recommendation cards. No page JavaScript errors or mobile page overflow observed.
- **Routine checks:** UI `pip check`, compilation of all 16 Python files, and `ty`
  checking of `app.py` and `brief_parser.py` pass. Server health checks use 8502.

Portable evidence: [Cannes report](validation/filmslate-cannes-2022-windows.json),
[asset manifest](validation/filmslate-asset-manifest.json), and
[browser report](validation/filmslate-browser-windows.json). Generated prediction
exports, screenshots, caches, environments, and startup logs remain ignored.
These Windows scenario checks do not establish all upload paths, all constraints,
concurrent-user capacity, predictive accuracy, or Linux/Docker compatibility.

## Privacy and push status

The owner requested committing and pushing the full integration to a feature
branch in the existing repository. This does not authorize publishing bundled
data/models publicly. Authenticated GitHub repository metadata confirmed that the
repository is **private** and the signed-in account has push permission. The
normal Git Credential Manager device authorization completed before the remote
fetch. No credentials are copied, logged, or committed, and administrator
restrictions are not changed or bypassed. Work is confined to the feature branch;
no merge into main or deployment is part of this integration.

## Docker readiness

**Not yet Docker-verified.** The backend can run in a Python/subprocess container,
but the current integration contains no Dockerfile and Docker is unavailable on
this host's command path. A subsequent task must build a Linux image with the
two pinned inference dependency targets, required native libraries, writable
cache/temp storage, and the hosted Streamlit bind address/port, then repeat
parity and Cannes workflow checks inside that image. Resource sizing, concurrency,
and hosted authentication remain unverified. No cloud service or paid resource
has been created or deployed.

The models still have historical overlap and full-corpus text-feature leakage.
Current metadata and lifetime grosses are not verified acquisition-date snapshots.
Acquisition-price coefficients remain editable assumptions, not market prices.
