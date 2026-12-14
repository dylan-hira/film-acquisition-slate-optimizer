"""Release gate using the unchanged models, feature pipeline, and optimizer.

Called during Docker build. No server, remote API, training, or invented rows.
It intentionally fails a build on numerical parity or Cannes workflow errors.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import time

import pandas as pd
import backend
import optimizer_core as opt

ROOT = Path(__file__).resolve().parent
MODEL_HASHES = {
    'models/awards_model.joblib': '2a561f89f7cb70dd5491f92969186fc68b387c3f95fd94baf45625fb8462c475',
    'models/risk_model.joblib': '80bc65b8e035dabc1bf9f295c35562e95ae63e5ea14f25ce171071f88b352fb8',
    'revenue/revenue_scoring_package_v2/selected_model.joblib': '865623ff4da1dc4f50d6bf551d0f196ae8037a830f86d171198bd9cc1061be1c',
}


def verify_models():
    actual = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in MODEL_HASHES}
    if actual != MODEL_HASHES:
        raise AssertionError('Saved model weights differ from the validated release.')
    return actual


def verify():
    start = time.monotonic()
    before = verify_models()
    lineup = pd.read_excel(ROOT / 'data/festival_lineups.xlsx', sheet_name='films')
    lineup = lineup.loc[lineup.festival.eq('Cannes') & lineup.year.eq(2022)].reset_index(drop=True)
    assert len(lineup) == 21
    scored, logs = backend.score(lineup, 'Cannes', 2022)
    assert len(scored) == 21 and int(scored.all_three_scored.sum()) == 20
    assert not scored.filter(regex='_status$').astype(str).apply(lambda c: c.str.contains('scoring_error')).any().any()
    text = json.loads(logs['preparation'])
    assert text['rows'] == 15170 and text['max_absolute_difference'] <= 1e-8
    line = next(s for s in logs['revenue'].splitlines() if s.startswith('Revenue verification: '))
    revenue = ast.literal_eval(line.split(': ', 1)[1])
    assert revenue['status'] == 'PASS' and revenue['films_checked'] == 1314 and revenue['features'] == 178
    assert revenue['max_absolute_log_difference'] <= 1e-9
    pool, excluded = opt.prepare(scored, pd.read_csv(ROOT / 'data/film_features_v2.csv', low_memory=False))
    cfg = dict(budget=10e6, min_films=3, max_films=3, cost_basis='high', priorities=[3, 3, 3],
               awards_metric='nomination', runtime_min=0, runtime_max=240, use_runtime=True)
    selected, summary = opt.solve(opt.price(pool), cfg)
    assert set(selected.title) == {'Triangle of Sadness', 'Stars at Noon', 'Forever Young'}
    assert summary['solver_status'] == 'optimal' and summary['high_spend'] <= cfg['budget']
    assert abs(summary['selection_score'] - 1.4819579494043964) <= 1e-9
    assert verify_models() == before
    return dict(status='PASS', scope='Cannes 2022 release gate; not a browser or accuracy test',
                elapsed_seconds=round(time.monotonic() - start, 2), lineup_rows=len(scored), fully_scored=20,
                eligible=len(pool), excluded=len(excluded), model_sha256=before,
                text_recovery=text, revenue_parity=revenue, titles=selected.title.tolist(),
                optimization=summary, constraints=cfg,
                limitations=['Historical overlap and full-corpus text leakage remain',
                             'Acquisition prices are project assumptions', 'No predictive-accuracy claim'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    report = verify()
    output = json.dumps(report, indent=2, default=str)
    if args.report:
        args.report.write_text(output + '\n', encoding='utf-8')
    print(output, flush=True)
