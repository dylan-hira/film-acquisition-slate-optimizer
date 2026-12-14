# Free hosting: Streamlit Community Cloud

The owner declined paid hosting. The approved budget is **$0**. No Render service
was created, and no paid service, trial requiring billing, or automatic upgrade
is part of this route. Docker preparation remains on its separate branch as an
optional future reference.

## Deployment form

Use [Streamlit Community Cloud](https://share.streamlit.io), not Streamlit in
Snowflake or a paid Render service. The owner has signed in and opened Create app.

| Field | Value |
| --- | --- |
| Repository | `dylan-hira/film-acquisition-slate-optimizer` |
| Branch | `feature/community-cloud` |
| Main file path | `cloud/streamlit_app.py` |
| Advanced settings → Python | **3.13** |
| Secrets | Leave empty; no application API key is needed |
| App URL | Accept the generated URL initially |

If the private repository does not appear, grant Community Cloud the required
private-repository access through the approved GitHub connection. Do not make
the repository public. Source privacy and app-viewer privacy are separate:
Community Cloud can host an app from a private repository and later make only
the running app public, or keep it private for selected viewers.
[GitHub connection](https://docs.streamlit.io/deploy/streamlit-community-cloud/get-started/connect-your-github-account),
[app sharing](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app)

In chat, guide the owner one action at a time. After selecting Python 3.13, deploy
the free app and obtain its real URL. Do not claim deployment or live prediction
success merely because the server responds. See the hosted verification below.

## Why this differs from Docker

Community Cloud manages its Python environment and does not run the Dockerfile.
`cloud/requirements.txt` installs the existing UI pins plus pip; root
`packages.txt` declares the Linux OpenMP library. Root `.streamlit/config.toml`
reuses the existing app theme.

The entry point runs the original pinned `app/setup.py` once per application
process through `st.cache_resource`. The installer reuses exact-pin ready markers
when targets exist and installs them when absent/changed. It checks each target
in a separate clean Python process: awards/risk must load scikit-learn 1.7.1 and
revenue must load 1.6.1. It never combines them in the UI environment.

Initial setup can take several minutes. If the host replaces the runtime or
clears local files, dependencies may need installation again. Ordinary widget
reruns reuse cached initialization. Unlike the optional Docker route, these
isolated targets cannot be baked into an image on this free host.

After setup, `runpy` executes the existing `app/app.py`; its interface, saved
estimators, feature transforms, and optimizer remain unchanged. Text recovery
still must pass its all-row stored-feature check before use. New-slate synopsis
features still use the recovered transform rather than fitting on the candidates.

## Lower-memory scheduling

This entry sets `FILMSLATE_LOW_MEMORY=1` and numerical thread limits to 1. In this
mode, backend scoring requests queue through a shared lock and the two scoring
workers run sequentially. Each still uses its own pinned environment; merge
order and prediction/optimizer calculations are unchanged. The normal app and
Docker mode retain their original parallel behavior unless this flag is set.

Local tests with already-installed targets measured about **596.12 MiB** peak
summed Windows RSS for the free entry point plus workers, compared with 679.47 MiB
for the earlier parallel production-mode probe. Browser memory is excluded;
shared pages can be counted more than once. This is not a Linux cgroup reading.

Community Cloud's documented resource range is approximate, dated February 2024,
and may change without notice. It lists roughly 690 MB–2.7 GB of RAM and variable
CPU. Do not assume every app receives the maximum. Apps can sleep or hit resource
limits. This free route is a realistic candidate to test, not an uptime/capacity
guarantee. [Resource limits](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app)

If the live app exceeds limits, keep it free: inspect logs, reduce overlapping
work or request educational resource support through the host's normal process.
Do not silently switch to paid hosting or change model weights/feature basis.

## Actual verification completed locally

- 21 unittest tests pass, including setup-version guards, request serialization,
  lock release after failure, runtime constraints, brief review, and comparisons.
- Low-memory mode passes Cannes 2022 with real isolated workers: 21 rows retained,
  20 fully scored, unchanged expected optimum and saved model hashes; text and
  revenue saved-prediction parity pass.
- The exact Cloud entry point passes Chromium desktop/mobile tests through
  included scoring, predictions download, optimization, CSV upload, rescoring,
  and optimization again. No browser JavaScript errors or page overflow observed.
- Warm initialization ran once across those browser reruns, and version probes
  confirmed both isolated scikit-learn versions. Local tests reused installed
  targets; Linux first-install behavior on Community Cloud remains unverified.
- Type checks pass for the Cloud entry/setup and backend.

Evidence is in `../docs/validation/filmslate-community-cloud-windows.json`.
An additional **genuine cold-start check** used a separate fresh checkout with
neither model target nor text cache present. It downloaded and installed both
targets, recovered/verified the 15,170-row text basis, and passed included Cannes
and uploaded-CSV scoring/optimization in the actual browser. First controls took
160.13 seconds; the full cold test peaked at 580.57 MiB summed Windows RSS.
Initialization occurred once across browser reruns. The managed UI packages were
already installed, matching the host's build/install phase before app execution.
All 21 prediction rows/statuses were compared to the original parallel run;
differences were zero for box office/risk and at floating-point precision for
awards. Model hashes and the expected optimum were unchanged. See
`../docs/validation/filmslate-community-cloud-cold-windows.json` for exact values.

The hosted browser workflow subsequently passed on the real Community Cloud URL:
https://appapppy-fwkwwtyfb79xx9jxnays8y.streamlit.app/ . Included Cannes scoring,
default optimization, uploaded Cannes IDs with rescoring/optimization, and mobile
layout all passed with no JavaScript errors. Downloaded predictions match the
local baseline with relative/absolute tolerances of 1e-12; all 21 row statuses
match exactly. See
`../docs/validation/filmslate-community-cloud-hosted.json`. Hosted memory,
concurrent-user capacity, and a forced host rebuild/cold restart remain unmeasured.

Existing historical overlap,
full-corpus text leakage, missing metadata, and price-assumption limitations
remain; execution checks do not establish predictive accuracy.

There is no existing `cloud.py` file to replace. Use the explicit entry path
`cloud/streamlit_app.py`. The written-brief interface has been removed in favor
of manual requirements. Results prioritize acquisition spend, forecast box
office, and gross-based ROI. No paid natural-language client or API call is
present, and no API secret is required. The model text transforms are preserved.

## Verify the actual hosted URL

After the free app starts, verify included Cannes 2022 through scoring and the
default three-film optimization, then test uploaded film IDs. The expected default
slate is Triangle of Sadness, Stars at Noon, and Forever Young, with a hypothetical
upper acquisition total near $9.73M. Nostalgia remains explicitly unscored.

The owner may initially see a private app. For external automated browser
verification, only the app needs to be publicly viewable; the repository must
remain private. Do not request passwords, authentication cookies, or tokens in
chat. If public app access is not desired, record any owner-performed private-app
test as owner-reported rather than claiming an automated browser run occurred.

From a development environment with Playwright/Chromium installed:

```bash
python scripts/verify_hosted.py --url https://ACTUAL-APP.streamlit.app
```

The script saves its report, downloaded predictions, and screenshots in ignored
`app/validation_runs/hosted`. A green health check alone is insufficient.

## Future updates

Push reviewed changes to `feature/community-cloud`, the branch configured for
this deployment, and Community Cloud checks and updates from that branch. After
team review/merge, repoint or redeploy the app to `main` if that should become the
shared release branch. This task does not merge branches automatically.
Keep Python 3.13 selected and retain both model dependency pins. Ordinary app
updates do not require another hosting account or paid resource.
