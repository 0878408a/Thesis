$outFile = "v2\results\hpa\round2_nginx\monitor.txt"
while ($true) {
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $sep = "=" * 60
    Add-Content -Path $outFile -Value "`n$sep"
    Add-Content -Path $outFile -Value "TIMESTAMP: $ts"
    Add-Content -Path $outFile -Value "--- HPA ---"
    kubectl get hpa -n thesis -o wide 2>&1 | Add-Content -Path $outFile
    Add-Content -Path $outFile -Value "--- DEPLOYMENTS ---"
    kubectl get deployment -n thesis customer-agent manufacturer-agent manufacturer-client -o wide 2>&1 | Add-Content -Path $outFile
    Add-Content -Path $outFile -Value "--- PODS ---"
    kubectl get pods -n thesis -o wide 2>&1 | Select-Object -First 20 | Add-Content -Path $outFile
    Add-Content -Path $outFile -Value "--- TOP NODES ---"
    kubectl top nodes 2>&1 | Add-Content -Path $outFile
    Add-Content -Path $outFile -Value "--- TOP BACKEND PODS ---"
    kubectl top pods -n thesis --no-headers 2>&1 | Where-Object { $_ -match "customer-agent|manufacturer" } | Add-Content -Path $outFile
    Start-Sleep -Seconds 5
}
