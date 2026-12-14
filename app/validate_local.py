"""Exercise Cannes 2022 through the real Streamlit controls and model workers.

Run with .venv/Scripts/python.exe validate_local.py after setup (Windows).
Results contain bundled film data; keep validation_runs private.
"""
from datetime import datetime, timezone
from hashlib import sha256
from itertools import combinations
import json
import ast
from pathlib import Path
import sys
import os
from urllib.request import urlopen

import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest
import optimizer_core as opt

ROOT = Path(__file__).resolve().parent


def model_hashes():
    paths = list((ROOT / 'models').glob('*.joblib'))
    paths += list((ROOT / 'revenue').rglob('*.joblib'))
    return {str(p.relative_to(ROOT)): sha256(p.read_bytes()).hexdigest() for p in paths}


def clean_ui(app):
    assert not list(app.exception), [e.message for e in app.exception]
    assert not list(app.error), [e.value for e in app.error]


def main():
    output = ROOT / 'validation_runs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    output.mkdir(parents=True)
    before = model_hashes()
    report = {'started_utc': datetime.now(timezone.utc).isoformat(),
              'python': sys.version, 'scope': 'Local Windows AppTest; real workers; Cannes 2022, all sections',
              'status': 'FAIL', 'model_sha256_before': before}
    try:
        app = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=900).run()
        clean_ui(app)
        next(s for s in app.selectbox if s.label == 'Festival').select('Cannes').run()
        next(s for s in app.selectbox if s.label == 'Festival year').select(2022).run()
        clean_ui(app)
        next(b for b in app.button if b.label == 'Prepare features & run all three models').click().run()
        clean_ui(app)
        _, scored, logs = app.session_state['scored']
        scored.to_csv(output / 'predictions.csv', index=False)
        (output / 'worker_logs.json').write_text(json.dumps(logs, indent=2), encoding='utf-8')
        report['text_basis_recovery'] = json.loads(logs['preparation'])
        verification_line = next(line for line in logs['revenue'].splitlines() if line.startswith('Revenue verification: '))
        report['revenue_saved_prediction_parity'] = ast.literal_eval(verification_line.split(': ', 1)[1])
        assert len(scored) == 21
        assert not scored.filter(regex='_status$').astype(str).apply(lambda c: c.str.contains('scoring_error')).any().any()
        complete = scored.loc[scored.all_three_scored]
        assert len(complete) == 20, f'Unexpected coverage: {len(complete)}'
        assert complete.win_probability.le(complete.nomination_probability + 1e-12).all()
        report['lineup_rows'] = len(scored)
        report['fully_scored'] = len(complete)
        report['status_counts'] = {c: scored[c].value_counts().to_dict() for c in
                                   ['preparation_status', 'feature_preparation', 'awards_status', 'risk_status', 'revenue_status']}
        report['unscored'] = scored.loc[~scored.all_three_scored, ['title', 'imdb_id', 'preparation_status']].to_dict('records')
        next(b for b in app.button if b.label == 'Find optimal slate').click().run()
        clean_ui(app)
        _, selected, summary, cfg, prices = app.session_state['optimization']
        selected.to_csv(output / 'selected.csv', index=False)
        (output / 'scenario.json').write_text(json.dumps({'constraints': cfg, 'prices': prices, 'summary': summary}, indent=2, default=str), encoding='utf-8')
        assert len(selected) == 3 and summary['solver_status'] == 'optimal'
        assert summary['high_spend'] <= cfg['budget']
        # Independently enumerate the default 3-film scenario to check the MILP objective.
        pool, excluded = opt.prepare(scored, pd.read_csv(ROOT / 'data/film_features_v2.csv', low_memory=False))
        priced = opt.price(pool, prices['a'], prices['b'], prices['low'], prices['high'])
        candidates = priced.loc[pd.to_numeric(priced.runtime, errors='coerce').between(cfg['runtime_min'], cfg['runtime_max'])]
        best = -np.inf
        feasible = 0
        for ids in combinations(candidates.index, 3):
            slate = candidates.loc[list(ids)]
            if np.ceil(slate.acquisition_high_2025_usd * 100 - 1e-8).sum() > np.floor(cfg['budget'] * 100):
                continue
            objective = ((slate.box_office_score + slate.nomination_score + slate.lower_risk_score) / 3).sum()
            best = max(best, objective)
            feasible += 1
        assert np.isclose(summary['selection_score'], best, rtol=0, atol=1e-9)
        try:
            opt.solve(priced, {**cfg, 'budget': .01})
        except ValueError:
            report['infeasible_budget_rejected'] = True
        else:
            raise AssertionError('An infeasible budget was accepted')
        report['optimization'] = {'eligible': len(pool), 'excluded': len(excluded), 'summary': summary,
                                  'titles': selected.title.tolist(), 'exhaustive_feasible_slates': feasible,
                                  'exhaustive_best_objective': best}
        # Check the separate running server, without treating HTTP as a WebSocket test.
        base_url = os.environ.get('FILMSLATE_TEST_BASE_URL', 'http://127.0.0.1:8501').rstrip('/')
        with urlopen(base_url + '/_stcore/health', timeout=10) as response:
            report['http_health'] = {'base_url': base_url, 'status': response.status, 'body': response.read().decode()}
        report['status'] = 'PASS'
    except Exception as exc:
        report['error'] = repr(exc)
        raise
    finally:
        report['model_sha256_after'] = model_hashes()
        report['model_weights_unchanged'] = before == report['model_sha256_after']
        if not report['model_weights_unchanged']:
            report['status'] = 'FAIL'
        report['finished_utc'] = datetime.now(timezone.utc).isoformat()
        (output / 'report.json').write_text(json.dumps(report, indent=2, default=str), encoding='utf-8')
        print(json.dumps(report, indent=2, default=str), flush=True)
        print('Evidence:', output, flush=True)
    assert report['status'] == 'PASS'


if __name__ == '__main__':
    main()
