"""Process health only. A successful check does not establish working inference."""
import os
from urllib.request import urlopen


def check_health():
    port = int(os.environ.get('PORT', '10000'))
    with urlopen(f'http://127.0.0.1:{port}/_stcore/health', timeout=5) as response:
        if response.status != 200 or response.read().strip() != b'ok':
            raise RuntimeError('Streamlit health check failed.')


if __name__ == '__main__':
    check_health()
