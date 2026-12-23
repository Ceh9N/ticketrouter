#!/usr/bin/env bash
# Build and run on a local kind cluster. Never touches other contexts.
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

"${kube[@]}" delete job ticketrouter-evaluate --ignore-not-found
"${kube[@]}" apply -f k8s/evaluate-job.yaml
ok=0
"${kube[@]}" wait --for=condition=complete job/ticketrouter-evaluate --timeout=120s || ok=$?
"${kube[@]}" logs job/ticketrouter-evaluate
exit "$ok"
