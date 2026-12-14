"""Initialize the existing isolated model targets on a free non-Docker host.

No fitted assets or preprocessing are changed. setup.py retains its pinned
requirements and ready markers; initialization is cached by the Streamlit entry.
"""
import json
import os
from pathlib import Path
import subprocess
import sys

APP = Path(__file__).resolve().parents[1] / 'app'
VERSIONS = {'awards_risk': '1.7.1', 'revenue': '1.6.1'}


def initialize_runtime(app=APP):
    if sys.version_info[:2] != (3, 13):
        raise RuntimeError('Select Python 3.13 in Community Cloud Advanced settings before deploying.')
    env = os.environ.copy()
    env.pop('PYTHONPATH', None)
    env.update(PIP_NO_CACHE_DIR='1', PIP_DISABLE_PIP_VERSION_CHECK='1')
    # Install only absent/changed targets: setup.py itself checks exact pin lists.
    subprocess.run([sys.executable, str(app / 'setup.py')], cwd=app, env=env, check=True, timeout=1200)
    versions = {}
    for name, expected in VERSIONS.items():
        target = app / 'environments' / name
        if not (target / 'ready.json').is_file() or not (target / 'sklearn/__init__.py').is_file():
            raise RuntimeError(f'The isolated {name} environment is incomplete. Check Cloud setup logs.')
        code = 'import sys; sys.path.insert(0,sys.argv[1]); import sklearn; print(sklearn.__version__)'
        probe = subprocess.run([sys.executable, '-s', '-c', code, str(target)],
                               cwd=app, env=env, capture_output=True, text=True, check=True, timeout=90)
        actual = probe.stdout.strip()
        if actual != expected:
            raise RuntimeError(f'{name} must use scikit-learn {expected}; received {actual}.')
        versions[name] = actual
    print('FilmSlate isolated environments ready:', json.dumps(versions), flush=True)
    return versions
