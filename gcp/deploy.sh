#!/usr/bin/env bash
# Deploys the public app to Google Cloud Run: the first time and for every
# update. Run it in Cloud Shell (https://shell.cloud.google.com), from an
# up-to-date copy of the repo, in a project that holds only this app:
#   gcloud config set project YOUR_PROJECT_ID
#   ./gcp/deploy.sh
set -euo pipefail
cd "$(dirname "$0")/.."

REGION=us-central1
SERVICE=heb-brain-games  # also the start of its web address
PROJECT_ID="$(gcloud config get-value project 2>/dev/null)"
[[ -n "$PROJECT_ID" ]] || { echo "Run first: gcloud config set project YOUR_PROJECT_ID"; exit 1; }

# First the spending protection: if it fails, the app isn't deployed. The
# kill switch is the last thing it creates, so if that's there, all of it is.
if [[ "$(gcloud functions describe budget-killswitch --gen2 --region="$REGION" --format='value(state)' 2>/dev/null)" != ACTIVE ]]; then
    ./gcp/setup_budget.sh
fi

# The app's own account, with no permissions at all.
SA="simon-runtime@$PROJECT_ID.iam.gserviceaccount.com"
if ! gcloud iam service-accounts describe "$SA" >/dev/null 2>&1; then
    gcloud iam service-accounts create simon-runtime --display-name="The app (Cloud Run)"
    sleep 15  # a new account takes a moment to be usable
fi

# One server at most: it limits the cost, and a game in progress lives in
# the server's memory, so a reconnecting player must reach the same one.
# 3600 s is the longest a connection may stay open.
gcloud run deploy "$SERVICE" --source=. --quiet \
    --region="$REGION" \
    --service-account="$SA" \
    --min-instances=0 --max-instances=1 \
    --cpu=1 --memory=512Mi --cpu-boost \
    --concurrency=200 --timeout=3600 \
    --update-env-vars=APP_MODE=public \
    --allow-unauthenticated

# Old versions' images would slowly fill the free storage: keep the last two.
gcloud artifacts repositories set-cleanup-policies cloud-run-source-deploy \
    --location="$REGION" --policy=gcp/artifact-cleanup-policy.json --no-dry-run >/dev/null ||
    echo "!! Could not set the image cleanup; the app itself is deployed."

echo
echo "The app is at: $(gcloud run services describe "$SERVICE" --region="$REGION" --format='value(status.url)')"
