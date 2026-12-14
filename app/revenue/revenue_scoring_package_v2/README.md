# Selected revenue model: Python scoring package

This package uses the exact model selected in your completed EDA notebook:
**75% CatBoost search 05 + 25% histogram boosting**, combining log predictions.
The fitted weights and original output files are unchanged. No training occurs here.

## Quick check in the existing Colab runtime

Upload `revenue_scoring_package_v2.zip` to the Files pane, then run:

```python
import zipfile
with zipfile.ZipFile('/content/revenue_scoring_package_v2.zip') as archive:
    archive.extractall('/content')

from revenue_scoring_package_v2 import RevenuePredictor
predictor = RevenuePredictor.from_package('/content/revenue_scoring_package_v2')
print(predictor.verify_saved_predictions())
```

Expected: `status: PASS`, `films_checked: 1314`, `features: 178`, and maximum log
difference at most 1e-9. A loaded `blend_support` module is accepted only if its
source matches the packaged version; use a fresh session if there is a conflict.

## In your application

Keep the extracted folder intact and place its parent on Python's import path:

```python
from revenue_scoring_package_v2 import RevenuePredictor
predictor = RevenuePredictor.from_package('revenue_scoring_package_v2')
scored = predictor.predict(enriched_festival_films)
```

Load the predictor once at startup and reuse it for batches. `build_features()`
exposes the numeric/categorical input table when troubleshooting.

Command-line alternatives:

```bash
python -m pip install -r revenue_scoring_package_v2/requirements-lock.txt
python revenue_scoring_package_v2/predict_revenue.py --verify
python revenue_scoring_package_v2/predict_revenue.py --input enriched_candidates.csv --output scored_candidates.csv
```

The training runtime used Python 3.13.18. Replicate the recorded dependencies for
prediction parity, especially CatBoost and scikit-learn. Only load your trusted bundle.

## Required candidate fields

One row per film with unique nonmissing `Movie ID`, plus `Title`, `release_year`,
`Budget_real`, `runtime_min`, `Director`, `Top 5 Cast`, `Original Language`, `Genres`,
`Keywords`, `Production Countries`, `Collection`. Unknown values may be blank where
appropriate, but the source columns must exist. `metacritic_score` is optional.

Lists use comma-separated strings. Language uses codes such as `en`. Production
budget must already be in 2025 USD; it is not acquisition price. `release_year`
must be known or explicitly assumed; festival year is never silently substituted.
Deduplicate repeated festival appearances before scoring. Revenue, awards and
Netflix-view outcomes supplied on candidate rows are ignored by the feature builder.

## Outputs

- `pred_log_revenue`: the selected blend's log(1 + revenue) prediction.
- `predicted_box_office_2025_usd`: direct expm1 conversion, floored at zero.
- `revenue_model`: selected-model name.
- `history_cutoff_year`: 2022.

## Model cutoff and scope

This is the **evaluated model trained through 2022**, with historical reference
frozen at 2022. It scores release years 2023 onward and rejects films already in
its training reference. No refit through 2024 is implied. Retrospective decisions
for 2022 or earlier require an earlier trained model. The 2023-2024 test results
belong to this model; a later deployment refit is a separate step.

Current Metacritic and collection metadata are timing proxies. Historical revenue
snapshots are lifetime values rather than verified acquisition-date observations.
Predicted gross is not a calibrated mean-dollar forecast, distributor receipts,
supplementary revenue, profit, or an acquisition valuation.

## Files

`predict_revenue.py` is the public scoring interface; `features.py` rebuilds the
same 178 features; `blend_support.py` supplies the class needed to load the blend.
`selected_model.joblib` holds both fitted estimators. `reference_films.csv` and
`experiment_metadata.json` provide the matching history and schema. Other CSVs
are original experiment outputs retained for review and reproduction.

The original notebook's `serialization_verification.json` reports PASS on all
1,314 test films with zero difference after reloading the fitted model. The new
wrapper's feature and input checks can run locally without CatBoost. Its complete
prediction-parity check must run in the supplied Colab environment because the
packaging host cannot install CatBoost. Run the quick check above before integration.
