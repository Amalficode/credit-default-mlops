#!/usr/bin/env bash
set -euo pipefail
kubectl -n scoring get deployments,pods,svc
kubectl -n scoring port-forward --address 127.0.0.1 service/frontend 18081:8080 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
curl -fsS --retry 12 --retry-connrefused --retry-delay 2 --max-time 10 http://127.0.0.1:18081/api/health
for round in 1 2 3; do
  sleep 3
  kill -0 "$pid"
  python3 ci/smoke.py 18081
done
echo "### $TARGET · external=$EXTERNAL · 9 predictions passed" >> "$GITHUB_STEP_SUMMARY"
