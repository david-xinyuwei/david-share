"""Turn the console logs and raw responses of one run into the numbers the README quotes.

    python scripts/build_results.py                       # results/ -> results/summary.json
    python scripts/build_results.py --check               # is the committed summary current?
    python scripts/build_results.py --run out --out out/summary.json   # your own run (ROUTER_OUT)

It reads <run>/console/*.log and <run>/raw/*.json written by the stage scripts. For each stage it takes the latest log
that ends with the stage's PASS or DONE stamp. It stops with an error when a log, a table or a value it needs is missing;
it never fills a gap with a default.
"""
import argparse
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class Missing(Exception):
    pass


def one(pattern, text, what, flags=re.M):
    found = re.findall(pattern, text, flags)
    if len(found) != 1:
        raise Missing(f'{what}: expected 1 match of {pattern!r}, found {len(found)}')
    return found[0]


def same(pattern, text, what, flags=re.M):
    """A value that may be printed more than once, always the same."""
    found = set(re.findall(pattern, text, flags))
    if len(found) != 1:
        raise Missing(f'{what}: expected one distinct match of {pattern!r}, found {len(found)}')
    return found.pop()


def num(s):
    f = float(s)
    return int(f) if f.is_integer() and '.' not in str(s) else f


class Run:
    def __init__(self, base):
        self.base = Path(base)
        self.logs = sorted((self.base / 'console').glob('*.log'))
        if not self.logs:
            raise Missing(f'no console logs in {self.base / "console"}')

    def log(self, prefix, stamp, contains=None):
        hits = []
        for p in self.logs:
            if not re.match(re.escape(prefix) + r'_\d{8}-\d{6}\.log$', p.name):
                continue
            t = p.read_text(encoding='utf-8-sig')
            if re.search(r'\] ' + re.escape(stamp) + r'=(PASS|DONE)', t) and (contains is None or contains in t):
                hits.append((p.name, t))
        if not hits:
            raise Missing(f'no {prefix}_*.log with {stamp}=PASS/DONE' + (f' and {contains!r}' if contains else ''))
        return hits[-1]

    def any_log(self, prefix, contains):
        hits = [(p.name, p.read_text(encoding='utf-8-sig')) for p in self.logs
                if p.name.startswith(prefix + '_') and contains in p.read_text(encoding='utf-8-sig')]
        if not hits:
            raise Missing(f'no {prefix}_*.log containing {contains!r}')
        return hits[-1]

    def raw(self, name):
        p = self.base / 'raw' / name
        if not p.exists():
            raise Missing(f'missing raw/{name}')
        return json.loads(p.read_text(encoding='utf-8-sig'))

    def raws(self, pattern):
        return [json.loads(p.read_text(encoding='utf-8-sig')) for p in sorted((self.base / 'raw').glob(pattern))]


def window(text):
    """UTC start and end of a stage from its first and last stamp lines; without an end stamp, from the transcript's end time."""
    stamps = re.findall(r'^\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) ([+-]\d\d:\d\d)\]', text, re.M)
    if not stamps:
        raise Missing('stage start stamp')

    def utc(d, off, fmt='%Y-%m-%d %H:%M:%S'):
        sign = 1 if off[0] == '+' else -1
        delta = timedelta(hours=int(off[1:3]), minutes=int(off[4:6]))
        return (datetime.strptime(d, fmt) - sign * delta).replace(tzinfo=timezone.utc)
    if len(stamps) >= 2:
        return utc(*stamps[0]), utc(*stamps[-1])
    footer = re.findall(r'^(?:End time|\u7ed3\u675f\u65f6\u95f4): (\d{14})\s*$', text, re.M)
    if not footer:
        raise Missing('stage end stamp or transcript end time')
    return utc(*stamps[0]), utc(footer[-1], stamps[0][1], '%Y%m%d%H%M%S')


def block(text, start_marker, row, stop=r'^\s*$'):
    """Rows matching `row` after the line that contains start_marker, until the first line matching `stop` after a row."""
    lines = text.split('\n')
    idx = [i for i, x in enumerate(lines) if start_marker in x]
    if not idx:
        raise Missing(f'block {start_marker!r}')
    out = []
    for x in lines[idx[0] + 1:]:
        m = re.match(row, x)
        if m:
            out.append(m.groups())
        elif out and re.match(stop, x):
            break
    if not out:
        raise Missing(f'no rows after {start_marker!r}')
    return out


def blocks(text, start_regex, row):
    lines = text.split('\n')
    res, cur = [], None
    for x in lines:
        if re.search(start_regex, x):
            cur = {'header': x.strip(), 'rows': []}
            res.append(cur)
            continue
        if cur is not None:
            m = re.match(row, x)
            if m:
                cur['rows'].append(m.groups())
            elif cur['rows'] and not x.strip():
                cur = None
    return res


def counts(values):
    c = {}
    for v in values:
        c[v] = c.get(v, 0) + 1
    return c


def trace(resp):
    d = (resp or {}).get('model_selection_details', {}).get('model_router_details', {})
    tr = d.get('routing_trace') or [{}]
    return d.get('mode'), (d.get('session_affinity') or {}).get('decision'), tr[0].get('latency_ms')


def router_direct(run):
    name, t = run.log('s04_router_calls', 'STAGE4B')
    data = run.raw('s04_router_calls.json')
    calls = data['calls']
    by = {}
    for c in calls:
        mode, affinity, latency = trace(c.get('response'))
        by.setdefault(c['label'], []).append({'status': c['status'], 'seconds': c['seconds'], 'model': c['model'],
                                               'path': c['path'], 'latency_ms': latency, 'affinity': affinity})
    tool = [o for c in calls if c['label'] == 'tool call' for o in c['response'].get('output', []) if o.get('type') == 'function_call']
    sets = by.get('set simple', []) + by.get('set hard', [])
    dep = run.raw('s04_router_deployment.json')
    first = lambda label: next(v for k, v in by.items() if k.startswith(label))[0]
    return {
        'log': name,
        'deployment': {'model': dep['properties']['model']['name'], 'version': dep['properties']['model']['version'],
                       'mode': dep['properties']['routing']['mode'],
                       'subset': [m['name'] for m in dep['properties']['routing']['models']],
                       'capacity': dep['sku']['capacity']},
        'responses_simple': first('responses Is 17'),
        'responses_hard': first('responses Prove'),
        'turn_1': by['turn 1'][0], 'turn_2': by['turn 2'][0],
        'tool_call': {**by['tool call'][0], 'function': tool[0]['name'], 'arguments': json.loads(tool[0]['arguments'])},
        'chat_completions': by['chat'][0],
        'prompts': {'requests': len(sets), 'served': counts(s['model'] for s in sets),
                    'seconds_min': min(s['seconds'] for s in sets), 'seconds_max': max(s['seconds'] for s in sets),
                    'latency_ms_min': min(s['latency_ms'] for s in sets), 'latency_ms_max': max(s['latency_ms'] for s in sets)},
        'auto_simple': first('auto Is 17'),
        'auto_hard': first('auto Prove'),
        'latency_ms_all_calls': {'min': min(v['latency_ms'] for vs in by.values() for v in vs),
                                 'max': max(v['latency_ms'] for vs in by.values() for v in vs)},
        'calls_total': len(calls),
        'router_practice_requests': sum(1 for c in calls if c['label'] != 'auto' and not c['label'].startswith('auto ')),
        'auto_requests': sum(1 for c in calls if c['label'].startswith('auto ')),
        'window': data['window'],
    }


def metric_rows(run):
    rows = {}
    for m in run.raws('s04d_metrics_*.json'):
        for r in m['rows']:
            name = r.get(r['split'].lower(), r.get(r['split']))
            rows[(r['split'], name, r['minute'])] = r['requests']
    return rows


def in_window(minute, win):
    m = datetime.strptime(minute, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
    s = datetime.strptime(win['start'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc).replace(second=0)
    e = datetime.strptime(win['end'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc).replace(second=0) + timedelta(minutes=1)
    return s <= m <= e


def per_deployment(rows, win, names):
    return {n: int(sum(v for (split, name, minute), v in rows.items()
                       if split == 'ModelDeploymentName' and name == n and in_window(minute, win))) for n in names}


def own_deployments_first(run):
    rows = metric_rows(run)
    a = run.raw('s04_router_calls.json')
    b = run.raw('s04c_reuse_calls.json')
    c = run.raw('s04e_reuse_window_c.json')
    _, tc = run.log('s04c_reuse', 'STAGE4C')
    deploy_start = window(tc)[0]
    after = lambda w: round((datetime.strptime(w['start'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc) - deploy_start).total_seconds() / 60, 1)
    names = ('router-practice', 'gpt-5.4-nano')
    sent_a = sum(1 for x in a['calls'] if not x['label'].startswith('auto '))
    return {
        'deploy_command_utc': deploy_start.strftime('%Y-%m-%dT%H:%M:%SZ'),
        'minutes_after_deploy_command': {'B': after(b['window']), 'C': after(c['window'])},
        'A_before_own_deployment': {'window': a['window'], 'sent': sent_a, 'counted': per_deployment(rows, a['window'], names)},
        'B_two_minutes_after': {'window': b['window'], 'sent': len(b['calls']), 'counted': per_deployment(rows, b['window'], names),
                                'served': counts(x['model'] for x in b['calls']), 'modes': counts(x['mode'] for x in b['calls'])},
        'C_eleven_minutes_after': {'window': c['window'], 'sent': len(c['calls']), 'counted': per_deployment(rows, c['window'], names),
                                   'served': counts(x['model'] for x in c['calls'])},
        'wait_after_deploy_seconds': int(one(r'^Waiting (\d+) s so that model router sees the new deployment', tc, 'wait')),
    }


def messages_api_claude(run):
    name, t = run.log('s04f_messages', 'STAGE4F')
    calls = run.raw('s04f_messages.json')
    out = {'log': name, 'deployments_listed': len(re.findall(r'^\S+\s+\S+\s+v\d+\s+(?:GlobalStandard|DataZoneStandard)\s+\d+$', t, re.M))}
    for c in calls:
        tr = (c.get('routing') or {}).get('routing_trace') or [{}]
        out[c['label'].replace(' ', '_').replace('-', '_')] = {
            'status': c['status'], 'seconds': c['seconds'], 'model': c['model'],
            'input_tokens': c['usage']['input_tokens'], 'output_tokens': c['usage']['output_tokens'],
            'mode': (c.get('routing') or {}).get('mode'), 'latency_ms': tr[0].get('latency_ms'),
            'region': c['headers'].get('x-ms-region')}
    _, setup = run.any_log('s04_router_setup', 'Marketplace')
    out['claude_in_test_subscription'] = same(r'error message \[(This subscription is internal or sandbox\.[^\]]*)', setup, 'Marketplace refusal')
    return out


STAGES = [('s04_router_setup', 'STAGE4A'), ('s04_router_calls', 'STAGE4B'), ('s04c_reuse', 'STAGE4C'),
          ('s04e_reuse_window_c', 'STAGE4E'), ('s04f_messages', 'STAGE4F')]
OPTIONAL = {'s04f_messages'}  # README step 6: skipped when the run has no log of it at all


# README step -> stage scripts, and test -> source; documentation of this repository, not measurements.
STEPS = {4: ['s04_router_setup', 's04_router_calls'], 5: ['s04c_reuse', 's04e_reuse_window_c'], 6: ['s04f_messages']}
TESTS = [(1, 'Learn, model router', []), (2, 'Learn, model router', []), (3, 'Learn, model router', []),
         (4, 'Learn, model router', [])]


def stages(run):
    out = []
    for prefix, stamp in STAGES:
        if prefix in OPTIONAL and not any(p.name.startswith(prefix + '_') for p in run.logs):
            continue
        name, t = run.log(prefix, stamp)
        start, end = window(t)
        out.append({'stage': prefix, 'log': name, 'start_utc': start.strftime('%Y-%m-%dT%H:%M:%SZ'),
                    'end_utc': end.strftime('%Y-%m-%dT%H:%M:%SZ'), 'minutes': round((end - start).total_seconds() / 60, 1)})
    return out


def steps(st):
    by = {s['stage']: s for s in st}
    out = {}
    for n, names in STEPS.items():
        if not all(x in by for x in names):
            continue
        rows = [by[x] for x in names]
        out[str(n)] = {'stages': names, 'minutes': round(sum(r['minutes'] for r in rows), 1)}
        if len(rows) > 1:
            first, last = min(r['start_utc'] for r in rows), max(r['end_utc'] for r in rows)
            span = datetime.strptime(last, '%Y-%m-%dT%H:%M:%SZ') - datetime.strptime(first, '%Y-%m-%dT%H:%M:%SZ')
            out[str(n)]['wall_minutes'] = round(span.total_seconds() / 60, 1)
    return out


def build(base):
    run = Run(base)
    st = stages(run)
    return {
        'source': 'console/*.log and raw/*.json of one run, parsed by scripts/build_results.py',
        'tests': [{'test': n, 'source': s, 'labs': labs} for n, s, labs in TESTS],
        'stages': st,
        'steps': steps(st),
        'router_direct': router_direct(run),
        'own_deployments_first': own_deployments_first(run),
        'messages_api_claude': messages_api_claude(run) if any(s['stage'] == 's04f_messages' for s in st) else None,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--run', default=str(ROOT / 'results'), help='folder with console/ and raw/ (default: results/)')
    ap.add_argument('--out', help='output file (default: <run>/summary.json)')
    ap.add_argument('--check', action='store_true', help='compare with the existing file instead of writing it')
    a = ap.parse_args()
    out = Path(a.out) if a.out else Path(a.run) / 'summary.json'
    try:
        data = build(a.run)
    except Missing as e:
        print(f'BUILD_RESULTS=FAIL {e}')
        return 1
    text = json.dumps(data, ensure_ascii=False, indent=1) + '\n'
    if a.check:
        same = out.exists() and out.read_text(encoding='utf-8') == text
        print('BUILD_RESULTS=' + ('CURRENT' if same else 'STALE') + f' {out}')
        return 0 if same else 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding='utf-8', newline='\n')
    print(f'BUILD_RESULTS=WRITTEN {out} ({len(text)} chars)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
