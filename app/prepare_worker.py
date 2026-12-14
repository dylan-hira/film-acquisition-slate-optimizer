import sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
import pandas as pd,joblib,json,numpy as np
from feature_pipeline import raw_features,recover_text
root=Path(__file__).parent
raw=pd.read_csv(sys.argv[2],low_memory=False)
if 'Movie ID' not in raw:raw['Movie ID']='uploaded_'+raw['_feature_key'].astype(str)
reference=pd.read_csv(root/'data/film_features_v2.csv',low_memory=False)
awards=joblib.load(root/'models/awards_model.joblib');risk=joblib.load(root/'models/risk_model.joblib')
bundle=recover_text(reference,root/'cache/original_text_basis.joblib')
rebuilt=raw_features(raw,[c for c in risk['features'] if c.startswith('kw_')],
    [c for c in risk['features'] if c.startswith('genre_')],bundle)
# Restore exact saved engineered rows for ID-only cached lookups. User metadata
# overrides are always rebuilt through the raw adapter.
lookup=reference.set_index(reference['imdb_id'].astype(str))
for i,row in raw.iterrows():
    if row.get('_reuse_cached',False) in [True,'True',1,'1'] and str(row.get('imdb_id')) in lookup.index:
        original=lookup.loc[str(row.imdb_id)]
        for c in reference.columns:rebuilt.loc[i,c]=original[c]
        rebuilt.loc[i,'feature_preparation']='existing_engineered_features'
        rebuilt.loc[i,'budget_used_estimate']=False
    rebuilt.loc[i,'_feature_key']=str(row['_feature_key'])
    rebuilt.loc[i,'festival_year_for_demo']=row['festival_year_for_demo']
    if pd.isna(rebuilt.loc[i,'Movie ID']):rebuilt.loc[i,'Movie ID']='uploaded_'+str(row['_feature_key'])
rebuilt.to_csv(sys.argv[3],index=False)
print(json.dumps({k:v for k,v in bundle.items() if k not in ['vectorizer','svd']},indent=2))
