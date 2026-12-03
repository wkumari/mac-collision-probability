# Simple makefile for running locally and deploying to Cloud Run

PROJECT ?= mac-collision-probability
REGION  ?= us-central1
SERVICE ?= default
PORT    ?= 8080

DEFAULT: ;

.PHONY: test deploy export

# Run locally the same way Cloud Run does (requires: pip install -r requirements.txt)
test:
	gunicorn --bind :$(PORT) --workers 1 --threads 8 --timeout 0 --no-control-socket main:app

deploy:
	gcloud run deploy $(SERVICE) --source . \
		--project $(PROJECT) --region $(REGION) \
		--base-image python311 --automatic-updates

# Refresh the service.yaml snapshot of the deployed config
export:
	gcloud run services describe $(SERVICE) --project $(PROJECT) --region $(REGION) \
		--format export > service.yaml
