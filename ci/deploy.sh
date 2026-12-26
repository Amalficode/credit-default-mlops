#!/usr/bin/env bash
set -euo pipefail
umask 077
[[ "$TARGET" == staging || "$TARGET" == production ]]
[[ "$GITHUB_SHA" =~ ^[0-9a-f]{40}$ ]]
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp -r k8s "$tmp/app"
if [[ "$EXTERNAL" == true ]]; then
  [[ -n "$CLUSTER_CONFIG" && -n "$REGISTRY_PASSWORD" && -n "$REGISTRY_USER" ]]
  [[ "$REGISTRY" =~ ^[a-z0-9.-]+/[a-z0-9._/-]+$ ]]
  [[ $(printf %s "$SERVICE_TOKEN" | wc -c) -ge 32 ]]
  printf %s "$CLUSTER_CONFIG" | base64 -d > "$KUBECONFIG"
  export DOCKER_CONFIG="$tmp/auth"
  mkdir "$DOCKER_CONFIG"
  printf %s "$REGISTRY_PASSWORD" | docker login "$(cut -d/ -f1 <<< "$REGISTRY")" -u "$REGISTRY_USER" --password-stdin
  prefix="$REGISTRY/"
else
  [[ "$EXTERNAL" == false ]]
  SERVICE_TOKEN=$(openssl rand -hex 32)
  prefix=""
fi
printf %s "$SERVICE_TOKEN" > "$tmp/app/service-token.txt"
for c in backend frontend; do
  ref="$prefix"credit-"$c:$GITHUB_SHA-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
  docker tag "credit-$c:1.0.0" "$ref"
  if [[ "$EXTERNAL" == true ]]; then
    docker push "$ref"
  else
    kind load docker-image "$ref" --name "credit-$TARGET"
  fi
  sed -i "s|image: credit-$c:1.0.0|image: $ref|" "$tmp/app/$c.yaml"
  grep -Fq "image: $ref" "$tmp/app/$c.yaml"
done
kubectl apply -f infrastructure/policies/scoring.yaml
kubectl apply -k "$tmp/app"
for c in backend frontend; do
  kubectl -n scoring rollout status "deployment/$c" --timeout=180s
done
