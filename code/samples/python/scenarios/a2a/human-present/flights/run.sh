#!/bin/bash

# Runs the human-present AP2 card payment demo for round-trip flight booking.

set -e

PAYMENT_METHOD="CARD"

while [[ "$#" -gt 0 ]]; do
    case $1 in
        --payment-method) PAYMENT_METHOD="${2:?--payment-method requires an argument}"; shift ;;
        *) echo "Unknown parameter passed: $1"; exit 1 ;;
    esac
    shift
done

export PAYMENT_METHOD
export NO_PROXY="*"
export no_proxy="*"
export ADK_FIXED_APP_NAME="flight_shopping_agent"

AGENTS_DIR="code/samples/python/src/roles"
LOG_DIR=".logs"

if [ ! -d "$AGENTS_DIR" ]; then
  echo "Error: Directory '$AGENTS_DIR' not found."
  echo "Please run this script from the root of the repository."
  exit 1
fi

if [ -f .env ]; then
  set -a
  source .env
  set +a
fi

USE_VERTEXAI=$(printf "%s" "${GOOGLE_GENAI_USE_VERTEXAI}" | tr '[:upper:]' '[:lower:]')
if [ -z "${GOOGLE_API_KEY}" ] && [ "${USE_VERTEXAI}" != "true" ]; then
  echo "Please set your GOOGLE_API_KEY environment variable before running."
  echo "Alternatively, set GOOGLE_GENAI_USE_VERTEXAI=true to use Vertex AI with ADC."
  exit 1
fi

echo "Setting up the Python virtual environment..."

if [ ! -d ".venv" ]; then
  uv venv
fi

case "$OSTYPE" in
  msys* | cygwin*)
    source .venv/Scripts/activate
    ;;
  *)
    source .venv/bin/activate
    ;;
esac

echo "Installing project in editable mode..."
uv pip install -e .

mkdir -p "$LOG_DIR"

cleanup() {
  echo ""
  echo "Shutting down background processes..."
  if [ ${#pids[@]} -ne 0 ]; then
    kill "${pids[@]}" 2>/dev/null
    wait "${pids[@]}" 2>/dev/null
  fi
  echo "Cleanup complete."
}

trap cleanup EXIT

echo "Syncing virtual environment with uv sync..."
if uv sync --package ap2-samples; then
  echo "Virtual environment synced successfully."
else
  echo "Error: uv sync failed. Aborting deployment."
  exit 1
fi

echo "Applying ADK UI patch for the flight demo..."
uv run --no-sync --package ap2-samples python code/samples/python/scenarios/a2a/human-present/flights/patch_adk_ui.py

echo "Clearing the logs directory..."
if [ -d "$LOG_DIR" ]; then
  rm -f "$LOG_DIR"/*
fi

export TEMP_DB_DIR="${TEMP_DB_DIR:-$(pwd)/.temp-db}"
echo "Clearing temp-db directory..."
rm -rf "$TEMP_DB_DIR"
mkdir -p "$TEMP_DB_DIR"
export AGENT_PROVIDER_PUBLIC_KEY_PATH="$TEMP_DB_DIR/agent_provider_signing_key.pub"

pids=()

UV_RUN_CMD="uv run --no-sync"

if [ -f ".env" ]; then
  UV_RUN_CMD="$UV_RUN_CMD --env-file .env"
fi

echo "-> Starting the Flight Merchant Agent (port:8001 log:$LOG_DIR/flight_merchant_agent.log)..."
$UV_RUN_CMD --package ap2-samples python -m roles.flight_merchant_agent >"$LOG_DIR/flight_merchant_agent.log" 2>&1 &
pids+=($!)

echo "-> Starting the Credentials Provider (port:8002 log:$LOG_DIR/credentials_provider_agent.log)..."
$UV_RUN_CMD --package ap2-samples python -m roles.credentials_provider_agent >"$LOG_DIR/credentials_provider_agent.log" 2>&1 &
pids+=($!)

echo "-> Starting the Card Processor Agent (port:8003 log:$LOG_DIR/mpp_agent.log)..."
$UV_RUN_CMD --package ap2-samples python -m roles.merchant_payment_processor_agent >"$LOG_DIR/mpp_agent.log" 2>&1 &
pids+=($!)

echo ""
echo "All remote servers are starting."
echo "Starting the ADK web UI."
$UV_RUN_CMD --package ap2-samples adk web --host 0.0.0.0 "$AGENTS_DIR"
