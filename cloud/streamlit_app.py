"""Free Community Cloud entry point; renders the existing app unchanged."""
import hashlib
import os
from pathlib import Path
import runpy
import sys

APP = Path(__file__).resolve().parents[1] / 'app'
sys.path.insert(0, str(APP))
sys.path.insert(0, str(Path(__file__).resolve().parent))
for name in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS']:
    os.environ.setdefault(name, '1')
os.environ['FILMSLATE_LOW_MEMORY'] = '1'

import streamlit as st
from setup_runtime import initialize_runtime

st.set_page_config(page_title='FilmSlate.AI | Studio acquisition desk', page_icon=':material/movie:', layout='wide')


@st.cache_resource(show_spinner='Preparing FilmSlate. The first start may take several minutes to install its prediction environments.')
def ready_runtime(setup_fingerprint):
    return initialize_runtime()


fingerprint = hashlib.sha256(
    (APP / 'setup.py').read_bytes() + (APP / 'requirements.txt').read_bytes()
    + Path(__file__).with_name('setup_runtime.py').read_bytes()
    + Path(__file__).with_name('requirements.txt').read_bytes()
    + sys.version.encode()
).hexdigest()
try:
    ready_runtime(fingerprint)
except Exception as exc:
    st.error('FilmSlate setup did not complete. Open Manage app → Logs to inspect the setup error. No predictions have been generated.')
    with st.expander('Setup details'):
        st.exception(exc)
    st.stop()

runpy.run_path(str(APP / 'app.py'), run_name='__main__')
