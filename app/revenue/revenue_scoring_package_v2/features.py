"""Shared training/scoring features with an explicit, saved history cutoff.

Candidate outcomes and candidate credits never update the reference histories.
Earlier-year final grosses and current critic/collection data are still proxies
for information available at acquisition, not verified point-in-time snapshots.
"""
from __future__ import annotations
import uuid
import numpy as np
import pandas as pd

VALIDATION_YEARS = [2018, 2019, 2021, 2022]

DEVELOPMENT_END = 2022

KEYWORDS = [
    'based on novel or book', 'based on true story', 'biography', 'remake',
    'loss of loved one', 'parent child relationship', 'murder',
    'sibling relationship', 'friendship', 'new love', 'dying and death',
    'family', 'revenge', 'police', 'teacher', 'wedding', 'musical',
    'extramarital affair', 'love of one\'s life', 'husband wife relationship',
    'daughter', 'california', 'new york city', 'germany', 'france', 'england',
    'paris', 'london', 'los angeles', 'berlin'
]

GENRES = [
    'Action', 'Adventure', 'Animation', 'Comedy', 'Crime', 'Documentary',
    'Drama', 'Family', 'Fantasy', 'History', 'Horror', 'Music', 'Mystery',
    'Romance', 'Science Fiction', 'TV Movie', 'Thriller', 'War', 'Western'
]

def prepare_reference(frame, target_mode='box_office'):
    raw = frame.copy().reset_index(drop=True)
    raw["_is_candidate"] = False
    if target_mode not in ['box_office', 'dataset_revenue']:
        raise ValueError('target_mode must be box_office or dataset_revenue')
    required = ['Movie ID', 'Title', 'release_year', 'Revenue_real', 'Budget_real',
                'runtime_min', 'Director', 'Top 5 Cast', 'Original Language',
                'Genres', 'Keywords', 'Production Countries', 'Collection']
    missing = sorted(set(required) - set(raw.columns))
    if missing:
        raise ValueError(f'Missing required columns: {missing}')
    if raw['Movie ID'].isna().any() or raw['Movie ID'].duplicated().any():
        raise ValueError('Movie IDs must be nonmissing and unique.')
    if 'imdb_id' in raw and raw['imdb_id'].dropna().duplicated().any():
        raise ValueError('Duplicate IMDb IDs need review before splitting.')
    for col in ['metacritic_score', 'revenue_domestic_fallback', 'fin_conflict', 'audit_exclude']:
        if col not in raw:
            raw[col] = np.nan if col == 'metacritic_score' else 0
    for col in ['release_year', 'Revenue_real', 'Budget_real', 'runtime_min',
                'metacritic_score', 'revenue_domestic_fallback', 'fin_conflict', 'audit_exclude']:
        raw[col] = pd.to_numeric(raw[col], errors='coerce')
    if raw['release_year'].isna().any() or (~np.isfinite(raw['release_year'])).any() or raw['release_year'].mod(1).ne(0).any():
        raise ValueError('Reference release years must be finite integers.')
    raw['model_year'] = raw['release_year']
    fallback = raw['revenue_domestic_fallback'].fillna(0).ne(0)
    conflict = raw['fin_conflict'].fillna(0).ne(0)
    excluded = raw['audit_exclude'].fillna(0).ne(0)
    target_ok = (raw['Revenue_real'].gt(0)
                 & np.isfinite(raw['Revenue_real']) & ~fallback & ~conflict & ~excluded)
    if target_mode == 'box_office' and 'revenue_source' in raw:
        target_ok &= raw['revenue_source'].fillna('').eq('tmdb')
    raw['target_log_revenue'] = np.log1p(raw['Revenue_real'].where(target_ok))
    raw['model_runtime'] = raw['runtime_min'].where(raw['runtime_min'].gt(0))
    video = raw.get('Video', pd.Series(np.nan, index=raw.index))
    video_flag = video.astype(str).str.strip().str.lower().isin(['true', '1', '1.0'])
    raw['eligible'] = (target_ok & raw['model_year'].notna()
                       & raw['model_runtime'].ge(40) & ~video_flag)
    audit = raw.groupby('model_year').agg(
        rows=('Movie ID', 'size'),
        positive_revenue=('Revenue_real', lambda s: int(s.gt(0).sum())),
        domestic_fallback=('revenue_domestic_fallback', 'sum'),
        eligible=('eligible', 'sum'),
        metacritic_available=('metacritic_score', 'count'))
    return raw, audit

def split_items(value):
    if pd.isna(value):
        return []
    return list(dict.fromkeys(x.strip() for x in str(value).split(',') if x.strip()))

def prior_history(raw, column, development_end=DEVELOPMENT_END):
    """Annual histories frozen at the supplied training cutoff.

    Histories use every observed earlier credit, including films without a
    usable target. Revenue means use only financially valid worldwide values.
    The earlier-year cutoff is a proxy; lifetime gross is not an as-of snapshot.
    """
    credits = raw[['Movie ID', 'model_year', 'target_log_revenue', '_is_candidate', column]].copy()
    credits['person'] = credits[column].map(split_items)
    credits = credits.explode('person').dropna(subset=['person', 'model_year'])
    credits = credits.drop_duplicates(['Movie ID', 'person'])
    source = credits.loc[(credits['model_year'] <= development_end) & ~credits['_is_candidate']]
    yearly = source.groupby(['person', 'model_year'], as_index=False).agg(
        films=('Movie ID', 'size'),
        revenue_count=('target_log_revenue', 'count'),
        revenue_sum=('target_log_revenue', 'sum'))
    grid = credits[['person', 'model_year']].copy()
    grid['history_year'] = grid['model_year'].clip(upper=development_end + 1)
    grid = grid[['person', 'history_year']].drop_duplicates()
    yearly = yearly.rename(columns={'model_year': 'history_year'})
    grid = grid.merge(yearly, on=['person', 'history_year'], how='outer')
    grid = grid.sort_values(['person', 'history_year'])
    for value, prior in [('films', 'prior_films'),
                         ('revenue_count', 'prior_revenue_count'),
                         ('revenue_sum', 'prior_revenue_sum')]:
        grid[value] = grid[value].fillna(0)
        grid[prior] = grid.groupby('person')[value].cumsum() - grid[value]
    grid['prior_mean_logrev'] = (grid['prior_revenue_sum'] /
                                 grid['prior_revenue_count'].replace(0, np.nan))
    credits['history_year'] = credits['model_year'].clip(upper=development_end + 1)
    return credits.merge(grid[['person', 'history_year', 'prior_films',
                               'prior_revenue_count', 'prior_mean_logrev']],
                         on=['person', 'history_year'], validate='many_to_one')

def engineer(raw, country_vocabulary=None, development_end=DEVELOPMENT_END):
    d = raw.copy()
    budget = d['Budget_real'].where(d['Budget_real'].gt(0))
    d['model_log_budget'] = np.log(budget)
    d['model_budget_missing'] = budget.isna().astype(int)
    dh = prior_history(raw, 'Director', development_end)
    ch = prior_history(raw, 'Top 5 Cast', development_end)
    dirs = dh.groupby('Movie ID').agg(
        director_prior_films=('prior_films', 'max'),
        director_prior_revenue_count=('prior_revenue_count', 'max'),
        director_prior_mean_logrev=('prior_mean_logrev', 'mean'))
    casts = ch.groupby('Movie ID').agg(
        cast_prior_films_sum=('prior_films', 'sum'),
        cast_prior_mean_logrev_avg=('prior_mean_logrev', 'mean'),
        cast_prior_mean_logrev_max=('prior_mean_logrev', 'max'),
        cast_members_with_revenue_history=(
            'prior_revenue_count', lambda x: int(x.gt(0).sum())))
    d = d.join(dirs, on='Movie ID').join(casts, on='Movie ID')
    d['cast_names_available'] = d['Top 5 Cast'].map(split_items).str.len()
    d['director_metadata_missing'] = d['Director'].map(split_items).str.len().eq(0).astype(int)
    d['cast_metadata_missing'] = d['cast_names_available'].eq(0).astype(int)
    d['director_no_observed_history'] = d['director_prior_films'].fillna(0).eq(0).astype(int)
    d['director_no_revenue_history'] = d['director_prior_revenue_count'].fillna(0).eq(0).astype(int)
    d['cast_no_revenue_history'] = d['cast_members_with_revenue_history'].fillna(0).eq(0).astype(int)
    d['cast_revenue_history_share'] = (d['cast_members_with_revenue_history'] /
                                        d['cast_names_available'].replace(0, np.nan))
    d['director_log_prior_films'] = np.log1p(d['director_prior_films'])
    d['cast_log_prior_films'] = np.log1p(d['cast_prior_films_sum'])
    d['cast_track_record_gap'] = d['cast_prior_mean_logrev_max'] - d['cast_prior_mean_logrev_avg']
    d['Original Language'] = d['Original Language'].fillna('Unknown').astype(str)
    d['model_is_english'] = d['Original Language'].eq('en').astype(int)
    d['model_country_count'] = d['Production Countries'].map(
        lambda s: len(split_items(s)) if split_items(s) else np.nan)
    d['model_genre_count'] = d['Genres'].map(
        lambda s: len(split_items(s)) if split_items(s) else np.nan)
    genres = d['Genres'].map(lambda s: set(split_items(s)))
    genre_cols = []
    for genre in GENRES:
        col = 'genre_' + genre
        d[col] = genres.map(lambda s, g=genre: int(g in s))
        genre_cols.append(col)
    # Fixed vocabulary from our earlier experiment; no full-data frequency selection.
    import re
    keywords = d['Keywords'].map(lambda s: set(x.lower() for x in split_items(s)))
    keyword_cols = []
    for keyword in KEYWORDS:
        col = 'kw_' + re.sub(r'\W+', '_', keyword).strip('_')
        d[col] = keywords.map(lambda s, k=keyword: int(k in s))
        keyword_cols.append(col)
    d['model_metacritic'] = d['metacritic_score'].where(d['metacritic_score'].between(0, 100))
    # Rebuild provisional sequel flag using only earlier-year collection members.
    collections = d['Collection'].fillna('').astype(str).str.strip()
    first_year = d.loc[collections.ne('') & ~d['_is_candidate'] & d['model_year'].le(development_end)].groupby('Collection')['model_year'].min()
    first_for_movie = d['Collection'].map(first_year)
    d['is_sequel'] = (keywords.map(lambda s: 'sequel' in s) |
                       first_for_movie.lt(d['model_year'])).astype(int)
    numeric = [
        'model_log_budget', 'model_budget_missing', 'model_runtime', 'model_year',
        'director_prior_films', 'director_prior_revenue_count',
        'director_prior_mean_logrev', 'cast_prior_films_sum',
        'cast_prior_mean_logrev_avg', 'cast_prior_mean_logrev_max',
        'cast_members_with_revenue_history', 'cast_names_available',
        'director_metadata_missing', 'cast_metadata_missing',
        'director_no_observed_history', 'director_no_revenue_history',
        'cast_no_revenue_history', 'cast_revenue_history_share',
        'director_log_prior_films', 'cast_log_prior_films', 'cast_track_record_gap',
        'model_is_english', 'model_country_count', 'model_genre_count',
        'is_sequel', 'model_metacritic'] + genre_cols + keyword_cols
    # Fixed, target-independent country vocabulary, learned only from pre-first-fold
    # records. Later/new countries are represented by 'Other'; counts retain scale.
    country_sets = d['Production Countries'].map(lambda s: set(split_items(s)))
    if country_vocabulary is None:
        country_vocabulary = sorted(set().union(*country_sets.loc[(d['model_year'] < min(VALIDATION_YEARS)) & ~d['_is_candidate']]))
    country_columns = {
        'country_' + country: country_sets.map(lambda s, c=country: int(c in s))
        for country in country_vocabulary
    }
    vocabulary_set = set(country_vocabulary)
    country_columns['country_Other'] = country_sets.map(lambda s: int(bool(s - vocabulary_set)))
    d = pd.concat([d.copy(), pd.DataFrame(country_columns, index=d.index)], axis=1)
    numeric.extend(country_columns)
    d[numeric] = d[numeric].apply(pd.to_numeric, errors='coerce').replace([np.inf, -np.inf], np.nan)
    return d, numeric, ['Original Language']

class RevenueFeatureBuilder:
    """Build the saved model's features without fitting or updating history."""

    def __init__(self, reference, metadata, feature_columns):
        self.development_end = int(metadata['development_end'])
        if pd.to_numeric(reference['release_year'], errors='coerce').gt(self.development_end).any():
            raise ValueError('Reference contains films after the saved model cutoff.')
        self.reference, self.audit = prepare_reference(reference, metadata.get('target_mode', 'box_office'))
        self.metadata = dict(metadata)
        self.feature_columns = list(feature_columns)
        self.countries = [c[len('country_'):] for c in metadata['numeric_features']
                          if c.startswith('country_') and c != 'country_Other']
        self._reference_features, numeric, categorical = engineer(self.reference, self.countries, self.development_end)
        if numeric + categorical != self.feature_columns:
            raise ValueError('Rebuilt feature names/order differ from the saved model.')

    def reference_features(self):
        """Notebook-equivalent historical features, for reproduction checks only."""
        return self._reference_features.copy()

    def transform(self, films):
        """Score film metadata after the saved cutoff, ignoring outcome labels.

        Budget_real is production budget in 2025 USD. release_year is a known
        or explicitly assumed release year; festival year is not substituted.
        Blank values are allowed, but the feature-source columns must exist.
        """
        required = ['Movie ID', 'Title', 'release_year', 'Budget_real', 'runtime_min',
                    'Director', 'Top 5 Cast', 'Original Language', 'Genres',
                    'Keywords', 'Production Countries', 'Collection']
        missing = sorted(set(required) - set(films.columns))
        if missing:
            raise ValueError('Enrich candidate metadata first. Missing columns: ' + str(missing))
        if films.empty:
            return self._reference_features.loc[[], self.feature_columns].copy()
        c = films[required].copy().reset_index(drop=True)
        if c['Movie ID'].isna().any() or c['Movie ID'].duplicated().any():
            raise ValueError('Candidate Movie IDs must be nonmissing and unique; resolve repeated festival entries first.')
        original_ids = c['Movie ID'].copy()
        for col in ['release_year', 'Budget_real', 'runtime_min']:
            c[col] = pd.to_numeric(c[col], errors='coerce')
        years = c['release_year']
        if years.isna().any() or (~np.isfinite(years)).any() or years.le(self.development_end).any() or years.mod(1).ne(0).any():
            raise ValueError(f'Use integer release years after {self.development_end}. Earlier-year predictions require an earlier trained model.')
        old_ids = self.reference.loc[self.reference['model_year'].le(self.development_end), 'Movie ID'].astype(str)
        if original_ids.astype(str).isin(old_ids).any():
            raise ValueError('A candidate ID already occurs in the model-development history. Resolve identity/year conflicts.')
        c['metacritic_score'] = pd.to_numeric(films.get('metacritic_score', pd.Series(np.nan, index=films.index)).reset_index(drop=True), errors='coerce')
        # Synthetic internal IDs prevent joins with reference records of the same film.
        prefix = '__query_' + uuid.uuid4().hex + '_'
        c['Movie ID'] = [prefix + str(i) for i in range(len(c))]
        c['model_year'] = years
        c['model_runtime'] = c['runtime_min'].where(c['runtime_min'].gt(0))
        c['target_log_revenue'] = np.nan
        c['_is_candidate'] = True
        combined = pd.concat([self.reference, c], ignore_index=True, sort=False)
        result, _, _ = engineer(combined, self.countries, self.development_end)
        result = result.loc[result['_is_candidate'], self.feature_columns].reset_index(drop=True)
        result.index = films.index
        return result
