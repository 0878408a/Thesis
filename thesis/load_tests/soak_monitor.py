"""
Overnight Soak Test Monitor (Phase 3)
- READ-ONLY: no production code modified
- Samples every 5 min: customer-agent / mariadb CPU+Mem, DB threads, counts
- Writes to soak_log.csv + console
- Also captures IOTA query cycle stats from docker logs every hour
"""
import csv
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

# ---------- config ----------
CUSTOMER_AGENT = "thesis-customer-agent"
MARIADB = "thesis-mariadb"
DB_NAME = "customer_database"
SAMPLE_INTERVAL_SEC = 300  # 5 minutes
DURATION_SEC = 8 * 3600   # 8 hours max
LOG_DIR = Path(__file__).parent
CSV_PATH = LOG_DIR / "soak_log.csv"

# ---------- helpers ----------
def docker_stats(name: str) -> dict:
    """Return {'cpu_pct': float, 'mem_mib': float, 'pids': str} from docker stats --no-stream"""
    try:
        out = subprocess.run(
            ["docker", "stats", name, "--no-stream", "--format", "{{.CPUPerc}}\t{{.MemUsage}}\t{{.PIDs}}"],
            capture_output=True, text=True, timeout=15,
        ).stdout.strip()
        if not out:
            return {"cpu_pct": -1.0, "mem_mib": -1.0, "pids": "?"}
        parts = out.split("\t")
        # CPU: "1.23%", Mem: "37.22MiB / 3.777GiB"
        cpu = float(parts[0].replace("%", ""))
        mem_raw = parts[1].split("/")[0].strip()
        # parse MiB
        if "MiB" in mem_raw:
            mem = float(mem_raw.replace("MiB", "").strip())
        elif "GiB" in mem_raw:
            mem = float(mem_raw.replace("GiB", "").strip()) * 1024
        elif "KiB" in mem_raw:
            mem = float(mem_raw.replace("KiB", "").strip()) / 1024
        elif "B" in mem_raw:
            mem = float(mem_raw.replace("B", "").strip()) / (1024 * 1024)
        else:
            mem = -1.0
        return {"cpu_pct": cpu, "mem_mib": mem, "pids": parts[2] if len(parts) > 2 else "?"}
    except Exception as e:
        return {"cpu_pct": -1.0, "mem_mib": -1.0, "pids": f"ERR:{e}"}

def db_threads() -> tuple:
    """Return (threads_connected, threads_running)"""
    try:
        out = subprocess.run(
            ["docker", "exec", MARIADB, "mariadb", "-uroot", "-pap365084", "-e",
             "SHOW GLOBAL STATUS LIKE 'Threads_connected'; SHOW GLOBAL STATUS LIKE 'Threads_running';"],
            capture_output=True, text=True, timeout=15,
        ).stdout
        lines = [l.strip() for l in out.splitlines() if l.strip()]
        vals = []
        for l in lines:
            parts = l.split("\t")
            if len(parts) == 2:
                if parts[0] == "Threads_connected":
                    vals.append(int(parts[1]))
                elif parts[0] == "Threads_running":
                    vals.append(int(parts[1]))
        return (vals[0] if len(vals) > 0 else -1, vals[1] if len(vals) > 1 else -1)
    except Exception as e:
        return (-1, -1)

def db_counts() -> dict:
    """Return {'firmwaremetadata': int, 'device': int}"""
    try:
        out = subprocess.run(
            ["docker", "exec", MARIADB, "mariadb", "-uroot", "-pap365084", DB_NAME, "-e",
             "SELECT COUNT(*) FROM firmwaremetadata; SELECT COUNT(*) FROM device;"],
            capture_output=True, text=True, timeout=15,
        ).stdout
        nums = []
        for l in out.splitlines():
            l = l.strip()
            if l.isdigit():
                nums.append(int(l))
        return {"firmwaremetadata": nums[0] if len(nums) > 0 else -1,
                "device": nums[1] if len(nums) > 1 else -1}
    except Exception as e:
        return {"firmwaremetadata": -1, "device": -1}

def container_status() -> str:
    try:
        out = subprocess.run(
            ["docker", "inspect", CUSTOMER_AGENT, "--format", "{{.State.Status}} {{.RestartCount}}"],
            capture_output=True, text=True, timeout=10,
        ).stdout.strip()
        return out
    except Exception as e:
        return f"ERR:{e}"

def docker_logs_since(since: datetime) -> str:
    """Get customer-agent logs since given time (READ-ONLY)."""
    ts = since.strftime("%Y-%m-%dT%H:%M:%S")
    try:
        result = subprocess.run(
            ["docker", "logs", "--since", ts, CUSTOMER_AGENT],
            capture_output=True, timeout=60,
        )
        return result.stdout.decode("utf-8", errors="replace")
    except Exception:
        return ""

def count_log_markers(log_text: str) -> dict:
    """Count key markers in customer-agent logs."""
    if not log_text:
        return {"query_cycles": 0, "no_new_version": 0, "new_firmware": 0,
                "db_insert": 0, "sig_fail": 0, "exceptions": 0, "tracebacks": 0,
                "note": "log unavailable"}
    return {
        "query_cycles": log_text.count("開始查詢上鏈事件紀錄"),
        "no_new_version": log_text.count("無新版本，略過"),
        "new_firmware": log_text.count("發現新版本"),
        "db_insert": log_text.count("成功寫入 DB"),
        "sig_fail": log_text.count("驗章失敗"),
        "exceptions": log_text.count("[ERROR]"),
        "tracebacks": log_text.count("Traceback"),
    }

# ---------- main loop ----------
def main():
    start_time = datetime.now()
    print(f"[{start_time}] Soak monitor started. DURATION={DURATION_SEC}s, INTERVAL={SAMPLE_INTERVAL_SEC}s")
    print(f"Log: {CSV_PATH}")

    # Baseline
    baseline_status = container_status()
    ca = docker_stats(CUSTOMER_AGENT)
    mb = docker_stats(MARIADB)
    tc, tr = db_threads()
    dc = db_counts()
    print(f"BASELINE: agent={baseline_status}, ca_cpu={ca['cpu_pct']}% ca_mem={ca['mem_mib']}MiB, "
          f"mb_cpu={mb['cpu_pct']}% mb_mem={mb['mem_mib']}MiB, "
          f"threads_c={tc} threads_r={tr}, fw={dc['firmwaremetadata']} dev={dc['device']}")

    # Open CSV
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["timestamp", "elapsed_min",
                    "ca_cpu_pct", "ca_mem_mib", "ca_pids", "ca_status",
                    "mb_cpu_pct", "mb_mem_mib",
                    "threads_connected", "threads_running",
                    "fw_count", "dev_count"])

        sample_idx = 0
        next_hour_check = start_time + timedelta(hours=1)

        while True:
            now = datetime.now()
            elapsed = (now - start_time).total_seconds()
            if elapsed >= DURATION_SEC:
                print(f"[{now}] DURATION REACHED. Stopping.")
                break

            # Sample
            ca = docker_stats(CUSTOMER_AGENT)
            mb = docker_stats(MARIADB)
            tc, tr = db_threads()
            dc = db_counts()
            status = container_status()

            row = [now.strftime("%H:%M:%S"), f"{elapsed/60:.1f}",
                   ca["cpu_pct"], f"{ca['mem_mib']:.2f}", ca["pids"], status,
                   mb["cpu_pct"], f"{mb['mem_mib']:.2f}",
                   tc, tr,
                   dc["firmwaremetadata"], dc["device"]]
            w.writerow(row)
            f.flush()

            print(f"[{now.strftime('%H:%M:%S')}] +{elapsed/60:.0f}min  "
                  f"ca={ca['cpu_pct']:.1f}%/{ca['mem_mib']:.1f}MiB  "
                  f"mb={mb['cpu_pct']:.1f}%/{mb['mem_mib']:.1f}MiB  "
                  f"tc={tc} tr={tr}  fw={dc['firmwaremetadata']} dev={dc['device']}  "
                  f"status={status}")

            # Hourly log analysis
            if now >= next_hour_check:
                log = docker_logs_since(start_time)
                markers = count_log_markers(log)
                print(f"[{now.strftime('%H:%M:%S')}] HOURLY LOG: {markers}")
                next_hour_check = next_hour_check + timedelta(hours=1)

            # Check for crash
            status_parts = status.split()
            if len(status_parts) >= 2 and status_parts[0] != "running":
                print(f"[{now}] CRASH DETECTED: status={status}. Stopping.")
                break
            restart_count = status_parts[1] if len(status_parts) >= 2 else "0"
            if restart_count not in ("0", "0\0"):
                print(f"[{now}] RESTART DETECTED: count={restart_count}")

            time.sleep(SAMPLE_INTERVAL_SEC)

    # Final summary
    final_status = container_status()
    ca = docker_stats(CUSTOMER_AGENT)
    mb = docker_stats(MARIADB)
    tc, tr = db_threads()
    dc = db_counts()
    log = docker_logs_since(start_time)
    markers = count_log_markers(log)
    print(f"\n=== FINAL ===")
    print(f"End time: {datetime.now()}")
    print(f"Agent status: {final_status}")
    print(f"ca={ca['cpu_pct']}%/{ca['mem_mib']}MiB  mb={mb['cpu_pct']}%/{mb['mem_mib']}MiB")
    print(f"threads_c={tc} threads_r={tr}  fw={dc['firmwaremetadata']} dev={dc['device']}")
    print(f"Log markers: {markers}")

if __name__ == "__main__":
    main()
