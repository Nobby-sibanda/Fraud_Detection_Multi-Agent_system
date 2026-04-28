#!/bin/bash

echo "Stopping any existing processes on ports 8000-8004..."
lsof -ti:8000,8001,8002,8003,8004 | xargs kill -9 2>/dev/null

export GOOGLE_CLOUD_PROJECT=$(gcloud config get-value project)
export GOOGLE_CLOUD_LOCATION="us-central1"
export GOOGLE_GENAI_USE_VERTEXAI="True"
# Uncomment and set if not using Vertex AI:
# export GOOGLE_API_KEY="<your-key-here>"

echo "Starting Transaction Analyzer Agent on port 8001..."
pushd agents/transaction_analyzer
uv run adk_app.py --host 0.0.0.0 --port 8001 --a2a . &
ANALYZER_PID=$!
popd

echo "Starting Risk Scorer Agent on port 8002..."
pushd agents/risk_scorer
uv run adk_app.py --host 0.0.0.0 --port 8002 --a2a . &
SCORER_PID=$!
popd

echo "Starting Alert Generator Agent on port 8003..."
pushd agents/alert_generator
uv run adk_app.py --host 0.0.0.0 --port 8003 --a2a . &
ALERT_PID=$!
popd

export TRANSACTION_ANALYZER_AGENT_CARD_URL=http://localhost:8001/a2a/agent/.well-known/agent-card.json
export RISK_SCORER_AGENT_CARD_URL=http://localhost:8002/a2a/agent/.well-known/agent-card.json
export ALERT_GENERATOR_AGENT_CARD_URL=http://localhost:8003/a2a/agent/.well-known/agent-card.json

echo "Starting Orchestrator Agent on port 8004..."
pushd agents/orchestrator
uv run adk_app.py --host 0.0.0.0 --port 8004 . &
ORCHESTRATOR_PID=$!
popd

sleep 5

echo "Starting Web App on port 8000..."
pushd app
export AGENT_SERVER_URL=http://localhost:8004
uv run uvicorn main:app --host 0.0.0.0 --port 8000 &
APP_PID=$!
popd

echo ""
echo "All services started!"
echo "  Transaction Analyzer : http://localhost:8001"
echo "  Risk Scorer          : http://localhost:8002"
echo "  Alert Generator      : http://localhost:8003"
echo "  Orchestrator         : http://localhost:8004"
echo "  Web App (Frontend)   : http://localhost:8000"
echo ""
echo "Press Ctrl+C to stop all services."

trap "kill $ANALYZER_PID $SCORER_PID $ALERT_PID $ORCHESTRATOR_PID $APP_PID; exit" INT
wait
