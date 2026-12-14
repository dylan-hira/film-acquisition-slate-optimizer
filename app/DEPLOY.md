# Run the integrated app; hosting is not deployed

FilmSlate.AI is integrated into the existing
`dylan-hira/film-acquisition-slate-optimizer` repository under `app/`. The team's
root datasets, notebooks, preparation scripts, and other files are preserved.
No new GitHub repository, cloud service, paid resource, or deployment is created
by these instructions.

## Local startup

1. Install Python 3.13. Python 3.14 is unsupported. Python 3.12 is accepted by the
   launcher but was not tested in the recorded Windows check.
2. Open a terminal in the repository and run `cd app`.
3. Run `python launch.py` using Python 3.13. On Windows, `py -3.13 launch.py`
   selects a registered Python 3.13 installation explicitly.
4. Leave the terminal open and visit http://127.0.0.1:8501.
5. Choose Cannes, 2022, All listed sections; run predictions, review the coverage,
   edit the acquisition brief, and find an optimal slate.
6. For later starts, `Run_FilmSlate.bat` can reuse the installed `app/.venv`.

The first launch needs network access to install dependencies. `launch.py` creates
the UI environment in `.venv`. `setup.py` installs separate dependency targets in
`environments/awards_risk` and `environments/revenue`; worker subprocesses prepend
their assigned target. Awards/risk requires scikit-learn 1.7.1 and revenue requires
1.6.1. Keep these targets isolated. Do not commit generated environments or copy
them between computers or operating systems.

The runtime requires writable temporary and `cache/` storage, subprocess support,
CPU/memory for two concurrent inference workers, and the complete bundled assets.
Workers currently have a 900-second timeout. No external metadata API or LLM is
needed; the brief translator is offline and manual controls remain available.

## Validation

From `app/`, with setup complete and the local server running:

```powershell
.\.venv\Scripts\python.exe validate_local.py
.\.venv\Scripts\python.exe -m unittest test_brief_parser test_ux -v
```

Run validation first on a fresh checkout: the UI tests reuse its actual Cannes
prediction rows instead of fabricated forecasts. Validation exports, logs,
screenshots, caches, and temporary uploads are ignored by Git.

For an alternative port, set `STREAMLIT_SERVER_PORT` before running `launch.py`.
Set `FILMSLATE_TEST_BASE_URL` to that local URL before running `validate_local.py`.
The integration check uses port 8502 so the original working app remains on 8501.

## Private team repository

Use the existing repository; do not create another repository for this app.
The integration intentionally tracks the required `app/data/`, `app/models/`, and
`app/revenue/` inference assets. Existing root `data/` files serve the team's
separate database preparation pipeline and are unchanged.

Confirm the remote repository is private before pushing the bundled assets.
Never make data/models public without the owner's permission. Credentials belong
in environment variables or `.streamlit/secrets.toml`, not in commits. The earlier
standalone copy excluded assets by default; this integration updates those rules
because the owner explicitly requested the full application bundle in the existing
repository. Workspace administrator restrictions still apply. A local GitHub
Desktop checkout does not itself establish command-line push access.

## Docker readiness

No Dockerfile or verified container build is included yet, and Docker is unavailable
on the integration host's command path. The Python/subprocess backend is a candidate
for one Docker container, but Docker readiness is **not verified**.

A subsequent Docker task needs to select a Python 3.13 Linux base, install any
required native libraries, install both pinned dependency targets during the image
build, provide writable cache/temp storage, bind Streamlit to `0.0.0.0` and the
host's port, and rerun text recovery, revenue parity, and Cannes scoring/optimization
inside the container. Measure memory, cold-start time, and concurrent usage before
choosing hosting resources. A hosted team app also needs authentication: private
source code does not make a web app private. No authentication is implemented here.

Saved model overlap, full-corpus text-feature leakage, current metadata timing
limitations, and acquisition-price assumptions remain. Local execution checks
establish neither predictive accuracy nor validated market prices. See
`../docs/FILMSLATE_INTEGRATION.md`, `VALIDATION.json`, and `UX_VALIDATION.md`.
