#!/usr/bin/env bash
# Build and deploy to a local kind cluster. Never touches other contexts.
set -euo pipefail
cd "$(dirname "$0")/.."

cluster=portfolio
kube=(kubectl --context "kind-$cluster")

if ! kind get clusters 2>/dev/null | grep -qx "$cluster"; then
  kind create cluster --name "$cluster" --wait 120s
fi

DOCKER_BUILDKIT=1 docker build --target app -t ticketrouter:local .
kind load docker-image ticketrouter:local --name "$cluster"

"${kube[@]}" apply -f k8s/namespace.yaml
kube+=(-n ticketrouter)

# The job from the first phases is replaced by the API.
"${kube[@]}" delete job ticketrouter-evaluate --ignore-not-found

has_secret() { [[ -n "$("${kube[@]}" get secret "$1" --ignore-not-found -o name)" ]]; }
has_secret ticketrouter-db || "${kube[@]}" create secret generic ticketrouter-db \
  --from-literal=POSTGRES_DB=ticketrouter \
  --from-literal=POSTGRES_USER=ticketrouter \
  --from-literal=POSTGRES_PASSWORD="$(openssl rand -hex 24)"

"${kube[@]}" apply -f k8s/postgres.yaml
"${kube[@]}" rollout status statefulset/postgres --timeout=180s

"${kube[@]}" delete job ticketrouter-migrate --ignore-not-found
"${kube[@]}" apply -f k8s/migrate-job.yaml
if ! "${kube[@]}" wait --for=condition=complete job/ticketrouter-migrate --timeout=120s; then
  "${kube[@]}" logs job/ticketrouter-migrate || true
  exit 1
fi

"${kube[@]}" apply -k k8s
# The tag does not change between builds, so restart to pick up the new image.
"${kube[@]}" rollout restart deployment/ticketrouter
"${kube[@]}" rollout status deployment/ticketrouter --timeout=180s

echo "Open the API with:"
echo "  kubectl --context kind-$cluster -n ticketrouter port-forward service/ticketrouter 8083:80"
echo "Then http://localhost:8083/docs"
