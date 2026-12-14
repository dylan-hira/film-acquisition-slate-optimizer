# FilmSlate on Render with Docker

**Current budget: $0. Paid hosting was declined.** The active free route is
[Streamlit Community Cloud](../cloud/README.md) on `feature/community-cloud`.
The Docker/Render material below is retained as an optional reference; it is not
permission to create a paid service. No Render service was created.

Deployment preparation is on `feature/render-docker`, based on the current GitHub
`main` after the FilmSlate integration merge. The UI, saved weights, preprocessing,
and optimizer are preserved. No service has been created by this preparation.

**Current verification boundary:** the production command, release gate, and real
browser workflows pass locally on Windows. Docker is not installed on this host,
so an actual Linux image build and the hosted URL remain unverified. Render's
ChatGPT connector is disabled by the workspace administrator; use only an approved
dashboard workflow. No connector restriction is changed or bypassed.

## What the deployment files do

- Root `Dockerfile`: Python 3.13 Linux image with `libgomp1`. Installs UI requirements
  and both model targets during image build, then copies the application. It does
  not use Colab or the local `launch.py` at runtime.
- `app/verify_deployment.py`: build-time release check. Verifies all three saved
  model hashes, text recovery over 15,170 rows, revenue parity over 1,314 saved
  predictions, and Cannes 2022 scoring/default optimization. A failure stops the
  build. It bakes the verified text basis into the image without changing weights.
- `app/start_production.py`: checks preinstalled dependency targets/cache, starts
  Streamlit on `0.0.0.0` and `$PORT` (default 10000), and never installs packages.
  CORS/XSRF protection stays enabled. Static serving and the agent API are disabled.
  Linux uses `exec` so the server receives shutdown signals directly.
- `app/healthcheck.py` and Docker `HEALTHCHECK`: test `/_stcore/health`. This is
  process health, not proof that scoring/optimization works.
- `.dockerignore`: includes only the application subtree, excluding generated
  Windows environments, caches, logs, uploads, validation exports, and secrets.
  The team's unrelated root datasets and Git history do not enter the image.
- `render.yaml.example`: schema-validated paid configuration example. It is
  deliberately not an automatically discovered `render.yaml`; do not apply it
  until the owner approves the cost. It declares no database or persistent disk.
- `scripts/verify_hosted.py`: real Playwright/Chromium verification against an
  owner-authorized URL, including the upload workflow. Development-only tooling;
  it is not installed in the production image.

Native numerical threads are limited to one per worker. This avoids oversubscribing
a small host without changing features, estimators, optimizer rules, or UI. Worker
start/finish events log script/environment, exit status, and duration to stdout;
candidate data, credentials, and full environment variables are not logged. Detailed
worker verification output remains in the app's existing expandable logs.

## Memory and cost assessment — December 14, 2026

Measured one workflow at a time on Windows, with production thread limits:

| Check | Sampled peak process-tree RSS |
| --- | ---: |
| Cold original text-basis recovery (build work) | 258.75 MiB |
| Saved-model/Cannes release gate, warm text cache | 516.62 MiB |
| Production server plus workers during included/uploaded browser flows | 679.47 MiB |

Samples are 100 ms apart and sum Windows process working sets, including workers.
Shared pages can be counted more than once. These are not Linux cgroup readings,
load tests, or a guarantee of capacity. Browser/client memory is excluded.

Render currently lists free 512 MB compute, paid 512 MB compute at $7/month,
and `1c-2g` (1 CPU, 2 GB) at $25/month. The Hobby workspace has a $0 base price,
separate from compute and applicable usage/taxes. [Current pricing](https://render.com/pricing)

The 512 MB choices have insufficient safety margin for this measured workload.
The paid 512 MB choice adds CPU rather than RAM. Recommend **one 2 GB `1c-2g`
service for an initial low-concurrency team demo**, subject to owner approval and
real Linux/hosted measurement. No autoscaling, disk, database, or paid workspace
upgrade is required by this configuration. Confirm the actual dashboard estimate
and usage/spend controls before creating anything. Larger uploads and simultaneous
scoring requests are untested; this is not a production capacity commitment.

Free services also sleep after 15 minutes of inactivity, may take about a minute
to wake, and have ephemeral filesystems and monthly allowances. A free deployment
could be an experiment but is not a realistic reliable demonstration route here.
[Free service limits](https://render.com/docs/free)

## Local Docker commands (when Docker is available)

From the repository root:

```bash
docker build --progress=plain -t filmslate:local .
docker run --rm -p 8503:10000 --memory=2g --name filmslate filmslate:local
```

Visit http://127.0.0.1:8503 and complete Cannes scoring/optimization. In another
terminal, inspect `docker logs filmslate`, `docker stats filmslate`, and
`docker inspect filmslate` for health. Inspect the build-time release report with:

```bash
docker exec filmslate cat /opt/filmslate/deployment-verification.json
```

These commands were **not run on the preparation host** because Docker is absent.
The Linux base and transitive dependency versions are not fully digest-locked;
the build gate must pass for each built image. Do not remove the parity gate or
substitute a newly fitted text basis to work around a failing build.

## Render dashboard configuration — reference, not permission to create

Proceed one action at a time with the owner. Obtain explicit paid-service approval
first. The owner has signed in to Render; no service creation is confirmed yet.

| Field | Value |
| --- | --- |
| Service | Web Service |
| Source | Git Provider: existing private repository `dylan-hira/film-acquisition-slate-optimizer` |
| Initial branch | `feature/render-docker` |
| Language/runtime | Docker |
| Root directory | Leave empty (repository root) |
| Dockerfile path | `./Dockerfile` |
| Docker context | `.` |
| Docker command override | Leave empty; image CMD is `python start_production.py` |
| Health check path | `/_stcore/health` |
| Port | `PORT=10000` (host may supply its own value) |
| Compute | `1c-2g` / legacy Standard, only after approval |
| Auto-deploy | On commit to the linked branch |
| Extra resources | None |

Use the Git provider connection for the private repository; do not make the
repository public or use a public image registry. Grant only the repository
access required by the approved workflow. Render can build from private repos
and keeps Docker images in its private registry. [Web services](https://render.com/docs/web-services),
[Docker builds](https://render.com/docs/docker)

Alternatively, an owner can create a Blueprint using `render.yaml.example` as the
custom Blueprint path, after reviewing and approving its paid plan. The manual
Web Service route avoids applying extra infrastructure. Do not do both.

No application API key is needed. Do not paste Render tokens, GitHub tokens,
secrets files, or deploy-hook URLs in chat or commit them. The public website is
shareable with anyone who can access its URL; the source repository remains
private. No team sign-in feature is added in this deployment change. Model files
are not exposed through a static-files route. Downloads already provided by the
app remain available. Uploads use temporary files; scenario state lives in the
browser session and is lost on restart/redeploy. Download results to keep them.

## Verify the real hosted URL after deployment

A green Render health check is not completion. Obtain the actual `https://...onrender.com`
URL, check deployment logs and the release report, then drive the real browser:

1. Select Cannes, 2022, all sections; score the lineup. Confirm 21 rows retained,
   20 fully scored, and Nostalgia explicitly unresolved.
2. Submit the default three-film/$10M/upper-price brief. Confirm Triangle of
   Sadness, Stars at Noon, and Forever Young, with assumed upper spending about
   $9.73M, and download results/settings.
3. Upload the same measured lineup IDs/titles and repeat real scoring and solving.
4. Exercise runtime edits and scenario comparison and inspect desktop/mobile.

The automated browser gate covers included scoring, predictions download,
default optimization, upload/rescoring/reoptimization, and mobile overflow:

```bash
python scripts/verify_hosted.py --url https://YOUR-ACTUAL-SERVICE.onrender.com
```

Run it from a development environment with Playwright and Chromium installed;
it does not need a Render API token. A custom local Chromium path can be supplied
with `--browser-executable`. Its report/screenshots/exports remain in ignored
`app/validation_runs/hosted`. Do not call a host verified until the full gate passes.

## Future updates and rollback

Push reviewed changes to the Render service's **linked branch** to trigger a new
Docker build and deploy. This is currently intended to be `feature/render-docker`.
After the team reviews and merges the deployment PR, change Render's linked branch
to `main` to make future main-branch updates deploy automatically. This task does
not merge into main. [Auto-deploy configuration](https://render.com/docs/blueprint-spec#autodeploytrigger)

When a build fails, inspect the dependency/parity error; preserve the working
deployment and saved weights. When a deploy fails, inspect stdout/stderr and host
memory metrics. Use Render's deploy history to roll back to a previously verified
commit. Health checks must be followed by another full browser run after changes
to dependencies, inference, or deployment configuration.

Historical model overlap, full-corpus text-feature leakage, acquisition-time data
limitations, and hypothetical acquisition prices remain unchanged. Hosting and
successful execution do not validate forecasting accuracy or market prices.
