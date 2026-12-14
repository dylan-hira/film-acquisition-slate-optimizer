# FilmSlate: integrated prediction and optimization prototype

The UI is a Streamlit web app with a Python backend. It uses the supplied trained models, not mock predictions. It runs locally and on the free [Community Cloud deployment](https://appapppy-fwkwwtyfb79xx9jxnays8y.streamlit.app/).

## Start

The integrated application lives in this repository's `app/` folder. Install **Python 3.13** (tested; the launcher also accepts untested 3.12), open a terminal here, and run the command below with that interpreter. Python 3.14 is unsupported. Generated Python installations and environments are deliberately excluded from the repository.

```bash
python launch.py
```

On Windows, `Run_FilmSlate.bat` runs the same command. The first run needs internet access and several minutes to download the UI and two isolated model environments. The app opens at http://localhost:8501. Subsequent starts reuse the installations. Keep the folder intact. Do not upload private API keys; none are used.

From the repository root, first run `cd app`. On Windows with Python 3.13 registered in the Python launcher, `py -3.13 launch.py` selects the correct version explicitly. Once setup has completed, the batch file can reuse `app/.venv`. The bundled `app/data/`, `app/models/`, and `app/revenue/` are inference assets and are separate from the team's existing root `data/` pipeline. Both are preserved.

## Workflow

The interface follows three stages: **Choose and score a festival slate → Set your acquisition requirements → Review and compare recommended slates**. The written-brief interface has been removed. Manual requirements include minimum/maximum runtime together. Results lead with assumed acquisition spend, forecast box office, and gross-based forecast ROI. The latest five successful scenarios can be compared in the current session. See `UX_VALIDATION.md` for the current behavior and historical validation scope.

**Forecast ROI (gross basis)** = (total forecast box office − acquisition spend) / acquisition spend. It uses the acquisition spend saved with the scenario. It excludes revenue sharing and all other costs and is not net studio ROI. The optional return target shows a maximum hypothetical acquisition spend of forecast box office / (1 + target ROI); it does not change the optimizer's objective, enforce a return constraint, or guarantee a return. Saved scenarios and JSON downloads retain the submitted target and computed return.

The interface hides worker logs and raw settings displays. **Advanced customization**
groups additional film requirements and editable acquisition-price assumptions.
There is no budget price-basis selector: new recommendations always use the upper
acquisition estimate for budget checks, spend, and ROI. Set **Upper / base** to 1
to use base prices. The underlying optimizer and price calculations are unchanged.

1. Select an included festival/year/section, or upload a CSV/Excel slate.
2. Click **Generate film forecasts**.
3. The backend resolves IDs, attaches available metadata, prepares features, runs the saved revenue/awards/risk models, and returns statuses for every lineup row.
4. Review coverage, set studio requirements and priority weights, then select **Find optimal slate**.
5. Download the scored lineup, selected slate and scenario settings.

No Colab session, separately scored ZIP, or manual switching between model environments is required. Uploaded files are processed by the running app and are not sent to external metadata APIs. Raw inference intermediates use temporary directories; a verified text-transform cache is retained locally.

## Upload format

For films in the included metadata, `imdb_id` plus `title` is enough. `Movie ID` (TMDB ID) can also resolve an included film. CSV column aliases `IMDB ID`, `IMDb ID`, `Title`, `runtime_min`, `runtime`, `genres`, `original_language`, `overview`, and `tmdb_movie_id` are accepted.

For new films not in the included data, provide:

- `imdb_id`, `Title`
- `Release Date` (ISO date) **or** explicit `release_year`; festival year is never silently substituted
- `Runtime (mins)`, `Genres` (comma-space-separated)
- Preferably `Budget` (nominal USD), `Original Language` (e.g. `en`), `Overview`, `Keywords`, `Director`, `Top 5 Cast`, `Production Countries`, `Production Companies`, `Origin Country`, `Spoken Languages`, `omdb_rated`, `omdb_released`, `Collection`, `Tagline`, `Homepage`, `metacritic_score`

Unknown nonessential values use the original preprocessing/imputation behavior and can reduce forecast quality. A real film identifier and basic release/runtime/genre metadata are required for newly engineered rows. Missing production budgets may permit inference but prevent acquisition-price estimation and optimization. Dollar inputs should be USD; foreign-currency conversion is not provided. Uploaded raw fields override cached metadata and trigger rebuilding; ID-only historical matches reuse exact engineered rows.

The app does not automatically search TMDB/OMDb for an unknown film. That would require API integration and credentials. Films lacking IDs/metadata or with identity-review flags are retained with clear statuses, not invented or silently dropped. Exact film identity must be resolved first; no title-based fuzzy matching occurs.

## What changed from the previous notebook

- Recovered the TF-IDF vectorizer and 10-component SVD using the original Week 7 configuration and the exact supplied 15,170-row corpus.
- The reconstructed components match the stored features with max absolute difference about **2.32e-14** in the development check. Every runtime reconstruction must pass an `atol=1e-8` all-row check before being saved or used.
- Recovered 120 feature columns with all-row numerical/categorical parity against the supplied engineered dataset, including the final dataset's expanded major-studio flag. Company-name expansion was reconstructed from feature values and checked on all supplied rows; future unseen studio aliases may require maintenance.
- Frozen saved keyword/genre vocabularies are applied to new films. SVD inference uses `.transform()` on candidates; the uploaded slate never refits the text basis.
- Predictions use saved model weights unchanged, with scikit-learn 1.7.1 for awards/risk and 1.6.1 for revenue.
- Revenue package parity is checked against 1,314 saved test predictions on each scoring run. The historical adapter is feature-equivalent on checked original historical and later-film rows.
- Existing historical-model overlap labels are retained. The app supports earlier festival years as a demonstration.

## Validation and limits

Confirmed locally: text-transform recovery across all 15,170 rows; parity for 120 feature columns; row preservation and metadata assembly for Sundance 2021, Sundance 2025 and Cannes 2022; newly engineered metadata entering the optimizer; Python compilation. Earlier optimizer tests matched exhaustive enumeration and checked filters, required/excluded films and infeasible budgets.

The original development host could not install the pinned environments. On December 14, 2026, a local Windows Python 3.13.17 run installed both targets and exercised Cannes 2022 through Streamlit AppTest, the real model workers, and default optimization: 20/21 films fully scored, one retained with missing-metadata status. Text recovery and revenue saved-prediction parity passed; the optimum matched exhaustive enumeration. This is a scenario execution check, not predictive-performance validation or a real-browser/WebSocket check. See `LOCAL_VALIDATION.md`, `VALIDATION.json`, and `DEPLOY.md` for evidence, remaining limits, and private team setup.

Metadata preparation checks found:

| Slate | Lineup rows | Rows ready for preparation | Cached feature rows | Raw rows now preparable |
|---|---:|---:|---:|---:|
| Sundance 2021 | 39 | 39 | 10 | 29 |
| Sundance 2025 | 40 | 39 | 4 | 35 |
| Cannes 2022 | 21 | 20 | 18 | 2 |

These are metadata/feature preparation counts, not measured out-of-sample model performance. Unresolved IDs/metadata still need attention.

**Leakage remains:** exact recovery demonstrates that the original text components were fitted on the full supplied corpus, including later/test years. Reusing that basis preserves the saved model but does not repair its evaluation. A leakage-clean risk model would require separate retraining/evaluation with training-only text fitting. Current metadata and lifetime historical grosses also are not verified acquisition-date snapshots. Earlier-year results may overlap model training/calibration. This is a retrospective prototype, not a validated historical acquisition strategy. The saved risk model's evaluated metrics differed slightly from the notebook; that discrepancy remains documented.

Production-budget estimates may be used when a reported budget is missing; these rows are flagged. The original CPI map uses release year as the adjustment-year proxy and expresses amounts in 2025 USD, holding the 2025 factor for future years as in the supplied preprocessing. This approximation and estimated budgets add uncertainty.

Acquisition fees are an editable scenario: base = 20% of production budget + 5% of forecast worldwide box office; lower/upper = 60%/150% of base. These are project assumptions, not observed market rates, confidence intervals, or recommended bids. Comparable hypothetical worldwide/all-media rights are assumed. Marketing, distribution costs, rights availability, actual asking prices, exclusivity and term are not modeled. Preference utility is maximized, not profit. Mean individual underperformance probability is not portfolio loss probability.

## Files

- `app.py`: web interface
- `backend.py`: row matching, preparation and scoring orchestration
- `feature_pipeline.py`: raw metadata features and verified text-transform recovery
- `prepare_worker.py`: isolated preprocessing worker
- `score_worker.py`: saved model inference and historical demonstration adapter
- `optimizer_core.py`: exact binary optimization with constraint verification
- `models/`, `data/`, `revenue/`: supplied fitted assets and reference data
- `setup.py`, `launch.py`: isolated dependency setup and startup

## Moving to a hosted app

This folder is a suitable starting project for Codex or a repository. Hosting needs persistent model/data storage, dependency installation, resource/time limits and an authenticated upload policy. Deployment has not been performed by this prototype. Do not expose this local demo directly to the public internet without that work.
