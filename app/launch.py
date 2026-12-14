"""One-command local launcher; first run downloads pinned inference dependencies."""
import hashlib,json,os,subprocess,sys,venv
from pathlib import Path
ROOT=Path(__file__).resolve().parent
if sys.version_info[:2] not in [(3,12),(3,13)]:
    raise SystemExit('Use Python 3.12 or 3.13 for the pinned model environments.')
folder=ROOT/'.venv'
python=folder/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
if not python.exists():venv.EnvBuilder(with_pip=True).create(folder)
requirements=ROOT/'requirements.txt';marker=folder/'filmslate_ready.json'
hash_value=hashlib.sha256(requirements.read_bytes()).hexdigest()
if not marker.exists() or json.loads(marker.read_text()).get('hash')!=hash_value:
    subprocess.run([str(python),'-m','pip','install','-r',str(requirements)],check=True)
    marker.write_text(json.dumps({'hash':hash_value}))
subprocess.run([str(python),str(ROOT/'setup.py')],check=True,cwd=ROOT)
subprocess.run([str(python),'-m','streamlit','run',str(ROOT/'app.py'),'--server.address','127.0.0.1'],check=True,cwd=ROOT)
