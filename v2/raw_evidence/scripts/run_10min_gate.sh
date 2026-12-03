#!/usr/bin/env bash
# Phase 1: 10-minute stability gate. Sample every 30s for 20 samples.
OUT="$1"
SELECTOR="app.kubernetes.io/name=customer-agent"
echo "=== 10-MIN STABILITY GATE START $(date '+%Y-%m-%d %H:%M:%S %Z') ===" > "$OUT"
# capture baseline timestamp of last kubelet-scrape error so we can detect *new* ones
LAST_ERR_TS=$(kubectl logs -n kube-system deployment/metrics-server --tail=500 2>&1 | grep -E "Failed to scrape node" | tail -1 | awk '{print $1$2}')
echo "Last known kubelet-scrape error at log-time: ${LAST_ERR_TS}" >> "$OUT"
echo "" >> "$OUT"

unknown_count=0
sa_false_count=0
top_fail_count=0
new_timeout_count=0

for i in $(seq 1 20); do
  ts=$(date '+%H:%M:%S')
  hpa_line=$(kubectl get hpa customer-agent -n thesis --no-headers 2>&1)
  hpa_target=$(echo "$hpa_line" | grep -oE 'cpu: [^ ]+/75%' | head -1)
  is_unknown=NO
  echo "$hpa_line" | grep -q "<unknown>" && is_unknown=YES
  sa_status=$(kubectl describe hpa customer-agent -n thesis 2>&1 | grep -E "^  ScalingActive" | awk '{print $2}')
  top_out=$(kubectl top pods -n thesis -l $SELECTOR 2>&1)
  top_ok=FAIL
  echo "$top_out" | grep -qE '[0-9]+m' && top_ok=OK
  nodecpu=$(kubectl top nodes 2>&1 | grep docker-desktop | awk '{print $3}')
  # detect NEW kubelet-scrape errors after the baseline timestamp
  err_lines=$(kubectl logs -n kube-system deployment/metrics-server --tail=200 2>&1 | grep -E "Failed to scrape node" | tail -3 | awk '{print $1$2}' | tr '\n' ' ')
  echo "[$i $ts] hpa=${hpa_target} unknown=${is_unknown} scaling_active=${sa_status} top_pods=${top_ok} node_cpu=${nodecpu} recent_err=[${err_lines}]" >> "$OUT"
  [ "$is_unknown" = "YES" ] && unknown_count=$((unknown_count+1))
  [ "$sa_status" = "False" ] && sa_false_count=$((sa_false_count+1))
  [ "$top_ok" = "FAIL" ] && top_fail_count=$((top_fail_count+1))
  sleep 30
done

# detect new timeouts vs baseline
NEW_ERRORS=$(kubectl logs -n kube-system deployment/metrics-server --tail=300 2>&1 | grep -E "Failed to scrape node" | tail -5 | awk '{print $1$2}')
echo "" >> "$OUT"
echo "=== GATE SUMMARY ===" >> "$OUT"
echo "unknown count: $unknown_count" >> "$OUT"
echo "scaling_active False count: $sa_false_count" >> "$OUT"
echo "top_pods fail count: $top_fail_count" >> "$OUT"
echo "last kubelet-scrape errors observed: $NEW_ERRORS" >> "$OUT"
if [ "$unknown_count" -eq 0 ] && [ "$sa_false_count" -eq 0 ] && [ "$top_fail_count" -eq 0 ]; then
  echo "GATE RESULT: PASS (pending manual kubelet-timeout check)" >> "$OUT"
else
  echo "GATE RESULT: FAIL" >> "$OUT"
fi
echo "=== 10-MIN STABILITY GATE END $(date '+%Y-%m-%d %H:%M:%S %Z') ===" >> "$OUT"
