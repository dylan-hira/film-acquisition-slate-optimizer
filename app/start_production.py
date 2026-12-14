"""Start preinstalled Streamlit on the host's port; never install at startup."""
import json
import logging
import os
from pathlib import Path
import sys
import subprocess

ROOT = Path(__file__).resolve().parent


def production_command(root=ROOT, environ=None):
    env = os.environ if environ is None else environ
    raw_port = env.get('PORT', '10000')
    try:
        port = int(raw_port)
    except (TypeError, ValueError):
        raise ValueError('PORT must be an integer between 1 and 65535.') from None
    if not 1 <= port <= 65535:
        raise ValueError('PORT must be an integer between 1 and 65535.')
    for name, version in [('awards_risk', '1.7.1'), ('revenue', '1.6.1')]:
        target = root / 'environments' / name
        marker = target / 'ready.json'
        if not marker.is_file() or not (target / 'sklearn/__init__.py').is_file():
            raise RuntimeError(f'Missing preinstalled {name} target. Rebuild the image; startup never installs packages.')
        if f'scikit-learn=={version}' not in json.loads(marker.read_text(encoding='utf-8')):
            raise RuntimeError(f'Wrong {name} dependency target. Rebuild the image.')
    if not (root / 'cache/original_text_basis.joblib').is_file():
        raise RuntimeError('Missing verified text cache. Run verify_deployment.py during the image build.')
    return [sys.executable, '-m', 'streamlit', 'run', str(root / 'app.py'),
            '--server.address=0.0.0.0', f'--server.port={port}',
            '--server.headless=true', '--server.fileWatcherType=none',
            '--server.enableCORS=true', '--server.enableXsrfProtection=true',
            '--server.enableStaticServing=false', '--server.enableAgentApi=false',
            '--browser.gatherUsageStats=false']


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, stream=sys.stdout,
                        format='%(asctime)s %(levelname)s %(message)s')
    command = production_command()
    os.chdir(ROOT)
    # Apply the same CPU-thread limits in Docker and direct production-mode tests.
    for name in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS']:
        os.environ.setdefault(name, '1')
    logging.info('Starting FilmSlate on 0.0.0.0:%s with preinstalled inference targets', os.environ.get('PORT', '10000'))
    sys.stdout.flush()
    if os.name == 'nt':
        # Windows CRT exec argument parsing loses spaces in this workspace path.
        # Linux containers use exec below so Streamlit receives signals directly.
        raise SystemExit(subprocess.call(command))
    os.execv(sys.executable, command)
