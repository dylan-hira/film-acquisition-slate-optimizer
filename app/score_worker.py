import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import json, warnings
import numpy as np
import pandas as pd
import joblib, sklearn
mode, input_path, output_path, awards_path, risk_path, package = sys.argv[2:]
x = pd.read_csv(input_path, low_memory=False, dtype={'_feature_key':'string'})
out = x[['_feature_key']].copy()
years = pd.to_numeric(x['release_year'], errors='coerce')
festival_years = pd.to_numeric(x['festival_year_for_demo'], errors='coerce')

def assign(category, eligible, columns, predict):
    status = category + '_status'
    out[status] = 'outside_saved_model_time_scope'
    for name in columns:
        out[name] = np.nan
    if not eligible.any():
        return
    try:
        vals = np.asarray(predict(x.loc[eligible].copy()), dtype=float)
        if vals.ndim == 1:
            vals = vals.reshape(-1, 1)
        if vals.shape != (int(eligible.sum()), len(columns)) or not np.isfinite(vals).all():
            raise ValueError('Invalid prediction shape or nonfinite results.')
        if category != 'revenue' and ((vals < 0).any() or (vals > 1).any()):
            raise ValueError('Invalid probabilities.')
        for i, name in enumerate(columns):
            out.loc[eligible, name] = vals[:, i]
        out.loc[eligible, status] = 'scored_retrospective_demo'
    except Exception as exc:
        out.loc[eligible, status] = 'scoring_error: ' + str(exc)[:250]
        print(category, type(exc).__name__, str(exc), flush=True)

if mode == 'awards_risk':
    assert sklearn.__version__ == '1.7.1', sklearn.__version__
    a = joblib.load(awards_path)
    r = joblib.load(risk_path)
    common = a['common_languages']
    x['language_grouped'] = x['Original Language'].where(x['Original Language'].isin(common), 'Other')
    x['mpaa_grouped'] = x['mpaa'].replace({'NC-17':'Unrated/Other','Missing':'Unknown'}).fillna('Unknown')
    x['log_budget_model'] = np.log1p(pd.to_numeric(x['Budget_real'], errors='coerce'))
    award_features = list(a['nomination_model'].feature_names_in_)
    def awards_predict(frame):
        X = frame[award_features]
        raw = a['nomination_model'].predict_proba(X)[:, 1]
        nomination = a['nomination_calibrator'].predict_proba(raw.reshape(-1, 1))[:, 1]
        wins = nomination * a['conditional_win_model'].predict_proba(X)[:, 1]
        if (wins > nomination + 1e-12).any():
            raise ValueError('Win probability exceeds nomination probability.')
        return np.column_stack([nomination, wins])
    eligible = years.notna()
    # User-authorized historical demonstration: retain training/calibration exposure labels.
    assign('awards', eligible, ['nomination_probability','win_probability'], awards_predict)
    def risk_predict(frame):
        return r['calibrator'].predict(r['model'].predict_proba(frame[r['features']])[:, 1])
    svd_cols = [f'overview_svd{i}' for i in range(10)]
    svd_ready = (x[svd_cols].notna().any(axis=1) if set(svd_cols).issubset(x.columns)
                 else pd.Series(False, index=x.index))
    assign('risk', eligible & svd_ready, ['underperformance_probability'], risk_predict)
    out.loc[eligible & ~svd_ready, 'risk_status'] = 'needs_original_synopsis_features'
    for category in ['awards', 'risk']:
        scored = out[category + '_status'].eq('scored_retrospective_demo')
        out.loc[scored & (years.le(2017) | festival_years.le(2017)), category + '_status'] = 'scored_historical_training_period'
        calibrated = scored & (years.between(2018, 2021) | festival_years.between(2018, 2021))
        calibrated &= ~out[category + '_status'].eq('scored_historical_training_period')
        out.loc[calibrated, category + '_status'] = 'scored_historical_calibration_period'
else:
    assert sklearn.__version__ == '1.6.1', sklearn.__version__
    package = Path(package)
    sys.path.insert(0, str(package.parent))
    from revenue_scoring_package_v2 import RevenuePredictor
    predictor = RevenuePredictor.from_package(package)
    # Always establish prediction parity before scoring a slate.
    verification = predictor.verify_saved_predictions()
    Path(output_path).with_suffix('.verification.json').write_text(json.dumps(verification, indent=2))
    print('Revenue verification:', verification, flush=True)
    cutoff = int(predictor.metadata['development_end'])
    ids = pd.to_numeric(x['Movie ID'], errors='coerce').astype('Int64').astype('string')
    not_reference = ~ids.isin(predictor.reference_ids)
    eligible = years.notna()
    def revenue_predict(frame):
        from revenue_scoring_package_v2.features import engineer
        # Explicit historical demo adapter; saved package and weights stay unchanged.
        # Candidate outcomes never enter features. Histories use earlier years.
        required = ['Movie ID','Title','release_year','Budget_real','runtime_min',
                    'Director','Top 5 Cast','Original Language','Genres','Keywords',
                    'Production Countries','Collection']
        c = frame[required].copy().reset_index(drop=True)
        c['Movie ID'] = ['__historical_demo_' + str(i) for i in range(len(c))]
        c['model_year'] = pd.to_numeric(c['release_year'], errors='coerce')
        if c['model_year'].mod(1).ne(0).any():
            raise ValueError('Release years must be integers.')
        c['Budget_real'] = pd.to_numeric(c['Budget_real'], errors='coerce')
        c['model_runtime'] = pd.to_numeric(c['runtime_min'], errors='coerce').where(lambda v: v.gt(0))
        c['metacritic_score'] = pd.to_numeric(frame.get('metacritic_score', pd.Series(np.nan, index=frame.index)), errors='coerce').to_numpy()
        c['target_log_revenue'] = np.nan
        c['_is_candidate'] = True
        combined = pd.concat([predictor.builder.reference, c], ignore_index=True, sort=False)
        built, numeric, categorical = engineer(combined, predictor.builder.countries, cutoff)
        if numeric + categorical != predictor.feature_columns:
            raise ValueError('Historical demo feature schema mismatch.')
        X = built.loc[built['_is_candidate'], predictor.feature_columns].reset_index(drop=True)
        p = np.asarray(predictor.model.predict(X), dtype=float)
        if not np.isfinite(p).all() or (p > 700).any():
            raise ValueError('Invalid revenue predictions.')
        return np.maximum(0, np.expm1(p))
    assign('revenue', eligible, ['predicted_box_office_2025_usd'], revenue_predict)
    scored = out['revenue_status'].eq('scored_retrospective_demo')
    out.loc[scored & (years.le(cutoff) | festival_years.le(cutoff)), 'revenue_status'] = 'scored_historical_training_period'
    out.loc[scored & ~not_reference, 'revenue_status'] = 'scored_historical_training_reference'
out.to_csv(output_path, index=False)
print('Wrote', len(out), 'unique-film rows; sklearn', sklearn.__version__, flush=True)
