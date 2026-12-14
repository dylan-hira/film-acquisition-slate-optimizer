"""Raw metadata adapter recovered from the project's Week 7 preprocessing.
No actual revenue or award labels are consumed for candidate features.
"""
import re, hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd
import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD
CPI={2000:172.20,2001:177.07,2002:179.88,2003:183.96,2004:188.88,2005:195.29,2006:201.59,2007:207.34,2008:215.30,2009:214.54,2010:218.06,2011:224.94,2012:229.59,2013:232.96,2014:236.74,2015:237.02,2016:240.01,2017:245.12,2018:251.11,2019:255.66,2020:258.81,2021:270.97,2022:292.65,2023:304.70,2024:313.69,2025:322.18}
MAJORS='Warner Bros|Universal|Columbia|Sony|20th Century|Paramount|Disney|Buena Vista|Touchstone|DreamWorks|Metro-Goldwyn|New Line'
def recover_text(reference, cache):
    cache=Path(cache);cache.parent.mkdir(parents=True,exist_ok=True)
    # Hash the actual source text and stored components: never reuse a different corpus.
    h=hashlib.sha256(pd.util.hash_pandas_object(reference[['Overview']+[f'overview_svd{i}' for i in range(10)]],index=True).values.tobytes()).hexdigest()
    import sklearn
    h=hashlib.sha256((h+sklearn.__version__).encode()).hexdigest()
    if cache.exists():
        bundle=joblib.load(cache)
        if bundle.get('source_hash')==h:return bundle
    vectorizer=TfidfVectorizer(stop_words='english',min_df=5)
    matrix=vectorizer.fit_transform(reference.Overview.fillna(''))
    svd=TruncatedSVD(n_components=10,random_state=0)
    actual=svd.fit_transform(matrix)
    expected=reference[[f'overview_svd{i}' for i in range(10)]].to_numpy()
    np.testing.assert_allclose(actual,expected,rtol=0,atol=1e-8,
        err_msg='Could not recover the original SVD basis. Do not use a newly fitted basis with the saved risk model.')
    bundle=dict(vectorizer=vectorizer,svd=svd,source_hash=h,rows=len(reference),
                max_absolute_difference=float(np.max(abs(actual-expected))),
                limitation='Original text features were fitted on the full corpus, including held-out years.')
    joblib.dump(bundle,cache)
    cache.with_suffix('.json').write_text(json.dumps({k:v for k,v in bundle.items() if k not in ['vectorizer','svd']},indent=2))
    return bundle

def raw_features(frame, keyword_columns, genre_columns, text_bundle=None):
    d=frame.copy().reset_index(drop=True)
    defaults=['Budget','Release Date','omdb_released','omdb_rated','Runtime (mins)','omdb_runtime_min',
       'Genres','Production Companies','Production Countries','Spoken Languages','Origin Country',
       'Original Language','Tagline','Homepage','Overview','Keywords','Director','Top 5 Cast','Collection']
    for c in defaults:
        if c not in d:d[c]=np.nan
    budget=pd.to_numeric(d.Budget,errors='coerce').where(lambda x:x.gt(0))
    # Budget estimates are an explicit fallback only when a reported budget is absent.
    estimate=pd.to_numeric(d.get('budget_final_usd',pd.Series(np.nan,index=d.index)),errors='coerce')
    d['budget_used_fallback']=budget.isna()&estimate.gt(0)
    d['budget_used_estimate']=d.budget_used_fallback & pd.to_numeric(d.get('budget_is_estimated',pd.Series(np.nan,index=d.index)),errors='coerce').eq(1)
    d['budget_tiny']=(budget<100000).astype(int)
    budget=budget.fillna(estimate.where(estimate.gt(0)))
    d['budget_tiny']=(budget<100000).astype(int)
    tmdb=pd.to_datetime(d['Release Date'],errors='coerce')
    omdb=pd.to_datetime(d.omdb_released,format='%d %b %Y',errors='coerce')
    gap=(omdb-tmdb).dt.days
    dt=pd.concat([tmdb,omdb],axis=1).max(axis=1).where(gap.abs().le(365)|gap.isna(),tmdb)
    d['release_year']=dt.dt.year
    # Explicit release_year accepted only where no release date is available.
    if 'release_year' in frame:
        d['release_year']=d.release_year.fillna(pd.to_numeric(frame.release_year,errors='coerce').reset_index(drop=True))
    d['release_month']=dt.dt.month.where(~(dt.dt.month.eq(1)&dt.dt.day.eq(1)))
    d['release_window']=pd.cut(d.release_month,[0,2,4,7,9,10,12],labels=['winter_dump','spring','summer','late_summer','fall','holiday']).astype(object)
    d['month_sin']=np.sin(2*np.pi*d.release_month/12);d['month_cos']=np.cos(2*np.pi*d.release_month/12)
    for flag,months in {'is_summer_blockbuster':[5,6,7],'is_holiday_release':[11,12]}.items():
        d[flag]=d.release_month.isin(months).astype(float).where(d.release_month.notna())
    d['Budget_real']=budget*CPI[2025]/d.release_year.clip(upper=2025).map(CPI)
    d['log_budget']=np.log(d.Budget_real)
    d['log_budget_model']=np.log1p(d.Budget_real)
    rated=d.omdb_rated.fillna('Missing')
    d['mpaa']=rated.where(rated.isin(['G','PG','PG-13','R','NC-17','Missing']),'Unrated/Other')
    d['runtime_min']=pd.to_numeric(d['Runtime (mins)'],errors='coerce').replace(0,np.nan).fillna(pd.to_numeric(d.omdb_runtime_min,errors='coerce'))
    d['is_short']=(d.runtime_min<40).astype(float).where(d.runtime_min.notna())
    for dst,src in [('n_genres','Genres'),('n_companies','Production Companies'),('n_prod_countries','Production Countries'),('n_spoken_languages','Spoken Languages')]:
        d[dst]=d[src].fillna('').map(lambda x:len([v for v in str(x).split(', ') if v]))
    # Additional exact company names reproduce the final feature CSV's expanded
    # major-studio flag on all 15,170 rows (the Week 7 regex alone did not).
    extras={'Screen Gems','Regency Enterprises','New Regency Pictures','Fox 2000 Pictures',
       'Marvel Studios','Marvel Entertainment','TriStar Pictures','Pixar','Legendary Pictures',
       'Amazon MGM Studios','Village Roadshow Pictures','Village Roadshow Pictures Asia',
       'Village Roadshow','Lucasfilm Ltd.','Warner Animation Group','Illumination','DC Studios'}
    d['major_studio']=(d['Production Companies'].fillna('').str.contains(MAJORS)
        |d['Production Companies'].fillna('').str.split(', ').map(lambda v:bool(set(v)&extras))).astype(int)
    d['us_origin']=d['Origin Country'].fillna('').str.contains(r'\bUS\b').astype(int)
    d['us_production']=d['Production Countries'].fillna('').str.contains('United States').astype(int)
    d['is_english']=d['Original Language'].eq('en').astype(int)
    d['has_tagline']=d.Tagline.notna().astype(int);d['has_homepage']=d.Homepage.notna().astype(int)
    d['overview_words']=d.Overview.fillna('').str.split().str.len()
    genre_sets=d.Genres.fillna('').str.split(', ').map(set)
    for col in genre_columns:d[col]=genre_sets.map(lambda s:int(col[6:] in s))
    # Preserve the saved fixed keyword vocabulary, not frequencies in the uploaded slate.
    encoded=d.Keywords.fillna('').str.split(', ').map(lambda ks:{'kw_'+re.sub(r'\W+','_',k).strip('_') for k in ks if k})
    for col in keyword_columns:d[col]=encoded.map(lambda s:int(col in s))
    if text_bundle is not None:
        components=text_bundle['svd'].transform(text_bundle['vectorizer'].transform(d.Overview.fillna('')))
        for i in range(10):d[f'overview_svd{i}']=components[:,i]
    d=d.copy()
    d['feature_preparation']='rebuilt_from_raw_metadata'
    return d
