# MAC Collision Probability

This is a small program that calculates the probability of collisions if
multiple stations each choose a MAC address at random (the
[Birthday problem](https://en.wikipedia.org/wiki/Birthday_problem) applied to
randomized MAC addresses).

It's a small Flask app. The calculation runs client-side in
`static/js/app.js`, and the server also has an optional JSON API.

It used to run on Google App Engine (Standard, `python311`). It now runs on
**Google Cloud Run**, at https://mac-collision-probability.owl-stretching-time.com.

## Layout

| Path                       | Purpose                                              |
| -------------------------- | ---------------------------------------------------- |
| `main.py`                  | Flask app (`main:app`): UI, `/calculate` API, security headers |
| `templates/`               | HTML template for the UI                             |
| `static/`                  | CSS and JavaScript (client-side calculation + chart) |
| `static/js/vendor/`        | Vendored Chart.js 4.6.2 (MIT, see `chart-LICENSE.md`) |
| `tests/`                   | pytest tests                                         |
| `requirements.txt`         | Runtime dependencies (Flask, gunicorn)               |
| `requirements-dev.txt`     | Runtime + test dependencies (pytest)                 |
| `Procfile`                 | Container entrypoint used by the buildpack           |
| `Makefile`                 | `make test` / `make run` / `make deploy` / `make export` |
| `.github/workflows/ci.yml` | GitHub Actions: test, then deploy on push to `master` |
| `service.yaml`             | Snapshot of the deployed Cloud Run service config    |

## The math

For `N = 2^bits` possible addresses and `k` stations, the probability of at
least one collision is

```
p = 1 - (1 - 1/N)^(k(k-1)/2)
```

Both the browser (`static/js/app.js`) and the API (`main.py`) compute this
as `-expm1(pairs * log1p(-1/N))`, which stays accurate when `p` is tiny.

## Running locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
make test                 # run the tests
python main.py            # http://127.0.0.1:8082 (Flask dev server, debug on)
make run                  # http://localhost:8080 (gunicorn, same flags as the Procfile)
```

## API

```bash
curl -X POST -H 'Content-Type: application/json' \
     -d '{"bits": 32, "stations": 2000}' \
     https://mac-collision-probability.owl-stretching-time.com/calculate
```

```json
{"bits": 32, "stations": 2000, "probability": 0.000465..., "one_in": 2149.05...}
```

| Field      | Range      | Default |
| ---------- | ---------- | ------- |
| `bits`     | 1–48       | 32      |
| `stations` | 2–100000   | 2000    |

Integers or numeric strings are accepted. Out-of-range values, non-integers
and bodies that aren't a JSON object get a `400` with `{"error": "..."}`.

## Security

- Every response sets `Content-Security-Policy` (scripts only from this
  site; styles from this site and Google Fonts), `Strict-Transport-Security`,
  `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` and
  `Permissions-Policy`.
- Chart.js is served from `static/` rather than a CDN. The copy was checked
  against the npm registry's integrity hash for `chart.js@4.6.2`. To upgrade,
  replace the file, update the `<script>` tag in `templates/index.html`, and
  update the test in `tests/test_main.py`.
- The Flask dev server (`python main.py`) only listens on `127.0.0.1`, because
  debug mode exposes an interactive debugger.

## Deploying to Cloud Run

| Setting       | Value                       |
| ------------- | --------------------------- |
| Project       | `mac-collision-probability` |
| Region        | `us-central1`               |
| Service       | `default`                   |
| URL           | https://default-397629368348.us-central1.run.app |
| Custom domain | https://mac-collision-probability.owl-stretching-time.com (Cloud Run domain mapping, Google-managed certificate) |

### Automatic (GitHub Actions)

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs the tests on
every push and pull request. When a push to `master` passes, it deploys to
Cloud Run and smoke-tests the new revision.

GitHub signs in to Google Cloud with **Workload Identity Federation**, so no
service account keys are stored anywhere:

- Pool `github` / provider `github-oidc` only accepts tokens from
  `wkumari/mac-collision-probability` on `refs/heads/master`.
- That identity can impersonate the `mac-collision-deployer` service account,
  which has `roles/run.sourceDeveloper` and `roles/logging.viewer`, and can
  act as the build and runtime service accounts.
- The job uses the `production` GitHub environment, where you can add
  required reviewers if you want manual approval.

### Manual

```bash
make deploy
# which runs:
gcloud run deploy default --source . \
    --project mac-collision-probability --region us-central1 \
    --base-image python311 --automatic-updates \
    --build-service-account projects/mac-collision-probability/serviceAccounts/mac-collision-build@mac-collision-probability.iam.gserviceaccount.com
```

### How it's built and run

There's no `Dockerfile`. The Google Cloud Python buildpack installs
`requirements.txt` and starts the container using the `Procfile`:

```
gunicorn --bind :$PORT --workers 1 --threads 8 --timeout 0 --no-control-socket main:app
```

- One worker with 8 threads, so a single instance can serve the
  `containerConcurrency: 10` concurrent requests Cloud Run sends it.
- `--timeout 0` turns off gunicorn's worker timeout. Cloud Run enforces the
  request timeout instead.
- `--no-control-socket` turns off the gunicorn 24+ control socket, which isn't
  needed in a container.

Builds run in Cloud Build as `mac-collision-build`, which only has
`roles/run.builder`. (The Compute Engine default service account no longer
has Editor.)

### Service settings

Existing service settings carry over between source deploys. The current ones:

- `maxScale: 1`, `minScale: 0` (scales to zero)
- 1 vCPU, 512 MiB, `containerConcurrency: 10`
- CPU is only allocated while handling requests (request-based billing)
- Request timeout: 300s
- Unauthenticated access allowed (public)
- Runs as a dedicated service account with **no IAM roles**:
  `mac-collision-run@mac-collision-probability.iam.gserviceaccount.com`.
  The app doesn't call any Google APIs. If that changes, grant this account
  only the roles it needs.

To change one of these, pass the flag once on a deploy (for example
`gcloud run deploy default --source . --region us-central1 --timeout 60`) or
use `gcloud run services update`, then refresh `service.yaml` (see below).

### About `service.yaml`

`service.yaml` is a snapshot of the deployed service configuration. It's handy
for reviewing changes in git. **It pins a specific image digest**, so running
`gcloud run services replace service.yaml` would roll the service back to that
image. After a deploy, refresh the snapshot:

```bash
make export
```

## Project housekeeping

- **Old images and sources:** the `cloud-run-source-deploy` Artifact Registry
  repo keeps the 5 most recent images and deletes anything older than 7 days.
  The `run-sources-mac-collision-probability-us-central1` bucket deletes
  uploaded sources after 30 days.
- **Budget:** a \$10/month budget on the billing account (scoped to this
  project) emails billing admins at 50%, 90% and 100% of actual spend, and at
  100% of forecast spend.
- **APIs:** unused APIs that came with the project's defaults (BigQuery, GKE,
  Dataplex, Container Registry, and others) have been disabled. If something
  new needs one, enable it with `gcloud services enable`.

## Legacy App Engine

The App Engine app (`mac-collision-probability.appspot.com`) has been shut
down:

- The app is disabled and its only version is stopped. An App Engine app
  can't be deleted without deleting the whole project.
- The App Engine domain mapping and its managed certificate are deleted. The
  custom domain is mapped to Cloud Run instead
  (`gcloud beta run domain-mappings describe --domain mac-collision-probability.owl-stretching-time.com --region us-central1`).
- The `gae-standard` Artifact Registry repo and the
  `mac-collision-probability.appspot.com` and
  `staging.mac-collision-probability.appspot.com` buckets are deleted.
- The App Engine default service account
  (`mac-collision-probability@appspot.gserviceaccount.com`) no longer has the
  Editor role and is disabled.
- The App Engine Admin API (`appengine.googleapis.com`) is disabled.

`app.yaml`, `appengine_config.py` and the vendored `lib/` directory have been
removed (they're still in git history). `dev_appserver.py` and
`gcloud app deploy` are no longer used.
