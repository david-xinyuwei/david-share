"""Offline tests: no sign-in, no network. From the repository folder:

    python -m unittest discover -s tests -v

Two tests use PowerShell 7 when pwsh is on the path and skip that part otherwise.
"""
import hashlib
import json
import os
import py_compile
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / 'scripts'
RESULTS = ROOT / 'results'
PAIRS = [('README.md', 'README_CN.md'), ('docs/RESULTS.md', 'docs/RESULTS_CN.md'), ('docs/TESTING.md', 'docs/TESTING_CN.md')]
PAGES = [p for pair in PAIRS for p in pair] + ['NOTICE.md']
PWSH = shutil.which('pwsh')

# The placeholders that stand for the names of the test's resources in results/, and other names to put in their place.
OTHER_NAMES = {
    '<gateway-host-prefix>': 'gw-sample-abc123', '<gateway-host>': 'gw-sample-abc123.westus-01.ai.gateway.azure.com',
    '<resource-group>': 'rg-sample-test', '<gateway>': 'gw-sample', '<foundry-account>': 'foundrysample01',
    '<claude-foundry-account>': 'claude-sample', '<claude-resource-group>': 'rg-claude-sample',
    '<subscription-id-2>': '00000000-0000-0000-0000-000000000002', '<subscription-id>': '00000000-0000-0000-0000-000000000001',
    '<tenant-id>': '00000000-0000-0000-0000-0000000000aa', '<user-object-id>': '00000000-0000-0000-0000-0000000000bb',
    '<gateway-principal-id>': '00000000-0000-0000-0000-0000000000cc', '<project-principal-id>': '00000000-0000-0000-0000-0000000000dd',
    '<subscription-name-2>': 'sample-subscription-2', '<subscription-name>': 'sample-subscription', '<user>': 'someone@example.org',
    '<azure-config-dir-2>': '.azure-sample-2', '<azure-config-dir>': '.azure-sample',
}
# The Azure CLI's documentation example (MyResourceGroup, MyWebapp), printed by its extension installer in one log.
SAMPLE_IDS = {'0b1f6471-1bf0-4dda-aec3-111111111111'}
PRIVATE = {
    'subscription path with an ID': r'/subscriptions/([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})',
    'tenant ID field': r'"(?:tenantId|tenant_id|tid)"\s*:\s*"[0-9a-fA-F]{8}-',
    'account e-mail': r'[\w.+-]+@[\w-]+\.(?:onmicrosoft|microsoft)\.com\b',
    'JSON web token': r'\beyJ[A-Za-z0-9_-]{20,}\.',
    'connection string key': r'(?:Account|SharedAccess|Instrumentation)Key=',
    'local user path': r'\b[A-Za-z]:[\\/]+Users[\\/]',
    'key value': r'"(?:primaryKey|secondaryKey|key1|key2|api[-_]?key)"\s*:\s*"(?!<)[^"]{8,}"',
    'bearer token': r'Bearer\s+(?!<)[A-Za-z0-9._-]{20,}',
}


def read(rel):
    return (ROOT / rel).read_text(encoding='utf-8')


def build(run, out, *extra):
    p = subprocess.run([sys.executable, '-X', 'utf8', str(SCRIPTS / 'build_results.py'), '--run', str(run), '--out', str(out), *extra],
                       capture_output=True, text=True, encoding='utf-8')
    return p.returncode, (p.stdout + p.stderr).strip()


def copy_results(dst):
    for sub in ('console', 'raw'):
        shutil.copytree(RESULTS / sub, Path(dst) / sub)
    return Path(dst)


def without_code(text):
    text = re.sub(r'^```.*?^```[ \t]*$', '', text, flags=re.M | re.S)
    return re.sub(r'`[^`\n]*`', '', text)


def headings(text):
    out = []
    for line in re.sub(r'^```.*?^```[ \t]*$', '', text, flags=re.M | re.S).split('\n'):
        m = re.match(r'^(#{1,6})\s+(.+?)\s*$', line)
        if m:
            out.append((len(m.group(1)), m.group(2)))
    return out


def slugs(text):
    """GitHub's heading anchors: lower case, punctuation removed, spaces to hyphens, -1, -2 for repeats."""
    seen, out = {}, set()
    for _, title in headings(text):
        t = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', title).replace('`', '').strip().lower()
        t = re.sub(r'[^\w\- ]', '', t).replace(' ', '-')
        n = seen.get(t, 0)
        seen[t] = n + 1
        out.add(t if n == 0 else f'{t}-{n}')
    return out


def links(text):
    t = without_code(text)
    return re.findall(r'\]\(([^)\s]+)\)', t) + re.findall(r'<img src="([^"]+)"', t)


def structure(text):
    lines = text.split('\n')
    tables = []
    for i, line in enumerate(lines):
        if re.match(r'^\|(?:\s*:?-{3,}:?\s*\|)+\s*$', line):
            rows = 0
            while i + 1 + rows < len(lines) and lines[i + 1 + rows].startswith('|'):
                rows += 1
            tables.append((line.count('|') - 1, rows))
    images = [x.replace('-zh.png', '-en.png') for x in links(text) if x.endswith('.png') and not x.startswith('http')]
    local = sorted({re.sub(r'_CN\.md$', '.md', x.split('#')[0]) for x in links(text)
                    if not x.startswith(('http', '#', 'mailto:')) and not x.endswith('.png')})
    urls = sorted({re.sub(r'_CN\.md$', '.md', x.split('#')[0]) for x in links(text)
                   if x.startswith('http') and 'img.shields.io' not in x})
    code = re.findall(r'^```[^\n]*\n(.*?)^```[ \t]*$', text, flags=re.M | re.S)
    return {'heading levels': [lvl for lvl, _ in headings(text)], 'table columns and rows': tables, 'images': images,
            'links to files': local, 'web links': urls, 'code blocks': code}


class OfflineTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.summary_text = (RESULTS / 'summary.json').read_text(encoding='utf-8')
        cls.summary = json.loads(cls.summary_text)

    def test_summary_is_current(self):
        code, out = build(RESULTS, RESULTS / 'summary.json', '--check')
        self.assertEqual(code, 0, out)
        self.assertTrue(out.startswith('BUILD_RESULTS=CURRENT'), out)

    def test_builder_stops_on_a_missing_log(self):
        with tempfile.TemporaryDirectory() as t:
            run = copy_results(t)
            for p in (run / 'console').glob('s04e_reuse_window_c_*.log'):
                p.unlink()
            code, out = build(run, run / 'summary.json')
            self.assertEqual(code, 1, out)
            self.assertIn('BUILD_RESULTS=FAIL', out)
            self.assertIn('s04e_reuse_window_c', out)
            self.assertFalse((run / 'summary.json').exists())

    def test_builder_stops_on_a_missing_raw_file(self):
        with tempfile.TemporaryDirectory() as t:
            run = copy_results(t)
            (run / 'raw' / 's04c_reuse_calls.json').unlink()
            code, out = build(run, run / 'summary.json')
            self.assertEqual(code, 1, out)
            self.assertIn('BUILD_RESULTS=FAIL missing raw/s04c_reuse_calls.json', out)

    def test_builder_runs_without_the_optional_step_6(self):
        with tempfile.TemporaryDirectory() as t:
            run = copy_results(t)
            for p in (run / 'console').glob('s04f_messages_*.log'):
                p.unlink()
            (run / 'raw' / 's04f_messages.json').unlink()
            code, out = build(run, run / 'summary.json')
            self.assertEqual(code, 0, out)
            built = json.loads((run / 'summary.json').read_text(encoding='utf-8'))
            self.assertIsNone(built['messages_api_claude'])
            self.assertNotIn('6', built['steps'])
            for key in ('router_direct', 'own_deployments_first'):
                self.assertEqual(built[key], self.summary[key])

    def test_replay_summary_is_current(self):
        code, out = build(RESULTS / 'replay', RESULTS / 'replay' / 'summary.json', '--check')
        self.assertEqual(code, 0, out)
        self.assertTrue(out.startswith('BUILD_RESULTS=CURRENT'), out)

    def test_builder_does_not_depend_on_names(self):
        def swap(text):
            for old, new in OTHER_NAMES.items():
                text = text.replace(old, new)
            return text
        with tempfile.TemporaryDirectory() as t:
            run = copy_results(t)
            changed = 0
            for p in list((run / 'console').iterdir()) + list((run / 'raw').iterdir()):
                text = p.read_text(encoding='utf-8')
                if swap(text) != text:
                    p.write_text(swap(text), encoding='utf-8', newline='\n')
                    changed += 1
            self.assertGreater(changed, 5)
            code, out = build(run, run / 'summary.json')
            self.assertEqual(code, 0, out)
            self.assertEqual((run / 'summary.json').read_text(encoding='utf-8'), swap(self.summary_text))

    def test_a_newer_unfinished_log_is_ignored(self):
        with tempfile.TemporaryDirectory() as t:
            run = copy_results(t)
            done = sorted((run / 'console').glob('s04c_reuse_*.log'))[-1].read_text(encoding='utf-8')
            lines = done.split('\n')
            cut = '\n'.join(lines[:len(lines) // 2]) + '\n'
            self.assertNotIn('STAGE4C=DONE', cut)
            (run / 'console' / 's04c_reuse_20991231-235959.log').write_text(cut, encoding='utf-8', newline='\n')
            code, out = build(run, run / 'summary.json')
            self.assertEqual(code, 0, out)
            self.assertEqual((run / 'summary.json').read_text(encoding='utf-8'), self.summary_text)

    def test_pages_quote_the_summary(self):
        s = self.summary
        quotes = {
            'ranking time, lowest ms': s['router_direct']['latency_ms_all_calls']['min'],
            'ranking time, highest ms': s['router_direct']['latency_ms_all_calls']['max'],
            'calls of test 1': s['router_direct']['calls_total'],
            'window B, minutes after the deployment command': s['own_deployments_first']['minutes_after_deploy_command']['B'],
            'window C, minutes after the deployment command': s['own_deployments_first']['minutes_after_deploy_command']['C'],
            'Auto with the hard prompt through the Messages API, seconds': s['messages_api_claude']['auto_hard']['seconds'],
            'direct call to the Claude deployment, seconds': s['messages_api_claude']['direct_opus_5_5_fast']['seconds'],
            'Claude deployments listed': s['messages_api_claude']['deployments_listed'],
        }
        for page in ('README.md', 'README_CN.md'):
            text = read(page)
            for label, value in quotes.items():
                with self.subTest(page=page, value=label):
                    self.assertRegex(text, r'(?<![\d.,])' + re.escape(str(value)) + r'(?![\d])', f'{page} does not quote {label} = {value}')

    def test_languages_have_the_same_structure(self):
        for en, cn in PAIRS:
            a, b = structure(read(en)), structure(read(cn))
            for key in a:
                with self.subTest(page=en, part=key):
                    self.assertEqual(a[key], b[key], f'{en} and {cn} differ in {key}')

    def test_links_and_anchors_resolve(self):
        anchors = {}
        for page in PAGES:
            base = (ROOT / page).parent
            for target in links(read(page)):
                if target.startswith(('http://', 'https://', 'mailto:')):
                    continue
                path, _, anchor = target.partition('#')
                dest = (base / path).resolve() if path else (ROOT / page).resolve()
                with self.subTest(page=page, link=target):
                    self.assertTrue(dest.exists(), f'{page}: {target} does not exist')
                    if anchor and dest.suffix == '.md':
                        if dest not in anchors:
                            anchors[dest] = slugs(dest.read_text(encoding='utf-8'))
                        self.assertIn(unquote(anchor), anchors[dest], f'{page}: no heading for #{anchor} in {dest.name}')

    def test_images_are_listed_in_sources(self):
        listed = {e['file']: e for e in json.loads(read('images/SOURCES.json'))}
        files = {p.relative_to(ROOT).as_posix() for p in (ROOT / 'images').iterdir() if p.suffix == '.png'}
        self.assertEqual(set(listed), files)
        for name in files:
            data = (ROOT / name).read_bytes()
            with self.subTest(image=name):
                self.assertEqual(hashlib.sha256(data).hexdigest(), listed[name]['sha256'])
                self.assertEqual(list(struct.unpack('>II', data[16:24])), listed[name]['size'])

    def test_no_private_value(self):
        found = []
        for p in sorted(ROOT.rglob('*')):
            rel = p.relative_to(ROOT).as_posix()
            if not p.is_file() or p.suffix == '.png' or '__pycache__' in p.parts or rel.startswith(('out/', '.git/')):
                continue
            text = p.read_text(encoding='utf-8', errors='replace')
            for what, pattern in PRIVATE.items():
                for m in re.finditer(pattern, text):
                    if m.groups() and m.group(1).lower() in SAMPLE_IDS:
                        continue
                    found.append(f'{rel}:{text.count(chr(10), 0, m.start()) + 1}: {what}')
        self.assertEqual(found, [])

    def test_scripts_read_their_settings_from_the_environment(self):
        common = read('scripts/common.ps1')
        for var in ('ROUTER_LABS', 'ROUTER_RESOURCE_GROUP', 'ROUTER_FOUNDRY_ACCOUNT'):
            self.assertIn(f"Need '{var}'", common)
        for p in sorted(SCRIPTS.glob('*.ps1')):
            text = p.read_text(encoding='utf-8')
            with self.subTest(script=p.name):
                if p.name == 's04f_messages.ps1':
                    self.assertIn('ROUTER_CLAUDE_ACCOUNT', text)
                    self.assertIn('ROUTER_CLAUDE_RESOURCE_GROUP', text)
                elif p.name != 'common.ps1':
                    self.assertIn('. "$PSScriptRoot\\common.ps1"', text)
        metrics = read('scripts/s04d_metrics.py')
        self.assertIn('os.environ["ROUTER_RESOURCE_GROUP"]', metrics)
        self.assertIn('os.environ["ROUTER_FOUNDRY_ACCOUNT"]', metrics)
        self.assertIn('ROUTER_OUT', read('scripts/azh.py'))
        if not PWSH:
            self.skipTest('pwsh not found: the run without variables was not checked')
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith('ROUTER_')}
        p = subprocess.run([PWSH, '-NoProfile', '-NonInteractive', '-Command', f". '{SCRIPTS / 'common.ps1'}'"],
                           capture_output=True, text=True, encoding='utf-8', errors='replace', env=env)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn('Set the environment variable ROUTER_LABS (README, step 2)', p.stdout + p.stderr)

    def test_scripts_need_no_gateway(self):
        for p in sorted(SCRIPTS.iterdir()):
            if p.suffix not in ('.ps1', '.py'):
                continue
            text = p.read_text(encoding='utf-8')
            with self.subTest(script=p.name):
                self.assertNotRegex(text, r'\baz aigateway\b')
                self.assertNotIn('AIGW_', text)
                self.assertNotIn('$GATEWAY', text)
                self.assertNotIn('GatewayContext', text)
                self.assertNotIn('AI_GATEWAY_', text)

    def test_scripts_parse(self):
        with tempfile.TemporaryDirectory() as t:
            for p in sorted(SCRIPTS.glob('*.py')):
                py_compile.compile(str(p), cfile=str(Path(t) / (p.stem + '.pyc')), doraise=True)
        for p in sorted(SCRIPTS.glob('*.ps1')):
            for n, line in enumerate(p.read_text(encoding='utf-8').split('\n'), 1):
                if 'OTel' in line:
                    with self.subTest(script=p.name, line=n):
                        self.assertNotRegex(line, r'=~ "|\["|contains "', 'double quotes inside KQL fail through az.cmd on Windows')
        if not PWSH:
            self.skipTest('pwsh not found: PowerShell scripts were not parsed')
        cmd = ("foreach ($f in Get-ChildItem -LiteralPath '" + str(SCRIPTS) + "' -Filter *.ps1) { $t = $null; $e = $null; "
               "[void][System.Management.Automation.Language.Parser]::ParseFile($f.FullName, [ref]$t, [ref]$e); "
               "foreach ($x in $e) { $f.Name + ': ' + $x.Message } }")
        p = subprocess.run([PWSH, '-NoProfile', '-NonInteractive', '-Command', cmd], capture_output=True, text=True, encoding='utf-8', errors='replace')
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stdout.strip(), '')


if __name__ == '__main__':
    unittest.main()
