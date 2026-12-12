"""Export the raw measurements of experiment 762af6c4 from a running shaked into airline-compare.json.

Needs the shaked that ran the experiment (HTTP on 127.0.0.1:4510) and its Postgres. Usage:
    python3 export.py results.json calls_<branch>.tsv ... > airline-compare.json
where results.json is `GET /api/experiments/762af6c49555472ebdbce11420be1161/results` and the TSV files are
per-branch counts from `shakedown.events` (see the SQL in README.md). Local paths are dropped.
"""
import csv, json, sys

res = json.load(open(sys.argv[1]))
tsv = {}
for path in sys.argv[2:]:
    kind, branch = path.rsplit('/', 1)[-1][:-4].split('_', 1)
    tsv.setdefault(branch, {})[kind] = list(csv.reader(open(path), delimiter='\t'))

scenario = res['setups'][0]['scenario']
scenario['world_data'].pop('dir', None)
out = {
    'experiment': {k: res[k] for k in ('id', 'name', 'benchmark', 'tasks', 'seed', 'runs', 'created_at', 'ended_at', 'max_cost_usd')},
    'scenario': scenario,
    'setups': [],
}
for s in res['setups']:
    run = s['runs'][0]
    b = run['branch_id']
    t = tsv.get(b, {})
    out['setups'].append({
        'name': s['name'],
        'run_id': run['run_id'], 'branch_id': b, 'seed': run['seed'],
        'outcome': run['outcome'],
        'events_by_kind': {k: int(n) for k, n in t.get('kinds', [])},
        'model_calls_by_agent': {a: int(n) for a, n in t.get('models', [])},
        'tool_calls': [{'agent': a, 'tool': n, 'calls': int(c), 'refused': int(e)} for a, n, c, e in t.get('calls', [])],
    })
json.dump(out, sys.stdout, indent=1)
print()
