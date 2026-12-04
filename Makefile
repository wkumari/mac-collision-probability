# Simple makefile for running locally and deploying to Cloud Run

PROJECT ?= mac-collision-probability
REGION  ?= us-central1
SERVICE ?= default
PORT    ?= 8080
BUILD_SA ?= projects/$(PROJECT)/serviceAccounts/mac-collision-build@$(PROJECT).iam.gserviceaccount.com

DEFAULT: ;

.PHONY: test run deploy export

# Install dev deps first: pip install -r requirements-dev.txt
test:
	python -m pytest -v

# Run locally the same way Cloud Run does
run:
	gunicorn --bind :$(PORT) --workers 1 --threads 8 --timeout 0 --no-control-socket main:app

# Manual deploy (normally GitHub Actions deploys on push to master)
deploy:
	gcloud run deploy $(SERVICE) --source . \
		--project $(PROJECT) --region $(REGION) \
		--base-image python311 --automatic-updates \
		--build-service-account $(BUILD_SA)

# Refresh the service.yaml snapshot of the deployed config
export:
	gcloud run services describe $(SERVICE) --project $(PROJECT) --region $(REGION) \
		--format export > service.yaml
