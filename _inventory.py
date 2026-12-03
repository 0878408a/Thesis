"""Load-test evidence inventory: SHA256 + k6 metrics for all JSON evidence files."""
import hashlib, json, os, glob

os.chdir('thesis/load_tests')

def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()

def k6_summary(path):
    """Extract key metrics from a k6 JSON output file."""
    try:
        with open(path) as f:
            d = json.load(f)
    except Exception:
        return None
    m = d.get('metrics', {})
    out = {}
    for key in ['vus', 'iterations', 'http_req_failed', 'http_reqs']:
        if key in m:
            v = m[key]
            if isinstance(v, dict):
                out[key] = {k: v.get(k) for k in ['count', 'rate', 'max', 'min', 'fails', 'passes', 'value'] if k in v}
    dur = m.get('http_req_duration', {})
    out['duration'] = {k: dur.get(k) for k in ['avg', 'min', 'max', 'med', 'p(90)', 'p(95)', 'p(99)'] if k in dur}
    return out

# Collect all candidate evidence files
files = []
# Root level
for f in os.listdir('.'):
    if os.path.isfile(f):
        files.append(f)
# Results subdirs
for sub in ['results/v1', 'results/v2', 'results/latest', 'results/archive']:
    if os.path.isdir(sub):
        for root, _, names in os.walk(sub):
            for n in sorted(names):
                p = os.path.join(root, n)
                files.append(p)

print(f"{'FILE':<60} {'SIZE':>10} {'SHA256(16)':<17} VU/ITER/FAILS/P95")
print("=" * 150)
for f in sorted(set(files)):
    try:
        size = os.path.getsize(f)
        h = sha256(f)[:16]
        if f.endswith('.json'):
            s = k6_summary(f)
            if s:
                vus = s.get('vus', {}).get('max', '?')
                iters = s.get('iterations', {}).get('count', '?')
                fails = s.get('http_req_failed', {}).get('fails', '?')
                p95 = s.get('duration', {}).get('p(95)', '?')
                avg = s.get('duration', {}).get('avg', '?')
                print(f"{f:<60} {size:>10} {h:<17} VU={vus} iter={iters} fail={fails} p95={p95} avg={avg}")
            else:
                print(f"{f:<60} {size:>10} {h:<17} (custom JSON)")
        else:
            print(f"{f:<60} {size:>10} {h}")
    except Exception as e:
        print(f"{f:<60} ERROR: {e}")
