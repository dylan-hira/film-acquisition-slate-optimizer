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
    def test_brief_review_apply_edit_and_optimize(self):
        app = scored_app()
        app.text_area(key='brief_text').set_value('3 films; budget $10M; runtime 90-120 minutes; prioritize awards').run()
        app.button(key='extract_brief').click().run()
        self.assertEqual(app.number_input(key='runtime_min').value, 0)
        self.assertEqual(app.slider(key='awards_priority').value, 3)
        self.assertEqual(len(app.session_state['scenarios']), 0)
        app.button(key='apply_brief').click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.number_input(key='runtime_min').value, 90)
        self.assertEqual(app.number_input(key='runtime_max').value, 120)
        self.assertEqual(app.slider(key='awards_priority').value, 5)
        self.assertEqual(len(app.session_state['scenarios']), 0)
        # The final manual edit, not the parser's proposal, must reach the solver.
        app.number_input(key='runtime_max').set_value(115)
        app.button(key='optimize').click().run()
        self.assertFalse(app.error, [e.value for e in app.error])
        self.assertEqual(app.session_state['scenarios'][-1]['cfg']['runtime_max'], 115)
        self.assertTrue(app.session_state['scenarios'][-1]['selected'].runtime.between(90, 115).all())

    def test_unresolved_acknowledgment_and_stale_draft(self):
        app = scored_app()
        app.text_area(key='brief_text').set_value('runtime 90-120 minutes; family-friendly').run()
        app.button(key='extract_brief').click().run()
        self.assertTrue(app.button(key='apply_brief').disabled)
        app.checkbox(key='brief_ack').check().run()
        self.assertFalse(app.button(key='apply_brief').disabled)
        app.text_area(key='brief_text').set_value('runtime 100-130 minutes').run()
        self.assertTrue(app.button(key='apply_brief').disabled)
        app.button(key='extract_brief').click().run()
        app.button(key='apply_brief').click().run()
        self.assertEqual(app.number_input(key='runtime_min').value, 100)
        app.text_area(key='brief_text').set_value('runtime 150-100 minutes').run()
        app.button(key='extract_brief').click().run()
        self.assertTrue(app.button(key='apply_brief').disabled)
        self.assertEqual(app.number_input(key='runtime_min').value, 100)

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
