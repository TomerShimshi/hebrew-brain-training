#!/usr/bin/env bash
# Spending protection, run by deploy.sh before the first deploy: a
# monthly budget that emails you, and a kill switch that takes the whole
# project offline (by disabling its billing) once the budget is reached.
# Safe to re-run, e.g. to change the budget:
#   BUDGET_AMOUNT=20 ./gcp/setup_budget.sh
# The amount is in the billing account's currency (first time: 1 USD / 4 ILS;
# later runs keep the current one).
# KILLSWITCH_DRY_RUN=true only logs what the switch would do (see README).
#
# The project must hold nothing but this app: the switch stops all of it.
set -euo pipefail
cd "$(dirname "$0")"

REGION=us-central1
SERVICE=simon-public
TOPIC=budget-alerts
FN=budget-killswitch
DRY_RUN="${KILLSWITCH_DRY_RUN:-false}"

PROJECT_ID="$(gcloud config get-value project 2>/dev/null)"
[[ -n "$PROJECT_ID" ]] || { echo "Run first: gcloud config set project YOUR_PROJECT_ID"; exit 1; }

retry() {  # a new API, account or role can be refused for the first minutes
    local try
    for try in 1 2 3 4 5; do
        "$@" && return 0
        echo "   not ready yet, trying again in 30 s"
        sleep 30
    done
    "$@"
}

BILLING_ACCOUNT="$(gcloud billing projects describe "$PROJECT_ID" --format='value(billingAccountName)')"
BILLING_ACCOUNT="${BILLING_ACCOUNT#billingAccounts/}"
[[ -n "$BILLING_ACCOUNT" ]] || { echo "Link billing first: https://console.cloud.google.com/billing/linkedaccount?project=$PROJECT_ID"; exit 1; }
echo ">> Enabling APIs..."
gcloud services enable \
    compute.googleapis.com run.googleapis.com cloudfunctions.googleapis.com \
    cloudbuild.googleapis.com artifactregistry.googleapis.com \
    eventarc.googleapis.com pubsub.googleapis.com logging.googleapis.com \
    billingbudgets.googleapis.com cloudbilling.googleapis.com \
    cloudresourcemanager.googleapis.com

echo ">> Checking that nothing else runs in $PROJECT_ID..."
SERVICES="$(retry gcloud run services list --format='value(metadata.name)')"
OTHERS="$(grep -vxE "$FN|$SERVICE" <<<"$SERVICES" || true)"
if [[ -n "$OTHERS" ]]; then
    echo "!! $PROJECT_ID also runs: $OTHERS"
    echo "!! The kill switch would take that down too. Use a new project just for this app."
    exit 1
fi

echo ">> Accounts and permissions..."
SA="$FN@$PROJECT_ID.iam.gserviceaccount.com"
gcloud iam service-accounts describe "$SA" >/dev/null 2>&1 ||
    gcloud iam service-accounts create "$FN" --display-name="Budget kill switch"
# On this project only: read its billing state, unlink it, receive the events.
for ROLE in roles/browser roles/billing.projectManager roles/run.invoker roles/eventarc.eventReceiver; do
    retry gcloud projects add-iam-policy-binding "$PROJECT_ID" \
        --member="serviceAccount:$SA" --role="$ROLE" --condition=None >/dev/null
done
# New projects don't let the default build account build anything.
PROJECT_NUMBER="$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')"
for ROLE in roles/cloudbuild.builds.builder roles/run.builder; do
    retry gcloud projects add-iam-policy-binding "$PROJECT_ID" \
        --member="serviceAccount:$PROJECT_NUMBER-compute@developer.gserviceaccount.com" \
        --role="$ROLE" --condition=None >/dev/null
done

echo ">> Budget..."
gcloud pubsub topics describe "$TOPIC" >/dev/null 2>&1 || gcloud pubsub topics create "$TOPIC"
TOPIC_PATH="projects/$PROJECT_ID/topics/$TOPIC"
CURRENCY="$(gcloud billing accounts describe "$BILLING_ACCOUNT" --format='value(currencyCode)')"
# The name includes the project: budgets of all projects share one list.
BUDGET_NAME="simon-public-budget-$PROJECT_ID"
BUDGET_ID="$(gcloud billing budgets list --billing-account="$BILLING_ACCOUNT" \
    --format='value(name,displayName)' | awk -F'\t' -v n="$BUDGET_NAME" '$2 == n {print $1; exit}')"
if [[ -z "$BUDGET_ID" ]]; then
    if [[ -z "${BUDGET_AMOUNT:-}" ]]; then
        case "$CURRENCY" in
            USD) BUDGET_AMOUNT=1 ;;
            ILS) BUDGET_AMOUNT=4 ;;
            *) echo "Set BUDGET_AMOUNT (in $CURRENCY, about 1 USD) and run again"; exit 1 ;;
        esac
    fi
    gcloud billing budgets create --billing-account="$BILLING_ACCOUNT" \
        --display-name="$BUDGET_NAME" \
        --budget-amount="$BUDGET_AMOUNT$CURRENCY" \
        --filter-projects="projects/$PROJECT_ID" \
        --threshold-rule=percent=0.1 --threshold-rule=percent=0.5 --threshold-rule=percent=1.0 \
        --notifications-rule-pubsub-topic="$TOPIC_PATH"
elif [[ -n "${BUDGET_AMOUNT:-}" ]]; then
    gcloud billing budgets update "$BUDGET_ID" --billing-account="$BILLING_ACCOUNT" \
        --budget-amount="$BUDGET_AMOUNT$CURRENCY"
fi

# Last, because deploy.sh takes it as the sign that all of this is in place.
echo ">> Kill switch (dry run: $DRY_RUN)..."
retry gcloud functions deploy "$FN" --gen2 --quiet \
    --region="$REGION" --runtime=python312 \
    --source=budget_killswitch --entry-point=stop_billing \
    --trigger-topic="$TOPIC" \
    --service-account="$SA" --trigger-service-account="$SA" \
    --set-env-vars="PROJECT_ID=$PROJECT_ID,DRY_RUN=$DRY_RUN" \
    --memory=256Mi --max-instances=1
echo "   emails at 10%, 50% and 100% of the budget; the app goes offline at 100%"
