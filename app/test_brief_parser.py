import unittest
from brief_parser import parse_brief


def parse(text):
    return parse_brief(text, ['Drama', 'Comedy', 'Horror'], ['en', 'fr'],
                       {'tt1': 'Triangle of Sadness'}, 20)


class BriefParserTests(unittest.TestCase):
    def test_explicit_brief(self):
        result = parse('3 films; budget $10M; runtime 90–120 minutes; no Horror; prioritize awards')
        self.assertFalse(result['errors'])
        self.assertFalse(result['unresolved'])
        self.assertEqual(result['settings'], {'film_count': 3, 'budget_m': 10., 'runtime_min': 90,
                         'runtime_max': 120, 'exclude_genres': ['Horror'], 'awards_priority': 5})
        self.assertEqual(parse('We would like three films')['settings'], {'film_count': 3})

    def test_currency_and_decimal_units(self):
        for text, amount in [('budget USD 2.5 million', 2.5), ('$500,000 budget', .5), ('budget $500k', .5)]:
            with self.subTest(text=text):
                self.assertEqual(parse(text)['settings']['budget_m'], amount)
        self.assertTrue(parse('budget EUR 10 million')['unresolved'])

    def test_runtime_strict_and_inclusive(self):
        for text, expected in [('under 120 minutes', {'runtime_max': 119}),
                               ('over 90 minutes', {'runtime_min': 91}),
                               ('at most 120 minutes', {'runtime_max': 120}),
                               ('at least 90 minutes', {'runtime_min': 90})]:
            with self.subTest(text=text):
                self.assertEqual(parse(text)['settings'], expected)
        self.assertTrue(parse('runtime 120-90 minutes')['errors'])
        self.assertTrue(parse('at least 150 minutes; at most 100 minutes')['errors'])

    def test_negation_soft_constraints_and_ambiguity_are_unresolved(self):
        for text in ['not 3 films', 'prefer Drama', 'low risk', 'family-friendly', 'only Drama and Comedy',
                     'minimum revenue $20M', 'must include Drama', 'at least 3 films',
                     'only French unless the film is a comedy', 'no Horror and no violence']:
            with self.subTest(text=text):
                result = parse(text)
                self.assertFalse(result['settings'])
                self.assertTrue(result['unresolved'])

    def test_no_substring_guessing_and_preserves_unrecognized_requests(self):
        result = parse('3 films; no Horror; prefer uplifting stories')
        self.assertEqual(len(result['unresolved']), 1)
        self.assertEqual(result['unresolved'][0]['request'], 'prefer uplifting stories')
        self.assertEqual(set(result['settings']), {'film_count', 'exclude_genres'})

    def test_conflict_never_last_wins(self):
        result = parse('3 films; 4 films')
        self.assertNotIn('film_count', result['settings'])
        self.assertTrue(result['errors'])

    def test_allowed_vocabularies_and_exact_titles(self):
        self.assertEqual(parse('only Drama or Comedy')['settings']['genres'], ['Drama', 'Comedy'])
        self.assertEqual(parse('only French')['settings']['languages'], ['fr'])
        self.assertTrue(parse('only Japanese')['unresolved'])
        self.assertEqual(parse('must include "Triangle of Sadness"')['settings']['include_ids'], ['tt1'])
        self.assertTrue(parse('must include "Triangle"')['unresolved'])
        self.assertTrue(parse('must include "Triangle of Sadness"; exclude "Triangle of Sadness"')['errors'])

    def test_invalid_count_and_empty_input(self):
        self.assertFalse(parse('')['settings'])
        self.assertTrue(parse('0 films')['unresolved'])
        self.assertTrue(parse('30 films')['unresolved'])


if __name__ == '__main__':
    unittest.main()
