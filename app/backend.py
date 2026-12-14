from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
import os,sys,json,subprocess,tempfile,logging,time
import numpy as np
import pandas as pd
ROOT=Path(__file__).parent
SCORING_LOCK=Lock()
WORKER_LOG=logging.getLogger('filmslate.workers')
if not WORKER_LOG.handlers:
    handler=logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'))
    WORKER_LOG.addHandler(handler)
WORKER_LOG.setLevel(logging.INFO)
WORKER_LOG.propagate=False
RAW_FIELDS={'Budget','budget_final_usd','Release Date','release_year','Runtime (mins)','omdb_runtime_min','Genres',
 'Production Companies','Production Countries','Spoken Languages','Origin Country','Original Language','Tagline','Homepage','Overview','Keywords',
 'Director','Top 5 Cast','Collection','omdb_released','omdb_rated','metacritic_score'}

def clean_imdb(s):return s.astype('string').str.lower().str.extract(r'(tt\d+)',expand=False)
def run_worker(script,environment,*args):
    target=ROOT/'environments'/environment
    if not (target/'ready.json').exists():raise RuntimeError('Run python setup.py before starting the app.')
    env=os.environ.copy();env.pop('PYTHONPATH',None)
    started=time.monotonic()
    WORKER_LOG.info('worker_start script=%s environment=%s',script,environment)
    try:
        result=subprocess.run([sys.executable,'-s',str(ROOT/script),str(target),*[str(a) for a in args]],
            capture_output=True,text=True,env=env,timeout=900)
    except subprocess.TimeoutExpired:
        WORKER_LOG.error('worker_timeout script=%s environment=%s',script,environment)
        raise
    WORKER_LOG.info('worker_finish script=%s environment=%s exit_code=%s elapsed_seconds=%.2f',
                    script,environment,result.returncode,time.monotonic()-started)
    if result.returncode:raise RuntimeError(f'{script} failed:\n{result.stdout[-1000:]}\n{result.stderr[-6000:]}')
    return result.stdout

def assemble(lineup,festival,year):
    d=lineup.copy().reset_index(drop=True)
    aliases={'IMDB ID':'imdb_id','IMDb ID':'imdb_id','Title':'title','Release Title':'title',
             'tmdb_movie_id':'Movie ID','runtime':'Runtime (mins)','runtime_min':'Runtime (mins)',
             'original_language':'Original Language','genres':'Genres','overview':'Overview'}
    for old,new in aliases.items():
        if old in d and new not in d:d=d.rename(columns={old:new})
    if 'imdb_id' not in d:d['imdb_id']=pd.NA
    d['imdb_id']=clean_imdb(d.imdb_id)
    reference=pd.read_csv(ROOT/'data/film_features_v2.csv',low_memory=False)
    enriched=pd.read_csv(ROOT/'data/enriched_festival_films.csv',low_memory=False)
    by_imdb=reference.dropna(subset=['imdb_id']).set_index('imdb_id')
    raw_imdb=enriched.dropna(subset=['imdb_id']).set_index('imdb_id')
    tmdb=pd.concat([reference[['Movie ID','imdb_id']],enriched[['Movie ID','imdb_id']]]).dropna().drop_duplicates('Movie ID').set_index('Movie ID').imdb_id
    if 'Movie ID' in d:d['imdb_id']=d.imdb_id.fillna(pd.to_numeric(d['Movie ID'],errors='coerce').map(tmdb))
    prepared=[];status=[]
    for i,row in d.iterrows():
        iid=row.imdb_id;cached=None;raw=None
        if pd.notna(iid) and iid in by_imdb.index:cached=by_imdb.loc[iid]
        if pd.notna(iid) and iid in raw_imdb.index:raw=raw_imdb.loc[iid]
        # Trust ID resolution only; don't fuzzy-match titles.
        meta=(cached if cached is not None else raw)
        meta={} if meta is None else meta.to_dict()
        supplied=[c for c in RAW_FIELDS if c in row and pd.notna(row[c]) and str(row[c]).strip()]
        for c in supplied:meta[c]=row[c]
        if 'title' in row and pd.notna(row['title']):meta['Title']=row['title']
        if raw is not None:
            for c in ['budget_final_usd','budget_is_estimated']:
                if c not in meta or pd.isna(meta[c]):meta[c]=raw.get(c)
        reused=cached is not None and not supplied
        ready=bool(meta) and pd.notna(iid)
        # Raw supplied films need a release year/date plus runtime and genre metadata.
        reason='ready'
        if not ready:reason='needs_id_or_metadata'
        if not reused and ready:
            has_date=any(pd.notna(meta.get(c)) for c in ['Release Date','release_year'])
            has_runtime=any(pd.to_numeric(pd.Series([meta.get(c)]),errors='coerce').gt(0).iloc[0] for c in ['Runtime (mins)','omdb_runtime_min'])
            if not has_date or not has_runtime or not str(meta.get('Genres','')).strip() or pd.isna(meta.get('Genres')):
                reason='needs_release_runtime_or_genres'
        review=str(row.get('needs_review',False)).lower() in ['true','1','yes']
        if review:reason='identity_needs_review'
        title=row.get('title',meta.get('Title',f'Row {i+1}'))
        status.append(dict(lineup_row=i,title=title,imdb_id=iid,festival=festival,year=year,
                           section=row.get('section','Uploaded slate'),preparation_status=reason,_feature_key=str(i)))
        if reason=='ready':
            meta.update(imdb_id=iid,_feature_key=str(i),_reuse_cached=reused,festival_year_for_demo=year)
            prepared.append(meta)
    return pd.DataFrame(status),pd.DataFrame(prepared)

def score(lineup,festival,year):
    # The free-host entry enables this mode to avoid overlapping model jobs.
    # Saved features, predictions, merge order, and optimizer behavior are unchanged.
    if os.environ.get('FILMSLATE_LOW_MEMORY')=='1':
        with SCORING_LOCK:
            return _score(lineup,festival,year)
    return _score(lineup,festival,year)

def _score(lineup,festival,year):
    status,raw=assemble(lineup,festival,year)
    with tempfile.TemporaryDirectory(prefix='filmslate_') as td:
        work=Path(td)
        logs={}
        if raw.empty:return status,{'preparation':'No resolvable films. Supply IMDb IDs and metadata.'}
        raw.to_csv(work/'raw.csv',index=False)
        logs['preparation']=run_worker('prepare_worker.py','awards_risk',work/'raw.csv',work/'prepared.csv')
        prepared=pd.read_csv(work/'prepared.csv',low_memory=False,dtype={'_feature_key':'string'})
        # Missing or invalid release years cannot be scored reliably.
        valid=pd.to_numeric(prepared.release_year,errors='coerce').gt(0)&pd.to_numeric(prepared.release_year,errors='coerce').mod(1).eq(0)
        status.loc[status._feature_key.isin(prepared.loc[~valid,'_feature_key']),'preparation_status']='needs_valid_release_year'
        prepared=prepared.loc[valid].copy();prepared.to_csv(work/'prepared.csv',index=False)
        if prepared.empty:return status,logs
        def scoring(mode):
            dest=work/(mode+'.csv')
            log=run_worker('score_worker.py','awards_risk' if mode=='awards_risk' else 'revenue',mode,
              work/'prepared.csv',dest,ROOT/'models/awards_model.joblib',ROOT/'models/risk_model.joblib',
              ROOT/'revenue/revenue_scoring_package_v2')
            return mode,pd.read_csv(dest,dtype={'_feature_key':'string'}),log
        with ThreadPoolExecutor(max_workers=1 if os.environ.get('FILMSLATE_LOW_MEMORY')=='1' else 2) as pool:
            for mode,result,log in pool.map(scoring,['awards_risk','revenue']):
                status=status.merge(result,on='_feature_key',how='left',validate='one_to_one');logs[mode]=log
        names=['_feature_key','Movie ID','Title','release_year','Budget_real','Genres','runtime_min','Original Language',
               'Overview','feature_preparation','budget_used_estimate','streaming_first','budget_final_usd','budget_is_estimated']
        status=status.merge(prepared[[c for c in names if c in prepared]],on='_feature_key',how='left',validate='one_to_one')
        for c in ['awards_status','risk_status','revenue_status']:
            if c not in status:status[c]=status.preparation_status
            else:status[c]=status[c].fillna(status.preparation_status)
        status['all_three_scored']=status[['awards_status','risk_status','revenue_status']].apply(lambda c:c.str.startswith('scored_',na=False)).all(axis=1)
        status['production_budget_nominal_usd']=status.get('budget_final_usd')
        status['production_budget_is_estimated']=status.get('budget_is_estimated')
        status['model_release_year']=status.get('release_year')
        status['model_production_budget_2025_usd']=status.get('Budget_real')
        status['matched_tmdb_id']=status.get('Movie ID')
        status['prediction_scope']='historical_demo_current_metadata_full_corpus_text_features'
        if len(status)!=len(lineup):raise RuntimeError('Lineup rows changed during prediction.')
        return status.drop(columns=['_feature_key']),logs
