"""Demonstration optimizer. Acquisition prices are editable scenario assumptions."""
import numpy as np
import pandas as pd
from scipy.optimize import milp, Bounds, LinearConstraint

def tokens(value):
    if pd.isna(value): return set()
    return {v.strip() for v in str(value).split(',') if v.strip()}

def normalized(values):
    v = pd.to_numeric(values, errors='coerce')
    if not np.isfinite(v).all(): raise ValueError('Nonfinite score input.')
    return (v-v.min())/(v.max()-v.min()) if v.max()>v.min() else pd.Series(0.5,index=v.index)

def prepare(scored, features):
    s=scored.copy(); f=features.copy()
    if f.imdb_id.dropna().duplicated().any(): raise ValueError('Duplicate IMDb IDs in feature data; resolve before joining.')
    cols=['imdb_id','runtime_min','Original Language','Genres','Budget_real','release_year']
    # Names here are deliberately distinct from model output columns.
    f=f[cols].rename(columns={'runtime_min':'runtime','Original Language':'language','Genres':'genres',
                            'Budget_real':'feature_budget_2025_usd','release_year':'feature_release_year'})
    s=s.merge(f,on='imdb_id',how='left',validate='many_to_one')
    # The integrated predictor supplies metadata for newly engineered films too.
    for dest,src in [('runtime','runtime_min'),('language','Original Language'),('genres','Genres'),
                     ('feature_budget_2025_usd','model_production_budget_2025_usd'),
                     ('feature_release_year','model_release_year')]:
        if src in s:s[dest]=s[dest].combine_first(s[src])
    # Derive the original dataset's inflation factor rather than mix nominal and real dollars.
    raw=features.copy()
    ratios=pd.to_numeric(raw.Budget_real,errors='coerce')/pd.to_numeric(raw.Budget,errors='coerce')
    valid=ratios.gt(0)&np.isfinite(ratios)&pd.to_numeric(raw.Budget,errors='coerce').gt(0)
    factor=ratios[valid].groupby(raw.loc[valid,'release_year']).median()
    s['production_budget_2025_usd']=pd.to_numeric(s.feature_budget_2025_usd,errors='coerce')
    missing=~s.production_budget_2025_usd.gt(0)
    nominal=pd.to_numeric(s.get('production_budget_nominal_usd',pd.Series(np.nan,index=s.index)),errors='coerce')
    converted=nominal*s.feature_release_year.map(factor)
    s.loc[missing,'production_budget_2025_usd']=converted[missing]
    s['budget_source']=np.where(missing,'festival_budget_converted_with_dataset_year_factor','engineered_dataset_budget')
    estimated=pd.to_numeric(s.get('production_budget_is_estimated',pd.Series(np.nan,index=s.index)),errors='coerce')
    s['budget_is_estimated']=np.where(missing,estimated,0)
    if 'budget_used_estimate' in s:
        s.loc[s.budget_used_estimate.astype(str).str.lower().isin(['true','1','1.0']),'budget_is_estimated']=1
    s['eligibility_reason']='eligible'
    required=['predicted_box_office_2025_usd','nomination_probability','win_probability','underperformance_probability']
    score_ok=s[required].apply(pd.to_numeric,errors='coerce').notna().all(axis=1)
    for c in required: score_ok &= np.isfinite(pd.to_numeric(s[c],errors='coerce'))
    for c in required[1:]:score_ok &= pd.to_numeric(s[c],errors='coerce').between(0,1)
    score_ok &= pd.to_numeric(s[required[0]],errors='coerce').ge(0)
    s.loc[~score_ok,'eligibility_reason']='missing_or_invalid_predictions'
    s.loc[score_ok&~s.production_budget_2025_usd.gt(0),'eligibility_reason']='missing_price_input_budget'
    if s.loc[s.eligibility_reason.eq('eligible'),'imdb_id'].duplicated().any():
        raise ValueError('Duplicate film appearances: deduplicate the slate before optimizing.')
    pool=s.loc[s.eligibility_reason.eq('eligible')].copy().reset_index(drop=True)
    if pool.empty: raise ValueError('No films have complete predictions and usable production budgets.')
    # Freeze normalization on the full eligible slate, before user filtering.
    pool['box_office_score']=normalized(np.log1p(pool.predicted_box_office_2025_usd))
    pool['nomination_score']=normalized(pool.nomination_probability)
    pool['win_score']=normalized(pool.win_probability)
    pool['lower_risk_score']=1-pool.underperformance_probability
    return pool,s.loc[~s.eligibility_reason.eq('eligible')].copy()

def price(pool, budget_coefficient=.20, gross_coefficient=.05, low_factor=.60, high_factor=1.50):
    if min(budget_coefficient,gross_coefficient,low_factor)<0 or low_factor>1 or high_factor<1:
        raise ValueError('Price coefficients must be nonnegative and range factors must bracket 1.')
    d=pool.copy()
    d['acquisition_base_2025_usd']=budget_coefficient*d.production_budget_2025_usd+gross_coefficient*d.predicted_box_office_2025_usd
    if not d.acquisition_base_2025_usd.gt(0).all(): raise ValueError('Prices must be positive.')
    d['acquisition_low_2025_usd']=low_factor*d.acquisition_base_2025_usd
    d['acquisition_high_2025_usd']=high_factor*d.acquisition_base_2025_usd
    return d

def solve(pool, cfg):
    weights=np.array(cfg.get('priorities',[3,3,3]),dtype=float) # box office, awards, lower risk
    if (weights<0).any() or weights.sum()<=0:raise ValueError('Set at least one priority above zero.')
    nmin,nmax=int(cfg.get('min_films',3)),int(cfg.get('max_films',3))
    if nmin<1 or nmax<nmin:raise ValueError('Film count must satisfy 1 <= minimum <= maximum.')
    budget=float(cfg.get('budget',10e6))
    if budget<=0:raise ValueError('Budget must be positive.')
    if cfg.get('runtime_min',0)>cfg.get('runtime_max',10000):raise ValueError('Runtime minimum exceeds maximum.')
    if cfg.get('cost_basis','high') not in ['base','high']:raise ValueError('Choose base or high price basis.')
    d=pool.copy()
    genre_sets=d.genres.map(tokens)
    mask=pd.Series(True,index=d.index)
    include=set(cfg.get('genres',[]));exclude=set(cfg.get('exclude_genres',[]))
    if include:mask &= genre_sets.map(lambda g:bool(g&include))
    if exclude:mask &= genre_sets.map(lambda g:not bool(g&exclude))
    languages=set(cfg.get('languages',[]))
    if languages:mask &= d.language.isin(languages)
    lo,hi=cfg.get('runtime_min',0),cfg.get('runtime_max',10000)
    runtime=pd.to_numeric(d.runtime,errors='coerce')
    if cfg.get('use_runtime',True):mask &= runtime.between(lo,hi)
    if cfg.get('reported_budget_only',False):mask &= d.budget_is_estimated.eq(0)
    excluded=set(cfg.get('exclude_ids',[]));required=set(cfg.get('include_ids',[]))
    if excluded&required:raise ValueError('A film cannot be both required and excluded.')
    mask &= ~d.imdb_id.isin(excluded)
    if required-set(d.loc[mask,'imdb_id']):raise ValueError('A required film conflicts with filters or is unavailable.')
    d=d.loc[mask].copy().reset_index(drop=True)
    if len(d)<nmin:raise ValueError(f'Only {len(d)} films pass filters; minimum requested is {nmin}.')
    awards_col='win_score' if cfg.get('awards_metric')=='win' else 'nomination_score'
    weights=weights/weights.sum()
    d['selection_score']=weights[0]*d.box_office_score+weights[1]*d[awards_col]+weights[2]*d.lower_risk_score
    cost=d['acquisition_'+cfg.get('cost_basis','high')+'_2025_usd'].to_numpy()
    # Round costs upwards to cents and budget down, so rounding cannot permit overspend.
    cents=np.ceil(cost*100-1e-8);limit=np.floor(budget*100)
    rows=[np.ones(len(d)),cents/1e8];lower=[nmin,-np.inf];upper=[nmax,limit/1e8]
    cap=float(cfg.get('max_film_budget_share',1))
    if not 0<cap<=1:raise ValueError('Maximum per-film share must be in (0,1].')
    ub=(cents<=limit*cap).astype(float);lb=np.zeros(len(d))
    for i in d.index[d.imdb_id.isin(required)]:lb[i]=1
    if (lb>ub).any():raise ValueError('A required film exceeds the per-film spending cap.')
    risk_cap=float(cfg.get('max_mean_risk',1))
    rows.append(d.underperformance_probability.to_numpy()-risk_cap);lower.append(-np.inf);upper.append(0)
    quota=cfg.get('required_genre');qcount=int(cfg.get('required_genre_count',0))
    if quota and qcount:
        rows.append(d.genres.map(lambda x:int(quota in tokens(x))).to_numpy());lower.append(qcount);upper.append(np.inf)
    constraints=LinearConstraint(np.array(rows),np.array(lower),np.array(upper))
    r=milp(c=-d.selection_score.to_numpy(),integrality=np.ones(len(d)),bounds=Bounds(lb,ub),
           constraints=constraints,options={'time_limit':30,'mip_rel_gap':0})
    if r.status!=0 or r.x is None:
        if r.status==2:raise ValueError('No slate satisfies all constraints. Increase budget, reduce film count, or relax filters/risk cap.')
        raise RuntimeError('Solver did not prove an optimum: '+r.message)
    choice=np.rint(r.x).astype(int)
    lhs=np.array(rows)@choice
    if ((lhs<np.array(lower)-1e-7)|(lhs>np.array(upper)+1e-7)).any():raise RuntimeError('Constraint verification failed.')
    selected=d.loc[choice.astype(bool)].sort_values('selection_score',ascending=False).copy()
    if cents[choice.astype(bool)].sum()>limit:raise RuntimeError('Budget verification failed.')
    summary={'films':len(selected),'low_spend':selected.acquisition_low_2025_usd.sum(),
        'base_spend':selected.acquisition_base_2025_usd.sum(),'high_spend':selected.acquisition_high_2025_usd.sum(),
        'budget_used':selected['acquisition_'+cfg.get('cost_basis','high')+'_2025_usd'].sum(),
        'total_box_office_forecast':selected.predicted_box_office_2025_usd.sum(),
        'sum_nomination_probabilities':selected.nomination_probability.sum(),
        'sum_win_probabilities':selected.win_probability.sum(),
        'mean_underperformance_probability':selected.underperformance_probability.mean(),
        'selection_score':selected.selection_score.sum(),'eligible_after_filters':len(d),'solver_status':'optimal'}
    return selected,summary
