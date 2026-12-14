"""Install model-specific inference packages once; do not change saved estimators."""
from pathlib import Path
import sys,subprocess,json,shutil
ROOT=Path(__file__).parent
sets={'awards_risk':['scikit-learn==1.7.1','numpy==2.2.6','pandas==2.2.3','scipy==1.15.3','joblib==1.5.3','threadpoolctl==3.6.0'],
      'revenue':['scikit-learn==1.6.1','catboost==1.2.10','numpy==2.4.6','pandas==2.2.3','scipy==1.15.3','joblib==1.6.0','threadpoolctl==3.6.0']}
for name,requirements in sets.items():
    folder=ROOT/'environments'/name;marker=folder/'ready.json'
    if marker.exists() and json.loads(marker.read_text())==requirements:
        print('Already ready:',name);continue
    if folder.exists():shutil.rmtree(folder)
    folder.mkdir(parents=True)
    print('Installing:',name,flush=True)
    subprocess.run([sys.executable,'-m','pip','install','--upgrade','--target',str(folder),*requirements],check=True)
    marker.write_text(json.dumps(requirements))
print('Ready. Run: python -m streamlit run app.py')
