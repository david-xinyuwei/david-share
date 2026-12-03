"""Turn the console logs and raw responses of one run into the numbers the README quotes.

    python scripts/build_results.py                       # results/ -> results/summary.json
    python scripts/build_results.py --check               # is the committed summary current?
    python scripts/build_results.py --run out --out out/summary.json   # your own run (AIGW_OUT)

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


def first_call(run):
    name, t = run.any_log('s01_provision', 'Foundry account')
    dep = re.findall(r'deployment create .*\n\s+\(([\d.]+) s\)', t)
    chat, resp, nokey, sol = (run.raw(n) for n in ('s01b_first_call_chat.json', 's01b_first_call_responses.json',
                                                   's01b_no_key.json', 's01b_sol_call.json'))
    gw = run.raw('s01_gateway.json')
    run.log('s01b_first_call', 'STAGE1B')
    return {
        'log': name,
        'gateway': {'sku': gw['sku']['name'], 'location': gw['location'], 'identity': gw['identity']['type']},
        'foundry_account_seconds': num(one(r'Foundry account \S+ is ready \(([\d.]+) s\)', t, 'Foundry account time')),
        'deployment_seconds': [num(x) for x in dep],
        'chat': {'status': chat['status'], 'seconds': chat['seconds'], 'served_model': chat['headers']['x-ms-served-model'],
                 'total_tokens': chat['body']['usage']['total_tokens']},
        'responses': {'status': resp['status'], 'model': resp['model'], 'total_tokens': resp['usage']['total_tokens']},
        'no_key': {'status': nokey['status'], 'message': nokey['body']['message']},
        'gpt_6_sol': {'status': sol['status'], 'seconds': sol['seconds'], 'served_model': sol['headers']['x-ms-served-model']},
    }


def alias_weights_priority(run):
    name, t = run.log('s02_weights', 'STAGE2')
    weighted_cmd = one(r'^PS> az aigateway model-alias set .*-n chat .*$', t, 'weighted alias command')
    weights = dict(re.findall(r'resource-id="\$MODELS/([\w.-]+)" priority=\d+ weight=(\d+)', weighted_cmd))
    groups = blocks(t, r'^Sending (\d+) requests with "model": "chat"', r'^\s*(\d+)\s+(\S+)\s*$')
    if len(groups) != 2:
        raise Missing(f's02: expected 2 request lists, found {len(groups)}')
    split, prio = groups
    return {
        'log': name,
        'weights': {k: int(v) for k, v in weights.items()},
        'weighted': {'requests': len(split['rows']), 'served': counts(m for _, m in split['rows']),
                     'positions_gpt_6_sol': [int(i) for i, m in split['rows'] if m.startswith('gpt-6-sol')]},
        'priority': {'requests': len(prio['rows']), 'served': counts(m for _, m in prio['rows'])},
    }


def gateway_model_selection(run):
    name, t = run.log('s03_auto', 'STAGE3')
    tabs = blocks(t, r'^Sending 10 prompts with "model": "auto"',
                  r'^\s*(\d+)\s+(simple|hard)\s+(\S+)\s+(\d+)\s+(\d+)\s+(.*)$')
    if len(tabs) != 3:
        raise Missing(f's03: expected 3 prompt tables, found {len(tabs)}')
    out = {}
    for key, tab in zip(('balanced', 'cost', 'caller_quality'), tabs):
        rows = tab['rows']
        out[key] = {
            'simple': counts(m for _, k, m, *_ in rows if k == 'simple'),
            'hard': counts(m for _, k, m, *_ in rows if k == 'hard'),
            'hard_output_tokens': [int(o) for _, k, _, _, o, _ in rows if k == 'hard'],
        }
    alias = run.raw('s03_alias_balanced.json')['properties']
    refused = run.raw('s03_override_refused.json')
    single = run.raw('s03b_single_calls.json')
    retry = run.raw('s03c_retry_simple.json')
    run.log('s03b_single_calls', 'STAGE3B')
    run.log('s03c_retry_simple', 'STAGE3C')
    return {
        'log': name,
        'prompts': {'simple': 5, 'hard': 5},
        'alias': {'objective': alias['autoModelSelection']['objective'],
                  'candidates': [b['selectorModelName'] for b in alias['backendModels']]},
        'runs': out,
        'override_refused': {'status': refused['status'], 'code': json.loads(refused['content'])['error']['code']},
        'single_hard': {'status': single['hard']['status'], 'seconds': single['hard']['seconds'],
                        'router_model': single['hard']['headers']['x-ms-model-router-model'],
                        'router_mode': single['hard']['headers']['x-ms-model-router-mode']},
        'single_simple_first': {'status': single['simple']['status'], 'seconds': single['simple']['seconds'],
                                'error': single['simple']['body']['error']},
        'single_simple_retries': [{'status': r['status'], 'seconds': r['seconds'], 'served_model': r['headers']['x-ms-served-model']}
                                  for r in retry],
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


def token_limit_and_cost_budget(run):
    name, t = run.log('s05_limits', 'STAGE5')
    tok = block(t, 'trigger-token-limit.ps1', r'^\s+(\d+)\s+(\d{3})\s+(\S+)\s+(\S+)\s+(\S+)\s*$')
    admitted = [int(x[3]) for x in tok if x[1] == '200']
    blocked = [x for x in tok if x[1] == '429']
    cost_tabs = blocks(t, r'trigger-cost-limit\.ps1', r'^\s+(\d+)\s+(\d{3})\s+(\S+)\s+(\S+)\s+(.*)$')
    if len(cost_tabs) != 2:
        raise Missing(f's05: expected 2 cost tables, found {len(cost_tabs)}')
    dev, bot = (tab['rows'] for tab in cost_tabs)
    consumed = [float(re.search(r'x-cost-per-day-consumed=([\d.]+)', x[4]).group(1)) for x in dev if x[1] == '200']
    tp, t429, other = run.raw('s05_token_policy.json'), run.raw('s05_token_429.json'), run.raw('s05_token_other_caller.json')
    cp, c403 = run.raw('s05_cost_policy.json'), run.raw('s05_cost_403.json')
    start, end = window(t)
    win = {'start': start.strftime('%Y-%m-%dT%H:%M:%SZ'), 'end': end.strftime('%Y-%m-%dT%H:%M:%SZ')}
    mini = per_deployment(metric_rows(run), win, ('gpt-5.4-mini',))['gpt-5.4-mini']
    ok = len(admitted) + (1 if other['status'] == 200 else 0) + sum(1 for x in dev if x[1] == '200') + sum(1 for x in bot if x[1] == '200')
    refused = len(blocked) + 1 + sum(1 for x in dev if x[1] == '403') + 1
    token = {
        'log': name,
        'limit_tokens_per_minute': tp['count'], 'period': tp['period'], 'counter': tp['counterKey'],
        'admitted': len(admitted), 'admitted_tokens': admitted, 'admitted_tokens_sum': sum(admitted),
        'tokens_past_limit': sum(admitted) - tp['count'],
        'tokens_before_last_admitted': sum(admitted[:-1]),
        'blocked_request': int(blocked[0][0]), 'blocked_retry_after_s': int(blocked[0][2]),
        'next_call': {'status': t429['status'], 'retry_after_s': int(t429['headers']['Retry-After']), 'message': t429['body']['message']},
        'other_key': {'status': other['status'], 'total_tokens': other['body']['usage']['total_tokens']},
    }
    cost = {
        'log': name,
        'budget_usd_per_day': cp['amount'], 'period': cp['period'], 'override_usd_per_day': cp['overrides'][0]['amount'],
        'app_dev': {'requests': len(dev), 'status': counts(x[1] for x in dev), 'consumed_usd': consumed,
                    'consumed_after_admitted_usd': round(sum(consumed), 6),
                    'first_refused': min(int(x[0]) for x in dev if x[1] == '403')},
        'refused_call': {'status': c403['status'], 'message': c403['body']['message']},
        'support_bot': {'requests': len(bot), 'status': counts(x[1] for x in bot)},
    }
    monitor = {'window': win, 'gpt_5_4_mini_requests_counted': mini, 'requests_answered_200': ok, 'requests_refused': refused}
    return token, cost, monitor


def failover(run):
    name, t = run.log('s06_failover', 'STAGE6')
    bursts = blocks(t, r'^Sending \d+ requests with "model": "chat-failover"', r'^(\d+)\s+(\d+)s\s+(\d{3})\s+(\S+)\s+(\S+)\s*$')
    if len(bursts) != 3:
        raise Missing(f's06: expected 3 bursts, found {len(bursts)}')

    def summary(rows):
        return {'requests': len(rows), 'outcomes': counts(f'{s} {m}' if s == '200' else s for _, _, s, m, _ in rows),
                'retry_after_s': sorted({int(r) for *_, r in rows if r != '-'}),
                'served_by_primary_at': [int(i) for i, _, s, m, _ in rows if s == '200' and m.startswith('gpt-5.4-mini')],
                'served_by_secondary_at': [int(i) for i, _, s, m, _ in rows if s == '200' and m.startswith('gpt-6-sol')],
                'refused_at': [int(i) for i, _, s, _, _ in rows if s != '200']}
    alias = run.raw('s06_alias_failover.json')['properties']
    mets = [(m, int(s), int(n)) for m, s, n in re.findall(r'^(\d\d:\d\d)\s+status (\d{3})\s+(\d+)$', t, re.M)]
    return {
        'log': name,
        'primary_capacity': int(one(r'--deployment-name gpt-5\.4-mini-tiny .*--sku-capacity (\d+)', t, 'tiny capacity')),
        'no_rule': summary(bursts[0]['rows']), 'with_rule': summary(bursts[1]['rows']),
        'after_wait': {**summary(bursts[2]['rows']), 'wait_s': int(one(r'^Waiting (\d+) s: the primary is excluded', t, 'wait'))},
        'rule': {'max_retry_attempts': alias['maxRetryAttempts'], 'when': alias['failures'][0]['when'],
                 'exclude_for': alias['failures'][0]['excludeFor'],
                 'exclude_for_seconds': int(one(r'^PT(\d+)S$', alias['failures'][0]['excludeFor'], 'excludeFor'))},
        'primary_metrics_utc': [{'minute': m, 'status': s, 'requests': n} for m, s, n in mets],
    }


def content_safety(run):
    pol = run.raw('s07_policy_strict_violence.json')
    _, t7 = run.log('s07_content_safety', 'STAGE7')
    _, t7b = run.log('s07b_content_safety_block', 'STAGE7B')
    _, t7d = run.log('s07d_content_safety_alias', 'STAGE7D')
    lab = [r for r in block(t7, 'test-content-safety.ps1', r'^(neutral|fiction)\s+(\d{3})\s+(\w+)\s', stop=r'^PS>')]
    custom = block(t7b, 'test-content-safety.ps1', r'^(neutral|fiction|custom)\s+(\d{3})\s+(\w+)\s', stop=r'^PS>')
    probe, alias = run.raw('s07c_probe.json'), run.raw('s07d_probe.json')
    news = probe['news']
    inner = news['body']['error']['innererror']['content_filter_result']
    return {
        'policy': {k: pol[k] for k in ('hateSeverity', 'sexualSeverity', 'selfHarmSeverity', 'violenceSeverity', 'scope')},
        'lab_prompts': [{'prompt': p, 'status': int(s)} for p, s, _ in lab],
        'custom_prompts': [{'prompt': p, 'status': int(s)} for p, s, _ in custom],
        'boxing': {'status': probe['boxing']['status'],
                   'foundry_violence_prompt': probe['boxing']['body']['prompt_filter_results'][0]['content_filter_results']['violence']['severity']},
        'news': {'status': news['status'], 'code': news['body']['error']['code'], 'rai_invoked': news['headers'].get('x-ms-rai-invoked'),
                 'region': news['headers'].get('x-ms-region'), 'violence': inner['violence']['severity']},
        'retries': {'waits_s': [int(w) for w in re.findall(r'^Waiting (\d+) s$', t7d, re.M)],
                    'model_policy_status': alias['model_policy']['status'],
                    'alias_policy_status': alias['alias_policy']['status'],
                    'alias_policy': alias['alias']['properties']['policies'][0]['violenceSeverity']},
    }


def mcp(run):
    name, t = run.log('s08_mcp', 'STAGE8')
    srv = run.raw('s08_mcp_server.json')['properties']
    rate = block(t, 'trigger-request-rate.ps1', r'^\s+(\d+)\s+(\S+)\s+(\d{3})\s+(\S+)\s*$')
    return {
        'log': name,
        'tools_published': [int(x) for x in re.findall(r'^(\d+) tools published$', t, re.M)],
        'asked_protocol': one(r'initialize, protocolVersion ([\d-]+)', t, 'asked protocol'),
        'answered_protocol': one(r'"result":\{"protocolVersion":"([\d-]+)"', t, 'answered protocol'),
        'unsupported_header': {'version': one(r'tools/list with MCP-Protocol-Version ([\d-]+)', t, 'header'),
                               'status': int(one(r'^HTTP (\d{3})\s+\{ "statusCode": 400, "message": "Unsupported MCP-Protocol-Version" \}', t, '400'))},
        'allow_list': srv['allowList'], 'block_list': srv['blockList'], 'versions': srv['versions'],
        'blocked_tool_code': same(r'denial":\{"code":"(\w+)"', t, 'tool denial'),
        'blocked_server_code': one(r'❌ initialize returned an error: .*"code":"(AccessBlockedByGateway)"', t, 'server denial'),
        'rate_limit': {'count': srv['policies'][0]['count'], 'period': srv['policies'][0]['period'],
                       'period_seconds': int(one(r'^PT(\d+)S$', srv['policies'][0]['period'], 'period')),
                       'answered_before_429': sum(1 for _, _, s, _ in rate if s != '429'),
                       'tools_list_answered': sum(1 for _, m, s, _ in rate if m == 'tools/list' and s != '429'),
                       'statuses': [int(s) for _, _, s, _ in rate],
                       'retry_after_s': [int(r) for _, _, s, r in rate if s == '429']},
    }


def entra(run):
    name, t = run.log('s09_entra', 'STAGE9')
    e = run.raw('s09_entra.json')
    return {
        'log': name,
        'scope': e['claims']['scp'],
        'no_role': e['no_role']['status'],
        'role': same(r'^Role:\s+(.+?) \([0-9a-f-]{36}\)$', t, 'role'),
        'alias_role': {'gpt_5_4_mini': e['alias_role_mini']['status'], 'gpt_6_sol': e['alias_role_sol']['status'],
                       'seconds_to_200': int(one(r'^\s+\+\s*(\d+) s\s+gpt-5\.4-mini: HTTP 200$', t, 'alias wait'))},
        'workspace_role': {'gpt_6_sol': e['workspace_role_sol']['status'],
                           'seconds_to_200': int(one(r'^\s+\+\s*(\d+) s\s+gpt-6-sol: HTTP 200$', t, 'workspace wait'))},
        'wrong_audience': {'status': e['wrong_audience']['status'], 'message': json.loads(e['wrong_audience']['text'])['message']},
    }


def monitoring(run):
    name, t = run.log('s10_monitoring', 'STAGE10')
    traffic = block(t, 'generate-traffic.ps1', r'^\s+(\S+)\s+(\S+(?:: \S+)?)\s+(\d{3}(?: isError)?)\s+(.+)$')
    _, tc = run.log('s10c_kql', 'STAGE10C')
    starter = block(tc, "contains '/models/'", r'^(\d+)\s+(\S+)\s+(\d{3})\s*$')
    routes = block(tc, 'summarize Spans = count() by Route', r'^(\S*)\s+(\d+)\s+(\d{3}|None)\s*$')
    b = run.raw('s10b_kql.json')
    return {
        'log': name,
        'traffic': [{'request': r, 'target': g, 'status': s} for r, g, s, _ in traffic],
        'traffic_status_counts': counts(s for _, _, s, _ in traffic),
        'stage10_query': 'no rows: the double-quoted KQL failed through az.cmd' if 'SYN0002' in t else 'rows',
        'stage10_poll_minutes': int(m.group(1)) if (m := re.search(r'^No spans after (\d+) minutes', t, re.M)) else 0,
        'calls_by_model_status': [{'calls': int(c), 'model': m, 'status': int(s)} for c, m, s in starter],
        'spans_by_route': [{'route': r or '(none)', 'spans': int(n), 'status': s} for r, n, s in routes],
        'rows': {x['$table']: int(x['Rows']) for x in b['tables']},
    }


def foundry_project(run):
    name, t = run.log('s11_foundry_connection', 'STAGE11')
    raw = run.raw('s11_foundry_connection.json')
    chat = raw['chat']
    body = bytes(chat['body']).decode('utf-8') if isinstance(chat['body'], list) else json.dumps(chat['body'])
    calls = re.findall(r'^\S+ #(\d): (\d{3})(?:\s+tokens (\d+)|, retry after (\d+) s)', t, re.M)
    return {
        'log': name,
        'connection': {k: raw['connection'][k] for k in ('category', 'authType')},
        'responses': {'status': raw['responses']['status'],
                      'wait_before_first_call_s': int(one(r'^Waiting (\d+) s for the project role', t, 'role wait')),
                      'first_call_seconds': int(one(r'^HTTP 200 \(\+(\d+) s\)', t, 'responses time'))},
        'chat_completions': {'status': chat['status'], 'code': json.loads(body)['error']['code']},
        'token_limit_per_minute': int(one(r'set-token-limit --ids <model gpt-5\.4-mini> --token-limit (\d+)', t, 'limit')
                                      if '<model gpt-5.4-mini>' in t else one(r'--token-limit (\d+) --token-period minute', t, 'limit')),
        'calls': [{'n': int(n), 'status': int(s), **({'tokens': int(k)} if k else {'retry_after_s': int(r)})} for n, s, k, r in calls],
        'tokens_admitted_sum': sum(int(k) for _, s, k, _ in calls if k),
    }


STAGES = [('s01_provision', None), ('s01b_first_call', 'STAGE1B'), ('s02_weights', 'STAGE2'), ('s03_auto', 'STAGE3'),
          ('s03b_single_calls', 'STAGE3B'), ('s03c_retry_simple', 'STAGE3C'), ('s05_limits', 'STAGE5'), ('s06_failover', 'STAGE6'),
          ('s07_content_safety', 'STAGE7'), ('s07b_content_safety_block', 'STAGE7B'), ('s07c_content_safety_probe', 'STAGE7C'),
          ('s07d_content_safety_alias', 'STAGE7D'), ('s08_mcp', 'STAGE8'), ('s09_entra', 'STAGE9'), ('s10_monitoring', 'STAGE10'),
          ('s10b_kql', 'STAGE10B'), ('s10c_kql', 'STAGE10C'), ('s11_foundry_connection', 'STAGE11')]


# README step -> stage scripts, and test -> source; documentation of this repository, not measurements.
STEPS = {3: ['s01_provision', 's01b_first_call'], 4: ['s02_weights'], 5: ['s03_auto', 's03b_single_calls', 's03c_retry_simple'],
         6: ['s05_limits'], 7: ['s06_failover'],
         8: ['s07_content_safety', 's07b_content_safety_block', 's07c_content_safety_probe', 's07d_content_safety_alias'],
         9: ['s08_mcp'], 10: ['s09_entra'], 11: ['s10_monitoring', 's10b_kql', 's10c_kql'], 12: ['s11_foundry_connection']}
TESTS = [(1, 'labs', [1, 2]), (2, 'lab', [22]), (3, 'lab', [28]), (4, 'lab', [6]), (5, 'lab', [7]), (6, 'lab', [29]),
         (7, 'lab', [8]), (8, 'labs', [4, 5]), (9, 'lab', [11]), (10, 'lab', [13]), (11, 'lab', [32])]


def stages(run):
    out = []
    for prefix, stamp in STAGES:
        name, t = run.any_log(prefix, 'Foundry account') if stamp is None else run.log(prefix, stamp)
        start, end = window(t)
        out.append({'stage': prefix, 'log': name, 'start_utc': start.strftime('%Y-%m-%dT%H:%M:%SZ'),
                    'end_utc': end.strftime('%Y-%m-%dT%H:%M:%SZ'), 'minutes': round((end - start).total_seconds() / 60, 1)})
    return out


def steps(st):
    by = {s['stage']: s for s in st}
    out = {}
    for n, names in STEPS.items():
        rows = [by[x] for x in names]
        out[str(n)] = {'stages': names, 'minutes': round(sum(r['minutes'] for r in rows), 1)}
        if len(rows) > 1:
            first, last = min(r['start_utc'] for r in rows), max(r['end_utc'] for r in rows)
            span = datetime.strptime(last, '%Y-%m-%dT%H:%M:%SZ') - datetime.strptime(first, '%Y-%m-%dT%H:%M:%SZ')
            out[str(n)]['wall_minutes'] = round(span.total_seconds() / 60, 1)
    return out


def build(base):
    run = Run(base)
    token, cost, monitor = token_limit_and_cost_budget(run)
    st = stages(run)
    return {
        'source': 'console/*.log and raw/*.json of one run, parsed by scripts/build_results.py',
        'tests': [{'test': n, 'source': s, 'labs': labs} for n, s, labs in TESTS],
        'stages': st,
        'steps': steps(st),
        'first_call': first_call(run),
        'alias_weights_priority': alias_weights_priority(run),
        'gateway_model_selection': gateway_model_selection(run),
        'token_limit': token,
        'cost_budget': cost,
        'limits_azure_monitor': monitor,
        'failover': failover(run),
        'content_safety': content_safety(run),
        'mcp': mcp(run),
        'entra': entra(run),
        'monitoring': monitoring(run),
        'foundry_project': foundry_project(run),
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
