# MAC Collision Probability

This is a small program that calculates the probability of collisions if
multiple stations each choose a MAC address at random (the
[Birthday problem](https://en.wikipedia.org/wiki/Birthday_problem) applied to
randomized MAC addresses).

It's a small Flask app. The calculation runs client-side in
`static/js/app.js`, and the server also has an optional JSON API.

It used to run on Google App Engine (Standard, `python311`). It now runs on
**Google Cloud Run**.

## Layout

| Path                 | Purpose                                              |
| -------------------- | ---------------------------------------------------- |
| `main.py`            | Flask app (`main:app`)                               |
| `templates/`         | HTML template for the UI                             |
| `static/`            | CSS and JavaScript (client-side calculation + chart) |
| `requirements.txt`   | Python dependencies (Flask, gunicorn)                |
| `Procfile`           | Container entrypoint used by the buildpack           |
| `Makefile`           | `make test` / `make deploy`                          |
| `service.yaml`       | Snapshot of the deployed Cloud Run service config    |

## Running locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py            # http://localhost:8082 (Flask dev server, debug on)
```

To run it the way Cloud Run does (gunicorn on `$PORT`, same flags as the
`Procfile`):

```bash
make test                 # http://localhost:8080
```

## API

```bash
curl -X POST -H 'Content-Type: application/json' \
     -d '{"bits": 32, "stations": 2000}' \
     https://<service-url>/calculate
```

```json
{"bits": 32, "stations": 2000, "probability": 0.000465..., "one_in": 2149.05...}
```

## Deploying to Cloud Run

| Setting  | Value                       |
| -------- | --------------------------- |
| Project  | `mac-collision-probability` |
| Region   | `us-central1`               |
| Service  | `default`                   |
| URL      | https://default-397629368348.us-central1.run.app |
| Custom domain | https://mac-collision-probability.owl-stretching-time.com (**not mapped yet**: waiting on domain verification, see below) |

To deploy from source (built with Google Cloud buildpacks, with automatic base
image updates):

```bash
make deploy
# which runs:
gcloud run deploy default --source . \
    --project mac-collision-probability --region us-central1 \
    --base-image python311 --automatic-updates
```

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

Existing service settings carry over between source deploys. The current ones:

- `maxScale: 1`, `minScale: 0` (scales to zero, like App Engine
  `basic_scaling` with `max_instances: 1`)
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
image. Deploy with `make deploy`, then refresh the snapshot:

```bash
make export
# which runs:
gcloud run services describe default --region us-central1 --format export > service.yaml
```

## Legacy App Engine

The App Engine app (`mac-collision-probability.appspot.com`) has been shut
down:

- The app is disabled and its only version is stopped. An App Engine app
  can't be deleted without deleting the whole project.
- The App Engine domain mapping and its managed certificate are deleted. To
  map the custom domain to Cloud Run, first verify ownership
  (`gcloud domains verify owl-stretching-time.com`), then run:

  ```bash
  gcloud beta run domain-mappings create --service default \
      --domain mac-collision-probability.owl-stretching-time.com --region us-central1
  ```

  The existing DNS A records (216.239.{32,34,36,38}.21) are the ones Cloud
  Run expects.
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
