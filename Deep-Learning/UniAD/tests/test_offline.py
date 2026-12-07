import ast
import pathlib
import re
import statistics
import unittest
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent.parent

LOG_LINE_RE = re.compile(
    r'Epoch \[(\d+)\]\[(\d+)/(\d+)\].*?time: ([\d.]+),.*?memory: (\d+),.*?loss: ([\d.]+),.*?grad_norm: ([\d.]+)'
)
LINK_RE = re.compile(
    r'!?\[([^\]]*)\]\(\s*<?([^)\s>]+)>?(?:\s+"[^"]*")?\s*\)|<img\s[^>]*?src="([^"]+)"[^>]*>',
    re.I,
)
FENCE_RE = re.compile(r'^\s*(`{3,}|~{3,})')


def read_text_auto(path: pathlib.Path) -> str:
    raw = path.read_bytes()
    if raw.startswith((b'\xff\xfe', b'\xfe\xff')):
        return raw.decode('utf-16')
    return raw.decode('utf-8-sig')


def prose_lines(text: str):
    out, fence = [], None
    for idx, line in enumerate(text.splitlines(), 1):
        m = FENCE_RE.match(line)
        if fence is None and m:
            fence = m.group(1)[0] * 3
            continue
        if fence is not None:
            if line.strip().startswith(fence) and line.strip().strip(fence[0]) == '':
                fence = None
            continue
        out.append((idx, line))
    return out


def extract_sections(lines):
    secs, cur = [], None
    for idx, line in lines:
        m = re.match(r'^##\s+(.+?)\s*$', line)
        if m and not line.startswith('###'):
            cur = (m.group(1).strip(), [])
            secs.append(cur)
            continue
        if cur is not None:
            cur[1].append((idx, line))
    return dict(secs)


def first_numbered_list(sec_lines):
    items, started = [], False
    for _, line in sec_lines:
        if re.match(r'^\d+\.\s', line):
            items.append(line)
            started = True
        elif started and line.strip() and not line.startswith((' ', '\t')):
            break
    return items


def parse_log_rows(log_path: pathlib.Path):
    rows = []
    for line in log_path.read_text(encoding='utf-8', errors='replace').splitlines():
        m = LOG_LINE_RE.search(line)
        if m:
            rows.append({
                'epoch': int(m.group(1)),
                'iter': int(m.group(2)),
                'total_iter': int(m.group(3)),
                'time': float(m.group(4)),
                'memory': int(m.group(5)),
                'loss': float(m.group(6)),
                'grad_norm': float(m.group(7)),
            })
    return rows


def build_15iter_samples():
    """Replicate 04_Analysis_Scripts/generate_6epochs_comparison.py using stdlib only."""
    fp32 = {(r['epoch'], r['iter']): r for r in parse_log_rows(ROOT / '03_Logs' / 'fp32_test.log')}
    fp16 = {(r['epoch'], r['iter']): r for r in parse_log_rows(ROOT / '03_Logs' / 'fp16_test.log')}
    fa2 = {(r['epoch'], r['iter']): r for r in parse_log_rows(ROOT / '03_Logs' / 'flashattn_test_6epochs.log')}
    samples = []
    for epoch in range(1, 7):
        fp32_its = [it for e, it in fp32 if e == epoch]
        fp16_its = [it for e, it in fp16 if e == epoch]
        fa2_its = [it for e, it in fa2 if e == epoch]
        if not (fp32_its and fp16_its and fa2_its):
            continue
        max_it = min(max(fp32_its), max(fp16_its), max(fa2_its))
        target_its = list(range(15, max_it + 1, 15))
        if max_it not in target_its:
            target_its.append(max_it)
        for it in target_its:
            if (epoch, it) in fp32 and (epoch, it) in fp16 and (epoch, it) in fa2:
                samples.append((epoch, it, fp32[(epoch, it)], fp16[(epoch, it)], fa2[(epoch, it)]))
    return samples


class ProjectStructureTests(unittest.TestCase):
    def test_root_and_docs_pages_exist_and_link_back(self):
        required = [
            'README.md',
            'README-CN.md',
            'docs/RESULTS.md',
            'docs/RESULTS_CN.md',
            'docs/TESTING.md',
            'docs/TESTING_CN.md',
        ]
        for rel in required:
            self.assertTrue((ROOT / rel).is_file(), f'missing {rel}')
        for rel in ('docs/RESULTS.md', 'docs/TESTING.md'):
            txt = (ROOT / rel).read_text(encoding='utf-8')
            self.assertIn('(../README.md)', txt, f'{rel} must link back to ../README.md')
        for rel in ('docs/RESULTS_CN.md', 'docs/TESTING_CN.md'):
            txt = (ROOT / rel).read_text(encoding='utf-8')
            self.assertIn('(../README-CN.md)', txt, f'{rel} must link back to ../README-CN.md')
            self.assertIn('(../README.md)', txt, f'{rel} must also link back to ../README.md')

    def test_core_directories_and_chapter_exist(self):
        expected_dirs = [
            '01_Code',
            '02_Configs',
            '03_Logs',
            '04_Analysis_Scripts',
            '05_Results',
            '06_Documentation',
            'VAD-Training',
            'VAD-Training/images',
        ]
        for d in expected_dirs:
            self.assertTrue((ROOT / d).is_dir(), f'missing directory {d}')
        expected_files = [
            'deploy.sh',
            'deploy.ps1',
            '使用说明.md',
            '交付清单.md',
            'requirements.txt',
            'VAD-Training/readme.md',
            'VAD-Training/README-CN.md',
            'VAD-Training/images/5.png',
            'VAD-Training/images/6.png',
        ]
        for rel in expected_files:
            self.assertTrue((ROOT / rel).is_file(), f'missing file {rel}')

    def test_readme_questions_and_results_match(self):
        specs = [
            ('README.md', 'Purpose', 'Results'),
            ('README-CN.md', '目的', '实现效果'),
        ]
        for rel, p_sec, r_sec in specs:
            lines = prose_lines((ROOT / rel).read_text(encoding='utf-8'))
            secs = extract_sections(lines)
            self.assertIn(p_sec, secs, f'{rel} missing section {p_sec}')
            self.assertIn(r_sec, secs, f'{rel} missing section {r_sec}')
            questions = first_numbered_list(secs[p_sec])
            results = first_numbered_list(secs[r_sec])
            self.assertEqual(len(questions), 4, f'{rel} expected 4 questions, got {len(questions)}')
            self.assertEqual(len(results), 4, f'{rel} expected 4 results, got {len(results)}')
            for idx, item in enumerate(results, 1):
                self.assertRegex(item, r'\]\(#[^)]+\)', f'{rel} result {idx} missing anchor link')

    def test_relative_links_resolve(self):
        pages = [
            'README.md',
            'README-CN.md',
            'docs/RESULTS.md',
            'docs/RESULTS_CN.md',
            'docs/TESTING.md',
            'docs/TESTING_CN.md',
        ]
        for rel in pages:
            page_path = ROOT / rel
            lines = prose_lines(page_path.read_text(encoding='utf-8'))
            for lineno, line in lines:
                for m in LINK_RE.finditer(line):
                    raw = (m.group(2) or m.group(3) or '').strip()
                    if not raw or re.match(r'^[a-z][a-z0-9+.-]*:', raw, re.I) or raw.startswith('#'):
                        continue
                    target_rel = urllib.parse.unquote(raw.split('#', 1)[0].split('?', 1)[0])
                    resolved = (page_path.parent / target_rel).resolve()
                    self.assertTrue(
                        resolved.exists(),
                        f'{rel}:{lineno} broken relative target {raw} -> {resolved}',
                    )


class PythonSyntaxAndConfigTests(unittest.TestCase):
    def test_python_files_parse_with_ast(self):
        py_files = []
        for sub in ('01_Code', '02_Configs', '04_Analysis_Scripts', 'VAD-Training'):
            sub_dir = ROOT / sub
            if sub_dir.is_dir():
                py_files.extend(sorted(sub_dir.rglob('*.py')))
        self.assertGreaterEqual(len(py_files), 8)
        for pyf in py_files:
            src = read_text_auto(pyf)
            tree = ast.parse(src, filename=str(pyf))
            self.assertIsInstance(tree, ast.Module)

    def test_flash_attention_module_ast_definitions(self):
        src = read_text_auto(ROOT / '01_Code' / 'flash_attention.py')
        tree = ast.parse(src)
        classes = {node.name: node for node in tree.body if isinstance(node, ast.ClassDef)}
        self.assertIn('FlashMultiheadAttention', classes)
        self.assertIn('FlashCrossAttention', classes)
        for cname in ('FlashMultiheadAttention', 'FlashCrossAttention'):
            cls = classes[cname]
            bases = [b.id for b in cls.bases if isinstance(b, ast.Name)]
            self.assertIn('BaseModule', bases)
            methods = {n.name for n in cls.body if isinstance(n, ast.FunctionDef)}
            self.assertIn('__init__', methods)
            self.assertIn('forward', methods)
            dec_dump = [ast.dump(d) for d in cls.decorator_list]
            self.assertTrue(any('register_module' in d for d in dec_dump), f'{cname} missing register_module decorator')
        self.assertIn('flash_attn_qkvpacked_func', src)
        self.assertIn('flash_attn_func', src)

    def test_flashattn_and_fp16_configs(self):
        fa_src = read_text_auto(ROOT / '02_Configs' / 'base_track_map_flashattn.py')
        self.assertIn("type='FlashMultiheadAttention'", fa_src)
        self.assertIn("type='CustomMSDeformableAttention'", fa_src)
        self.assertIn('embed_dims=256', fa_src)
        self.assertIn('num_heads=8', fa_src)
        self.assertIn('loss_scale=512.', fa_src)
        self.assertIn('total_epochs = 6', fa_src)

        fp16_src = read_text_auto(ROOT / '02_Configs' / 'base_track_map_fp16.py')
        self.assertIn("loss_scale='dynamic'", fp16_src)

    def test_analysis_scripts_define_log_parser(self):
        for name in ('generate_6epochs_comparison.py', 'generate_simple_table.py'):
            src = read_text_auto(ROOT / '04_Analysis_Scripts' / name)
            tree = ast.parse(src)
            funcs = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
            self.assertIn('parse_training_log', funcs, f'{name} missing parse_training_log')
        main_src = read_text_auto(ROOT / '04_Analysis_Scripts' / 'generate_6epochs_comparison.py')
        for col in ('FP16_Speedup_vs_FP32', 'FA2_Speedup_vs_FP32', 'FA2_Speedup_vs_FP16'):
            self.assertIn(col, main_src)


class LogEvidenceParityTests(unittest.TestCase):
    def test_three_6epoch_logs_complete_and_env(self):
        for name in ('fp32_test.log', 'fp16_test.log', 'flashattn_test_6epochs.log'):
            text = (ROOT / '03_Logs' / name).read_text(encoding='utf-8', errors='replace')
            self.assertIn('GPU 0: NVIDIA H100 NVL', text)
            self.assertIn('PyTorch: 2.0.1+cu118', text)
            self.assertIn('Saving checkpoint at 6 epochs', text)
            epoch_lines = [l for l in text.splitlines() if 'Epoch [' in l]
            self.assertEqual(len(epoch_lines), 192, f'{name} expected 192 logged iter lines')
            self.assertFalse(any('loss: nan' in l for l in epoch_lines), f'{name} had loss: nan')

    def test_recompute_50_sample_6epoch_metrics_from_logs(self):
        samples = build_15iter_samples()
        self.assertEqual(len(samples), 50)

        fp32_time = statistics.mean(s[2]['time'] for s in samples)
        fp16_time = statistics.mean(s[3]['time'] for s in samples)
        fa2_time = statistics.mean(s[4]['time'] for s in samples)
        self.assertEqual(f'{fp32_time:.4f}', '4.1169')
        self.assertEqual(f'{fp16_time:.4f}', '3.2740')
        self.assertEqual(f'{fa2_time:.4f}', '3.1907')

        sp_fp16 = statistics.mean(s[2]['time'] / s[3]['time'] for s in samples)
        sp_fa2 = statistics.mean(s[2]['time'] / s[4]['time'] for s in samples)
        sp_fa2_fp16 = statistics.mean(s[3]['time'] / s[4]['time'] for s in samples)
        self.assertEqual(f'{sp_fp16:.3f}', '1.257')
        self.assertEqual(f'{sp_fa2:.3f}', '1.290')
        self.assertEqual(f'{sp_fa2_fp16:.3f}', '1.026')

        fp32_loss = statistics.mean(s[2]['loss'] for s in samples)
        fp16_loss = statistics.mean(s[3]['loss'] for s in samples)
        fa2_loss = statistics.mean(s[4]['loss'] for s in samples)
        self.assertEqual(f'{fp32_loss:.2f}', '115.67')
        self.assertEqual(f'{fp16_loss:.2f}', '97.78')
        self.assertEqual(f'{fa2_loss:.2f}', '93.69')

        fp32_grad = statistics.mean(s[2]['grad_norm'] for s in samples)
        fp16_grad = statistics.mean(s[3]['grad_norm'] for s in samples)
        fa2_grad = statistics.mean(s[4]['grad_norm'] for s in samples)
        self.assertEqual(f'{fp32_grad:.2f}', '83.05')
        self.assertEqual(f'{fp16_grad:.2f}', '236.99')
        self.assertEqual(f'{fa2_grad:.2f}', '231.14')

        fp32_mem_gb = statistics.mean(s[2]['memory'] for s in samples) / 1024.0
        fp16_mem_gb = statistics.mean(s[3]['memory'] for s in samples) / 1024.0
        fa2_mem_gb = statistics.mean(s[4]['memory'] for s in samples) / 1024.0
        self.assertAlmostEqual(fp32_mem_gb, 48.33, places=2)
        self.assertAlmostEqual(fp16_mem_gb, 41.20, places=2)
        self.assertAlmostEqual(fa2_mem_gb, 39.91, places=2)

    def test_per_epoch_speedup_range_from_logs(self):
        samples = build_15iter_samples()
        expected = {
            1: '1.295',
            2: '1.291',
            3: '1.288',
            4: '1.291',
            5: '1.290',
            6: '1.287',
        }
        for ep, want in expected.items():
            ep_rows = [s for s in samples if s[0] == ep]
            got = statistics.mean(s[2]['time'] / s[4]['time'] for s in ep_rows)
            self.assertEqual(f'{got:.3f}', want, f'epoch {ep} speedup mismatch')

    def test_results_csv_files_present_or_lfs_pointer(self):
        expected_sizes = {
            'comparison_6epochs_15iter.csv': '5177',
            'comparison_with_speedup.csv': '8050',
        }
        for name, lfs_size in expected_sizes.items():
            p = ROOT / '05_Results' / name
            self.assertTrue(p.is_file(), f'missing {name}')
            txt = p.read_text(encoding='utf-8', errors='replace')
            if txt.startswith('version https://git-lfs.github.com/spec/v1'):
                self.assertIn('oid sha256:', txt)
                self.assertIn(f'size {lfs_size}', txt)
            else:
                lines = [l for l in txt.splitlines() if l.strip()]
                self.assertIn('FA2_Speedup_vs_FP32', lines[0])
                if name == 'comparison_6epochs_15iter.csv':
                    self.assertEqual(len(lines) - 1, 50)


class ReadmeEvidenceParityTests(unittest.TestCase):
    def test_readme_en_and_cn_headline_numbers_match_sources(self):
        en = (ROOT / 'README.md').read_text(encoding='utf-8')
        cn = (ROOT / 'README-CN.md').read_text(encoding='utf-8')
        uniad_src = (
            (ROOT / 'docs' / 'RESULTS.md').read_text(encoding='utf-8')
            + '\n'
            + (ROOT / '06_Documentation' / 'UniAD_FlashAttention2_Complete_Analysis_6Epochs.md').read_text(
                encoding='utf-8'
            )
        )
        vad_src = (ROOT / 'VAD-Training' / 'readme.md').read_text(encoding='utf-8')

        uniad_numbers = [
            '4.1169', '3.2740', '3.1907',
            '1.257', '1.290', '1.026',
            '115.67', '97.78', '93.69',
            '83.05', '236.99', '231.14',
            '48.32', '41.20', '39.91', '8.41', '17.4',
            '1.287', '1.295', '323',
        ]
        for num in uniad_numbers:
            self.assertIn(num, uniad_src, f'{num} missing from UniAD source docs')
            self.assertIn(num, en, f'{num} missing from README.md')
            self.assertIn(num, cn, f'{num} missing from README-CN.md')

        vad_numbers = ['25', '50', '200', '100', '1.5', '60']
        for num in vad_numbers:
            self.assertIn(num, vad_src, f'{num} missing from VAD-Training/readme.md')
            self.assertIn(num, en, f'{num} missing from README.md')
            self.assertIn(num, cn, f'{num} missing from README-CN.md')

    def test_vad_chapter_content_and_figures_intact(self):
        for rel in ('VAD-Training/readme.md', 'VAD-Training/README-CN.md'):
            txt = (ROOT / rel).read_text(encoding='utf-8')
            self.assertIn('2303.12077', txt)
            self.assertIn('25 KB', txt)
        for img in ('5.png', '6.png'):
            header = (ROOT / 'VAD-Training' / 'images' / img).read_bytes()[:8]
            is_png = header == b'\x89PNG\r\n\x1a\n'
            is_jpeg = header.startswith(b'\xff\xd8\xff')
            self.assertTrue(is_png or is_jpeg, f'{img} has unexpected image header {header!r}')


if __name__ == '__main__':
    unittest.main()
