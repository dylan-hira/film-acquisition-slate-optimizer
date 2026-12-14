"""UI regressions reuse recorded real Cannes predictions; no fabricated forecasts."""
import hashlib
import json
from pathlib import Path
import unittest

import pandas as pd
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent


def scored_app():
    reports = sorted((ROOT / 'validation_runs').glob('*/report.json'), reverse=True)
    evidence = next(p.parent for p in reports if json.loads(p.read_text())['status'] == 'PASS'
                    and (p.parent / 'predictions.csv').exists() and (p.parent / 'worker_logs.json').exists())
    lineup = pd.read_excel(ROOT / 'data/festival_lineups.xlsx', sheet_name='films')
    lineup = lineup.loc[lineup.festival.eq('Cannes') & lineup.year.eq(2022)].reset_index(drop=True)
    key = hashlib.sha256(lineup.to_csv(index=False).encode() + b'Cannes|2022').hexdigest()
    app = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=30).run()
    app.selectbox(key='festival').select('Cannes').run()
    app.session_state['scored'] = (key, pd.read_csv(evidence / 'predictions.csv'), json.loads((evidence / 'worker_logs.json').read_text()))
    app.run()
    assert not app.exception, [e.message for e in app.exception]
    return app


class RuntimeUXTests(unittest.TestCase):
    def test_manual_controls_and_automatic_gross_roi(self):
        app = scored_app()
        self.assertEqual(len(app.text_area), 0)
        app.button(key='optimize').click().run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        snapshot=app.session_state['scenarios'][-1]
        summary=snapshot['summary']
        expected=100*(summary['total_box_office_forecast']/summary['budget_used']-1)
        self.assertEqual(app.metric[5].label, 'Forecast ROI (gross basis)')
        self.assertEqual(app.metric[5].value, f'{expected:+.1f}%')
        self.assertEqual(set(snapshot['selected'].title),
                         {'Triangle of Sadness', 'Stars at Noon', 'Forever Young'})

    def test_target_comparison_and_saved_scenarios(self):
        app = scored_app()
        app.number_input(key='target_return').set_value(25.)
        app.button(key='optimize').click().run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        self.assertTrue(any('To target a **25% gross-based return**' in m.value for m in app.markdown))
        original=app.session_state['scenarios'][-1]
        self.assertEqual(original['financial'],dict(target_percent=25.))
        app.number_input(key='target_return').set_value(50.)
        app.button(key='optimize').click().run()
        history=app.session_state['scenarios']
        self.assertEqual(history[0]['financial']['target_percent'],25.)
        self.assertEqual(history[1]['financial']['target_percent'],50.)
        self.assertEqual(list(history[0]['selected'].imdb_id),list(history[1]['selected'].imdb_id))
        app.selectbox(key='review_scenario').select(original['id']).run()
        self.assertTrue(any('To target a **25% gross-based return**' in m.value for m in app.markdown))

    def test_runtime_bounds_and_snapshot_comparison(self):
        app = scored_app()
        # Both bounds are outside every expander, in the primary requirements form.
        for expander in app.expander:
            self.assertFalse(any(w.key in ['runtime_min', 'runtime_max'] for w in expander.number_input))
        app.number_input(key='runtime_min').set_value(90)
        app.number_input(key='runtime_max').set_value(120)
        app.button(key='optimize').click().run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error, [e.value for e in app.error])
        first = app.session_state['scenarios'][0]
        self.assertTrue(first['selected'].runtime.between(90, 120).all())
        # Equal bounds must include a film exactly on that runtime.
        boundary = int(first['selected'].runtime.iloc[0])
        app.number_input(key='runtime_min').set_value(boundary)
        app.number_input(key='runtime_max').set_value(boundary)
        app.number_input(key='film_count').set_value(1)
        app.button(key='optimize').click().run()
        self.assertFalse(app.error, [e.value for e in app.error])
        history = app.session_state['scenarios']
        self.assertEqual(len(history), 2)
        self.assertTrue(history[-1]['selected'].runtime.eq(boundary).all())
        self.assertEqual(history[0]['cfg']['runtime_min'], 90)
        self.assertEqual(history[0]['cfg']['runtime_max'], 120)
        app.selectbox(key='review_scenario').select(history[0]['id']).run()
        self.assertEqual(app.selectbox(key='review_scenario').value, history[0]['id'])
        # A rejected brief must preserve successful scenario history.
        app.number_input(key='runtime_min').set_value(150)
        app.number_input(key='runtime_max').set_value(100)
        app.button(key='optimize').click().run()
        self.assertFalse(app.exception)
        self.assertTrue(any('Runtime minimum exceeds maximum' in e.value for e in app.error))
        self.assertEqual(len(app.session_state['scenarios']), 2)
        app.number_input(key='runtime_min').set_value(90)
        app.number_input(key='runtime_max').set_value(120)
        for _ in range(5):
            app.button(key='optimize').click().run()
        self.assertFalse(app.error)
        history = app.session_state['scenarios']
        self.assertEqual(len(history), 5)
        self.assertEqual([s['id'] for s in history], [3, 4, 5, 6, 7])


if __name__ == '__main__':
    unittest.main()
