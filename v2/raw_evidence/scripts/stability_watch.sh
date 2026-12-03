#!/usr/bin/env bash
# Phase 5: observe metrics-server stability. Writes to file + prints summary on exit.
OUT="$1"
DURATION_MIN="${2:-8}"
echo "stability_watch start $(date '+%Y-%m-%d %H:%M:%S') duration=${DURATION_MIN}min" >> "$OUT"
end=$(( $(date +%s) + DURATION_MIN*60 ))
count=0
while [ "$(date +%s)" -lt "$end" ]; do
  ts=$(date '+%H:%M:%S')
  unknown=NO
  topfail=NO
  nodecpu=$(kubectl top nodes 2>&1 | grep docker-desktop | awk '{print $3}')
  if kubectl get hpa customer-agent -n thesis --no-headers 2>&1 | grep -q "<unknown>"; then unknown=YES; fi
  sa=$(kubectl describe hpa customer-agent -n thesis 2>&1 | awk '/Conditions:/{f=1} f&&/ScalingActive/{print $2; exit}')
  kubectl top pods -n thesis >/dev/null 2>&1 || topfail=YES
  count=$((count+1))
  echo "[#$count $ts] node_cpu=${nodecpu} unknown=${unknown} scaling_active=${sa} top_pods_fail=${topfail}" >> "$OUT"
  sleep 20
done
echo "stability_watch end $(date '+%Y-%m-%d %H:%M:%S') samples=${count}" >> "$OUT"
