FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 \
    NUMEXPR_NUM_THREADS=1 \
    PORT=10000

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/filmslate

# Dependency layers are rebuilt only when the dependency declarations change.
# setup.py installs the two sklearn versions in separate target directories.
COPY app/requirements.txt app/setup.py ./
RUN python -m pip install -r requirements.txt && python setup.py

COPY app/ ./

# Fail the image build if saved features/predictions or the Cannes workflow drift.
# This also bakes the verified text basis into the image for warm first inference.
RUN python -m unittest test_production test_brief_parser -v \
    && python verify_deployment.py --report deployment-verification.json \
    && useradd --uid 10001 --create-home filmslate \
    && chown -R filmslate:filmslate cache

USER filmslate
EXPOSE 10000
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD ["python", "healthcheck.py"]

# No pip, setup.py, venv creation, or Colab launcher runs at container startup.
CMD ["python", "start_production.py"]
