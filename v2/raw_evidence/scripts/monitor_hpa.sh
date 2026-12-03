#!/usr/bin/env bash
# HPA 3->4->3 experiment monitor. Logs HPA/deploy/pods/top every 5s to $1.
OUT="$1"

while true; do
    echo "==================================================" >> "$OUT"
    echo "TIMESTAMP: $(date '+%Y-%m-%d %H:%M:%S %Z')" >> "$OUT"

    echo "--- HPA ---" >> "$OUT"
    kubectl get hpa -n thesis >> "$OUT" 2>&1

    echo "--- DEPLOYMENTS ---" >> "$OUT"
    kubectl get deployment -n thesis \
      customer-agent manufacturer-agent manufacturer-client \
      -o wide >> "$OUT" 2>&1

    echo "--- PODS ---" >> "$OUT"
    kubectl get pods -n thesis -o wide >> "$OUT" 2>&1

    echo "--- TOP NODES ---" >> "$OUT"
    kubectl top nodes >> "$OUT" 2>&1

    echo "--- TOP BACKEND PODS ---" >> "$OUT"
    kubectl top pods -n thesis >> "$OUT" 2>&1

    sleep 5
done
