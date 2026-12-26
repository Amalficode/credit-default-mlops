#!/usr/bin/env bash
set -euo pipefail
mkdir -p scans
scanner=aquasec/trivy:0.77.0
status=0
for component in backend frontend; do
  docker save "credit-$component:1.0.0" -o "$RUNNER_TEMP/$component.tar"
  docker run --rm -v "$RUNNER_TEMP/$component.tar:/image.tar:ro" -v credit-cache:/root/.cache/ "$scanner" image --input /image.tar --scanners vuln --severity HIGH,CRITICAL --format json > "scans/$component.json" || status=1
done
docker run --rm -v "$PWD/k8s:/config:ro" -v credit-cache:/root/.cache/ "$scanner" config --severity HIGH,CRITICAL --format json /config > scans/config.json || status=1
test "$status" = 0
python ci/gate.py
