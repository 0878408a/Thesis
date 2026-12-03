#!/usr/bin/env bash
# Round 2 HPA monitor: logs HPA/deploy/pods/top (with desired/current replicas) every 5s.
OUT="$1"

while true; do
    echo "==================================================" >> "$OUT"
    echo "TIMESTAMP: $(date '+%Y-%m-%d %H:%M:%S %Z')" >> "$OUT"

    echo "--- HPA (with desired/current replicas) ---" >> "$OUT"
    kubectl get hpa -n thesis -o wide >> "$OUT" 2>&1
    kubectl get hpa -n thesis \
      customer-agent manufacturer-agent manufacturer-client \
      -o custom-columns=NAME:.metadata.name,DESIRED:.status.desiredReplicas,CURRENT:.status.currentReplicas,TARGETS:.status.currentMetrics[0].pods.cpu.utilizationPercentage --no-headers >> "$OUT" 2>&1

    echo "--- DEPLOYMENTS ---" >> "$OUT"
    kubectl get deployment -n thesis \
      customer-agent manufacturer-agent manufacturer-client \
      -o custom-columns=NAME:.metadata.name,READY:.status.readyReplicas,DESIRED:.spec.replicas,AVAIL:.status.availableReplicas >> "$OUT" 2>&1

    echo "--- BACKEND PODS ---" >> "$OUT"
    kubectl get pods -n thesis -l 'app.kubernetes.io/name in (customer-agent,manufacturer-agent,manufacturer-client)' -o wide >> "$OUT" 2>&1

    echo "--- EVENTS (scaling) ---" >> "$OUT"
    kubectl get events -n thesis --field-selector reason=SuccessfulRescale 2>/dev/null | tail -5 >> "$OUT" 2>&1

    echo "--- TOP NODES ---" >> "$OUT"
    kubectl top nodes >> "$OUT" 2>&1

    echo "--- TOP BACKEND PODS ---" >> "$OUT"
    kubectl top pods -n thesis -l 'app.kubernetes.io/name in (customer-agent,manufacturer-agent,manufacturer-client)' 2>/dev/null >> "$OUT" 2>&1

    sleep 5
done
