#!/usr/bin/env bash
set -euo pipefail

TARGET_SLOT="${1:-green}"
NAMESPACE="cloudnotes"

if [[ "$TARGET_SLOT" != "blue" && "$TARGET_SLOT" != "green" ]]; then
  echo "Usage: $0 <blue|green>"
  exit 1
fi

echo "Verifying readiness of cloudnotes-${TARGET_SLOT}..."
kubectl rollout status deployment/cloudnotes-"${TARGET_SLOT}" -n "${NAMESPACE}"

echo "Switching live service traffic to slot=${TARGET_SLOT}..."
kubectl patch service cloudnotes-bluegreen-service -n "${NAMESPACE}" \
  -p "{\"spec\":{\"selector\":{\"app\":\"cloudnotes-app\",\"slot\":\"${TARGET_SLOT}\"}}}"

echo "Traffic switched to ${TARGET_SLOT}."
