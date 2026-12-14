"""Conservative offline brief translation. No API calls or optimizer changes.

Only whole, explicit clauses match. Every unmatched clause stays visible for review.
The returned patch contains widget settings, never executable code or predictions.
"""
import re
import math

LABELS = {
    'budget_m': 'Acquisition budget ($M)', 'film_count': 'Number of films',
    'runtime_min': 'Minimum runtime (minutes)', 'runtime_max': 'Maximum runtime (minutes)',
    'genres': 'Include any selected genre', 'exclude_genres': 'Excluded genres',
    'languages': 'Original languages', 'cost_basis': 'Budget price basis',
    'box_priority': 'Box-office priority', 'awards_priority': 'Awards priority',
    'risk_priority': 'Lower-risk priority', 'awards_metric': 'Awards measure',
    'include_ids': 'Must include films', 'exclude_ids': 'Excluded films',
}
PREFERENCES = {'box_priority', 'awards_priority', 'risk_priority', 'awards_metric'}
LANGUAGES = {'english': 'en', 'french': 'fr', 'spanish': 'es', 'german': 'de',
             'italian': 'it', 'japanese': 'ja', 'korean': 'ko', 'mandarin': 'zh'}


def parse_brief(text, genres, languages, titles, max_films):
    """Return explicit changes, supporting evidence, unresolved clauses, and conflicts.

    titles maps eligible IMDb IDs to exact display titles. Lists replace the
    corresponding control; unspecified controls keep their current values.
    """
    patch, evidence, unresolved, errors, conflicts = {}, {}, [], [], set()

    def add(key, value, clause):
        if key in conflicts:
            return
        if key in patch and patch[key] != value:
            errors.append(f'Conflicting requests for {LABELS[key]}; edit the brief and extract again.')
            conflicts.add(key)
            patch.pop(key, None)
            evidence.pop(key, None)
            return
        patch[key], evidence[key] = value, clause

    def issue(clause, message):
        unresolved.append({'request': clause, 'reason': message})

    genre_lookup = {g.casefold(): g for g in genres}
    clauses = re.split(r';|\n|(?<=[.!?])\s+(?=[A-Za-z])', text.strip())
    for raw in clauses:
        clause = raw.strip().rstrip('.!?').strip()
        if not clause:
            continue
        value = re.sub(r'\s+', ' ', clause.casefold())
        value = re.sub(r'^(?:we|i) (?:want|need|would like) ', '', value)
        for word, number in {'one':1,'two':2,'three':3,'four':4,'five':5,'six':6,'seven':7,'eight':8,'nine':9,'ten':10}.items():
            value = re.sub(rf'^(exactly )?{word}(?= (?:films|movies)$)', lambda m:f'{m[1] or ""}{number}', value)
        match = re.fullmatch(r'(?:exactly )?(\d+) (?:films|movies)', value)
        if match:
            count = int(match[1])
            if 1 <= count <= max_films:
                add('film_count', count, clause)
            else:
                issue(clause, f'Film count must be between 1 and {max_films} eligible films.')
            continue
        match = re.fullmatch(r'(?:budget(?: of| up to)?\s+)(?:\$|usd\s*)([\d,]+(?:\.\d+)?)\s*(m|million|k|thousand)?', value)
        if not match:
            match = re.fullmatch(r'(?:\$|usd\s*)([\d,]+(?:\.\d+)?)\s*(m|million|k|thousand)?\s+budget', value)
        if match:
            amount = float(match[1].replace(',', '')) * {'m': 1, 'million': 1, 'k': .001, 'thousand': .001, None: .000001}[match[2]]
            if math.isfinite(amount) and amount >= .01:
                add('budget_m', amount, clause)
            else:
                issue(clause, 'The acquisition-budget control requires at least $0.01M.')
            continue
        match = re.fullmatch(r'(?:runtime(?: of)?\s+)?(\d+)\s*[-–]\s*(\d+)\s*(?:minutes|mins)', value)
        if not match:
            match = re.fullmatch(r'(?:runtime )?between (\d+) and (\d+) (?:minutes|mins)', value)
        if match:
            lo, hi = int(match[1]), int(match[2])
            if lo <= hi and hi >= 1:
                add('runtime_min', lo, clause)
                add('runtime_max', hi, clause)
            else:
                errors.append('Runtime range must satisfy 0 <= minimum <= maximum and maximum >= 1.')
            continue
        match = re.fullmatch(r'(?:runtime |films? )?(at least|at most|no more than|no longer than|under|over) (\d+) (?:minutes|mins)', value)
        if match:
            relation, bound = match[1], int(match[2])
            key = 'runtime_min' if relation in ['at least', 'over'] else 'runtime_max'
            bound += 1 if relation == 'over' else -1 if relation == 'under' else 0
            if key == 'runtime_max' and bound < 1:
                errors.append('Maximum runtime must be at least one minute.')
            else:
                add(key, bound, clause)
            continue
        match = re.fullmatch(r'(?:prioritize|prioritise) (box[ -]office|awards|lower risk)', value)
        if match:
            key = {'box office': 'box_priority', 'box-office': 'box_priority', 'awards': 'awards_priority', 'lower risk': 'risk_priority'}[match[1]]
            add(key, 5, clause)
            continue
        match = re.fullmatch(r'(box[ -]office|awards|lower[ -]risk) priority (?:of )?([0-5])', value)
        if match:
            key = {'box office': 'box_priority', 'awards': 'awards_priority', 'lower risk': 'risk_priority'}[match[1].replace('-', ' ')]
            add(key, int(match[2]), clause)
            continue
        match = re.fullmatch(r'use (nomination|win) (?:probability|probabilities)(?: for awards)?', value)
        if match:
            add('awards_metric', match[1], clause)
            continue
        match = re.fullmatch(r'use (upper|base)(?: acquisition)? price(?: basis)?', value)
        if match:
            add('cost_basis', 'high' if match[1] == 'upper' else 'base', clause)
            continue
        match = re.fullmatch(r'(?:must include|exclude) ["“](.+?)["”]', clause, re.IGNORECASE)
        if match:
            hits = [iid for iid, title in titles.items() if str(title).casefold() == match[1].casefold()]
            if len(hits) == 1:
                add('include_ids' if value.startswith('must include') else 'exclude_ids', hits, clause)
            else:
                issue(clause, 'Title is unavailable or ambiguous in the eligible slate. Choose the film manually.')
            continue
        match = re.fullmatch(r'(only|exclude|no) (.+?)(?: films)?', value)
        if match:
            mode, words = match[1], match[2]
            # "only English" may describe original language; the review names it explicitly.
            code = LANGUAGES.get(words, words)
            if mode == 'only' and code in languages:
                add('languages', [code], clause)
                continue
            parts = [p.strip() for p in re.split(r',|\bor\b', words)]
            if all(p in genre_lookup for p in parts):
                add('genres' if mode == 'only' else 'exclude_genres', [genre_lookup[p] for p in parts], clause)
            else:
                issue(clause, 'Use available genres with "only Drama or Comedy" / "no Horror", or choose controls manually. Genre intersections are unsupported.')
            continue
        issue(clause, 'Not translated. Clarify this request or set a supported control manually. Soft genre preferences, content suitability, rights, profit targets, and guaranteed awards are unsupported.')

    if patch.get('runtime_min', 0) > patch.get('runtime_max', float('inf')):
        errors.append('Minimum runtime exceeds maximum runtime. Resolve the conflicting bounds.')
    if set(patch.get('include_ids', [])) & set(patch.get('exclude_ids', [])):
        errors.append('A film cannot be both required and excluded.')
    return {'settings': patch, 'evidence': evidence, 'unresolved': unresolved,
            'errors': errors, 'parser': 'offline-explicit-clauses-v1'}


def review_rows(draft):
    return [{'Type': 'Preference' if key in PREFERENCES else 'Hard requirement',
             'Setting': LABELS[key], 'Proposed value': str(value), 'From your brief': draft['evidence'][key]}
            for key, value in draft['settings'].items()]
