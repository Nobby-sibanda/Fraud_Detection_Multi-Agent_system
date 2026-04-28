#!/bin/bash
set -e

SCRIPT_DIR=$( cd -- "$( dirname -- "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )
cd "${SCRIPT_DIR}"

if [ -f ".env" ]; then
  source .env
fi

if [[ "${GOOGLE_CLOUD_PROJECT}" == "" ]]; then
  GOOGLE_CLOUD_PROJECT=$(gcloud config get-value project -q)
fi
if [[ "${GOOGLE_CLOUD_PROJECT}" == "" ]]; then
  echo "ERROR: Set GOOGLE_CLOUD_PROJECT or run 'gcloud config set project <project_id>'."
  exit 1
fi

REGION="${GOOGLE_CLOUD_LOCATION}"
if [[ "${REGION}" == "global" || "${REGION}" == "" ]]; then
  REGION=$(gcloud config get-value compute/region -q)
  if [[ "${REGION}" == "" ]]; then
    REGION="us-central1"
    echo "WARNING: Defaulting to region ${REGION}."
  fi
fi

echo "Project: ${GOOGLE_CLOUD_PROJECT}"
echo "Region:  ${REGION}"

# Deploy sub-agents
gcloud run deploy transaction-analyzer \
  --source agents/transaction_analyzer \
  --project $GOOGLE_CLOUD_PROJECT \
  --region $REGION \
  --no-allow-unauthenticated \
  --set-env-vars GOOGLE_CLOUD_PROJECT="${GOOGLE_CLOUD_PROJECT}" \
  --set-env-vars GOOGLE_GENAI_USE_VERTEXAI="true"
ANALYZER_URL=$(gcloud run services describe transaction-analyzer --region $REGION --format='value(status.url)')

gcloud run deploy risk-scorer \
  --source agents/risk_scorer \
  --project $GOOGLE_CLOUD_PROJECT \
  --region $REGION \
  --no-allow-unauthenticated \
  --set-env-vars GOOGLE_CLOUD_PROJECT="${GOOGLE_CLOUD_PROJECT}" \
  --set-env-vars GOOGLE_GENAI_USE_VERTEXAI="true"
SCORER_URL=$(gcloud run services describe risk-scorer --region $REGION --format='value(status.url)')

gcloud run deploy alert-generator \
  --source agents/alert_generator \
  --project $GOOGLE_CLOUD_PROJECT \
  --region $REGION \
  --no-allow-unauthenticated \
  --set-env-vars GOOGLE_CLOUD_PROJECT="${GOOGLE_CLOUD_PROJECT}" \
  --set-env-vars GOOGLE_GENAI_USE_VERTEXAI="true"
ALERT_URL=$(gcloud run services describe alert-generator --region $REGION --format='value(status.url)')

# Deploy orchestrator with sub-agent URLs
gcloud run deploy orchestrator \
  --source agents/orchestrator \
  --project $GOOGLE_CLOUD_PROJECT \
  --region $REGION \
  --no-allow-unauthenticated \
  --set-env-vars TRANSACTION_ANALYZER_AGENT_CARD_URL=$ANALYZER_URL/a2a/agent/.well-known/agent-card.json \
  --set-env-vars RISK_SCORER_AGENT_CARD_URL=$SCORER_URL/a2a/agent/.well-known/agent-card.json \
  --set-env-vars ALERT_GENERATOR_AGENT_CARD_URL=$ALERT_URL/a2a/agent/.well-known/agent-card.json \
  --set-env-vars GOOGLE_CLOUD_PROJECT="${GOOGLE_CLOUD_PROJECT}" \
  --set-env-vars GOOGLE_GENAI_USE_VERTEXAI="true"
ORCHESTRATOR_URL=$(gcloud run services describe orchestrator --region $REGION --format='value(status.url)')

# Deploy web app
gcloud run deploy fraud-detection-app \
  --source app \
  --project $GOOGLE_CLOUD_PROJECT \
  --region $REGION \
  --allow-unauthenticated \
  --set-env-vars AGENT_SERVER_URL=$ORCHESTRATOR_URL \
  --set-env-vars GOOGLE_CLOUD_PROJECT="${GOOGLE_CLOUD_PROJECT}"

echo ""
echo "Deployment complete!"
echo "  App URL: $(gcloud run services describe fraud-detection-app --region $REGION --format='value(status.url)')"
