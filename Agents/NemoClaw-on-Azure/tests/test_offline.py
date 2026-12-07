"""Offline tests for Agents/NemoClaw-on-Azure.

Uses only the Python standard library. No Azure calls, no network access,
and no writes to the repository.
"""

from __future__ import annotations

import collections
import pathlib
import re
import shutil
import subprocess
import unittest
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROXY_JS = ROOT / "scripts" / "aoai-proxy.js"
CHAPTER_DIR = ROOT / "Pi-Agent-OpenClaw-Architecture"

FENCE_RE = re.compile(r"^(\s*)(`{3,}|~{3,})(.*)$")
LINK_RE = re.compile(
    r"!?\[([^\]]*)\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)|<img\s[^>]*?src=\"([^\"]+)\"[^>]*>",
    re.I,
)
COMMENT_RE = re.compile(r"(?:^|\s)(?:#|//|--)\s.*$")


def read_text(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def split_markdown(text: str) -> tuple[list[tuple[int, str]], list[tuple[str, list[str]]]]:
    """Split markdown into (prose_lines_with_lineno, fenced_code_blocks)."""
    prose: list[tuple[int, str]] = []
    blocks: list[tuple[str, list[str]]] = []
    cur: list[str] | None = None
    fence: str | None = None
    for lineno, raw in enumerate(text.splitlines(), 1):
        m = FENCE_RE.match(raw)
        if cur is None and m:
            cur = []
            fence = m.group(2)[0] * 3
            blocks.append((m.group(3).strip(), cur))
            continue
        if cur is not None:
            if raw.strip().startswith(fence) and raw.strip().strip(fence[0]) == "":
                cur = None
                fence = None
            else:
                cur.append(raw)
            continue
        prose.append((lineno, raw))
    return prose, blocks


def slugify_heading(heading: str) -> str:
    h = re.sub(r"<[^>]+>", "", heading)
    h = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", h)
    h = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", h)
    h = h.strip().lower()
    h = re.sub(r"[^\w\- ]", "", h)
    return h.replace(" ", "-")


def collect_anchors(prose: list[tuple[int, str]]) -> set[str]:
    seen: dict[str, int] = {}
    out: set[str] = set()
    for _, line in prose:
        m = re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", line)
        if m:
            s = slugify_heading(m.group(2))
            count = seen.get(s, 0)
            out.add(s if count == 0 else f"{s}-{count}")
            seen[s] = count + 1
        for anchor in re.findall(r'<a\s+(?:id|name)="([^"]+)"', line):
            out.add(anchor)
    return out


def extract_section_numbered_items(prose: list[tuple[int, str]], heading: str) -> list[str]:
    in_section = False
    items: list[str] = []
    started = False
    for _, line in prose:
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m and not line.startswith("###"):
            if in_section:
                break
            if m.group(1).strip() == heading:
                in_section = True
            continue
        if not in_section:
            continue
        if re.match(r"^\d+\.\s", line):
            items.append(line)
            started = True
        elif started and line.strip() and not line.startswith((" ", "\t")):
            break
    return items


def extract_numbers(text: str) -> set[str]:
    text = re.sub(r"\]\([^)]*\)", "]", text)
    text = re.sub(r"https?://\S+", "", text)
    return {
        n.replace(",", "")
        for n in re.findall(r"(?<![\w.#])\d+(?:[.,]\d+)*(?![\w])", text)
        if not re.fullmatch(r"[1-9]", n)
    }


def simulate_aoai_proxy_route(
    req_url: str,
    authorization: str = "",
    aoai_path_prefix: str = "/openai",
    api_version: str = "2025-04-01-preview",
    default_model: str = "gpt-5.4",
) -> tuple[str, dict[str, str]]:
    """Mirror the header and path translation implemented in scripts/aoai-proxy.js."""
    api_key = authorization[7:] if authorization.startswith("Bearer ") else authorization
    parsed = urllib.parse.urlsplit(req_url)
    pathname = parsed.path

    if pathname in ("/v1/chat/completions", "/chat/completions"):
        target_path = (
            f"{aoai_path_prefix}/deployments/{default_model}/chat/completions"
            f"?api-version={api_version}"
        )
    elif pathname in ("/v1/responses", "/responses"):
        target_path = f"{aoai_path_prefix}/responses?api-version={api_version}"
    elif pathname in ("/v1/models", "/models"):
        target_path = f"{aoai_path_prefix}/models?api-version={api_version}"
    else:
        clean_path = re.sub(r"^/v1", "", pathname)
        target_path = f"{aoai_path_prefix}{clean_path}"
        if parsed.query:
            target_path = f"{target_path}?{parsed.query}"
        if "api-version" not in target_path:
            sep = "&" if "?" in target_path else "?"
            target_path = f"{target_path}{sep}api-version={api_version}"

    headers = {"api-key": api_key}
    return target_path, headers


class RepositoryStructureTests(unittest.TestCase):
    def test_root_readme_pair_uses_exact_filenames(self) -> None:
        self.assertTrue((ROOT / "README.md").is_file())
        self.assertTrue((ROOT / "README-CN.md").is_file())
        self.assertFalse((ROOT / "README_CN.md").exists())
        self.assertGreater((ROOT / "README.md").stat().st_size, 1000)
        self.assertGreater((ROOT / "README-CN.md").stat().st_size, 1000)

    def test_docs_pages_and_chinese_dual_backlinks(self) -> None:
        required_docs = [
            "docs/GUIDE.md",
            "docs/GUIDE_CN.md",
            "docs/TESTING.md",
            "docs/TESTING_CN.md",
        ]
        for rel in required_docs:
            path = ROOT / rel
            self.assertTrue(path.is_file(), f"Missing {rel}")
            text = read_text(path)
            self.assertIn("../README.md", text, f"{rel} must link back to ../README.md")
            if rel.endswith("_CN.md"):
                self.assertIn(
                    "../README-CN.md",
                    text,
                    f"{rel} must link back to ../README-CN.md",
                )

    def test_merged_chapter_folder_is_intact(self) -> None:
        self.assertTrue(CHAPTER_DIR.is_dir())
        for name in ("README.md", "README-CN.md", "EXTERNAL-SOURCES.md"):
            target = CHAPTER_DIR / name
            self.assertTrue(target.is_file(), f"Missing chapter file {name}")
            self.assertGreater(target.stat().st_size, 500)

    def test_proxy_script_exists_and_is_utf8(self) -> None:
        self.assertTrue(PROXY_JS.is_file())
        text = read_text(PROXY_JS)
        self.assertIn("http.createServer", text)


class ProxyScriptStaticTests(unittest.TestCase):
    def setUp(self) -> None:
        self.src = read_text(PROXY_JS)

    def test_shebang_status_and_invocation_header(self) -> None:
        first_line = self.src.splitlines()[0]
        # The preserved script opens with a JSDoc comment (no shebang) and runs via `node scripts/aoai-proxy.js`.
        if first_line.startswith("#!"):
            self.assertIn("node", first_line)
        else:
            self.assertTrue(first_line.startswith("/**"))
            self.assertIn("node aoai-proxy.js", self.src)

    def test_default_constants_and_placeholder_safety(self) -> None:
        self.assertIn(
            "process.env.AOAI_BASE || 'https://<your-aoai-resource>.openai.azure.com'",
            self.src,
        )
        self.assertIn("process.env.AOAI_PATH_PREFIX || '/openai'", self.src)
        self.assertIn("process.env.AOAI_API_VERSION || '2025-04-01-preview'", self.src)
        self.assertIn("process.env.AOAI_MODEL || 'gpt-5.4'", self.src)
        self.assertIn("process.env.PROXY_PORT || '9100'", self.src)
        # Ensure no real OpenAI/Azure secret pattern was committed.
        self.assertNotRegex(self.src, r"sk-[A-Za-z0-9]{20,}")

    def test_uses_only_node_builtin_modules(self) -> None:
        requires = set(re.findall(r"require\(['\"]([^'\"]+)['\"]\)", self.src))
        self.assertEqual(requires, {"http", "https", "url"})

    def test_header_translation_and_502_error_handling(self) -> None:
        self.assertIn("auth.startsWith('Bearer ') ? auth.slice(7) : auth", self.src)
        self.assertIn("'api-key': apiKey", self.src)
        self.assertIn("delete options.headers['authorization']", self.src)
        self.assertIn("delete options.headers['connection']", self.src)
        self.assertIn("res.writeHead(502)", self.src)
        self.assertIn("Proxy error:", self.src)

    def test_javascript_syntax_is_valid(self) -> None:
        node_bin = shutil.which("node")
        if node_bin:
            proc = subprocess.run(
                [node_bin, "--check", str(PROXY_JS)],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"node --check failed: {proc.stderr or proc.stdout}",
            )
        else:
            self.assertEqual(self.src.count("{"), self.src.count("}"))
            self.assertEqual(self.src.count("("), self.src.count(")"))


class ProxyRoutingSimulationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.src = read_text(PROXY_JS)

    def test_chat_completions_route_matches_script(self) -> None:
        self.assertIn("urlObj.pathname === '/v1/chat/completions'", self.src)
        self.assertIn("urlObj.pathname === '/chat/completions'", self.src)
        for path in ("/v1/chat/completions", "/chat/completions"):
            target, _ = simulate_aoai_proxy_route(path)
            self.assertEqual(
                target,
                "/openai/deployments/gpt-5.4/chat/completions?api-version=2025-04-01-preview",
            )

    def test_responses_route_matches_script(self) -> None:
        self.assertIn("urlObj.pathname === '/v1/responses'", self.src)
        self.assertIn("urlObj.pathname === '/responses'", self.src)
        for path in ("/v1/responses", "/responses"):
            target, _ = simulate_aoai_proxy_route(path)
            self.assertEqual(target, "/openai/responses?api-version=2025-04-01-preview")

    def test_models_route_matches_script(self) -> None:
        self.assertIn("urlObj.pathname === '/v1/models'", self.src)
        self.assertIn("urlObj.pathname === '/models'", self.src)
        for path in ("/v1/models", "/models"):
            target, _ = simulate_aoai_proxy_route(path)
            self.assertEqual(target, "/openai/models?api-version=2025-04-01-preview")

    def test_fallback_route_strips_v1_and_appends_api_version(self) -> None:
        self.assertIn("urlObj.pathname.replace(/^\\/v1/, '')", self.src)
        target, _ = simulate_aoai_proxy_route("/v1/embeddings")
        self.assertEqual(target, "/openai/embeddings?api-version=2025-04-01-preview")
        target_with_query, _ = simulate_aoai_proxy_route("/v1/deployments?limit=5")
        self.assertEqual(
            target_with_query,
            "/openai/deployments?limit=5&api-version=2025-04-01-preview",
        )

    def test_bearer_header_strips_prefix_for_api_key(self) -> None:
        _, headers = simulate_aoai_proxy_route(
            "/v1/chat/completions",
            authorization="Bearer demo-token-123",
        )
        self.assertEqual(headers, {"api-key": "demo-token-123"})
        _, raw_headers = simulate_aoai_proxy_route(
            "/v1/chat/completions",
            authorization="raw-key-456",
        )
        self.assertEqual(raw_headers, {"api-key": "raw-key-456"})


class EvidenceNumberParityTests(unittest.TestCase):
    def test_summary_result_numbers_exist_in_project_sources(self) -> None:
        source_corpus = "\n".join(
            read_text(p)
            for p in (
                ROOT / "docs" / "GUIDE.md",
                ROOT / "docs" / "GUIDE_CN.md",
                PROXY_JS,
                CHAPTER_DIR / "README.md",
                CHAPTER_DIR / "README-CN.md",
            )
        )
        source_nums = extract_numbers(source_corpus)

        for filename, section_name in (("README.md", "Results"), ("README-CN.md", "实现效果")):
            prose, _ = split_markdown(read_text(ROOT / filename))
            items = extract_section_numbered_items(prose, section_name)
            self.assertEqual(len(items), 4, f"{filename} should list 4 numbered results")
            for idx, item in enumerate(items, 1):
                item_nums = extract_numbers(item)
                self.assertTrue(item_nums, f"{filename} result {idx} has no multi-digit/decimal number")
                missing = sorted(item_nums - source_nums)
                self.assertEqual(
                    missing,
                    [],
                    f"{filename} result {idx} cites numbers absent from sources: {missing}",
                )

    def test_guide_preserves_nemoclaw_metrics(self) -> None:
        guide = read_text(ROOT / "docs" / "GUIDE.md")
        for token in (
            "Ubuntu 24.04",
            "v0.0.14",
            "v0.0.26",
            "v2026.3.11",
            "29dc654",
            "22.16+",
            "40GB+",
            "~3.8 GB",
            "~850 MB",
            "~12-15 GB",
            "ulimit 512",
            "9100",
            "gpt-5.4",
        ):
            self.assertIn(token, guide, f"docs/GUIDE.md missing {token}")

    def test_chapter_preserves_pi_openclaw_metrics(self) -> None:
        chapter = read_text(CHAPTER_DIR / "README.md")
        for token in (
            "257 packages",
            "13 seconds",
            "23 providers",
            "833",
            "24 lines",
            "under 50 lines",
            "fibonacci(10) = 55",
            "~300",
            "~336",
            "272K",
            "200K",
            "~22K",
            "20000",
            "16384",
            "2026.3.22",
        ):
            self.assertIn(token, chapter, f"chapter README missing {token}")

    def test_bilingual_readme_structural_parity(self) -> None:
        en_prose, en_blocks = split_markdown(read_text(ROOT / "README.md"))
        cn_prose, cn_blocks = split_markdown(read_text(ROOT / "README-CN.md"))

        en_headings = collections.Counter(
            len(m.group(1)) for _, l in en_prose if (m := re.match(r"^(#{1,6})\s", l))
        )
        cn_headings = collections.Counter(
            len(m.group(1)) for _, l in cn_prose if (m := re.match(r"^(#{1,6})\s", l))
        )
        self.assertEqual(en_headings, cn_headings)

        sep_re = re.compile(r"^\s*\|?(\s*:?-{3,}:?\s*\|)+\s*:?-{0,}:?\s*\|?\s*$")
        en_tables = [l.count("|") - 1 for _, l in en_prose if sep_re.fullmatch(l)]
        cn_tables = [l.count("|") - 1 for _, l in cn_prose if sep_re.fullmatch(l)]
        self.assertEqual(en_tables, cn_tables)

        self.assertEqual(len(en_blocks), len(cn_blocks))
        for idx, (a, b) in enumerate(zip(en_blocks, cn_blocks), 1):
            self.assertEqual(a[0], b[0], f"code block {idx} language differs")
            a_key = [COMMENT_RE.sub("", line).strip() for line in a[1] if COMMENT_RE.sub("", line).strip()]
            b_key = [COMMENT_RE.sub("", line).strip() for line in b[1] if COMMENT_RE.sub("", line).strip()]
            self.assertEqual(a_key, b_key, f"code block {idx} non-comment lines differ")


class DocsBacklinkAndAnchorTests(unittest.TestCase):
    def _assert_links_resolve(self, rel_path: str) -> None:
        page = ROOT / rel_path
        prose, _ = split_markdown(read_text(page))
        own_anchors = collect_anchors(prose)
        for lineno, line in prose:
            for match in LINK_RE.finditer(line):
                raw = (match.group(2) or match.group(3) or "").strip()
                if not raw or re.match(r"^[a-z][a-z0-9+.-]*:", raw, re.I):
                    continue
                target_part, _, frag = raw.partition("#")
                if not target_part:
                    self.assertIn(
                        urllib.parse.unquote(frag),
                        own_anchors,
                        f"{rel_path}:{lineno} broken anchor #{frag}",
                    )
                    continue
                resolved = (page.parent / urllib.parse.unquote(target_part.split("?")[0])).resolve()
                self.assertTrue(
                    resolved.exists(),
                    f"{rel_path}:{lineno} broken link {raw} -> {resolved}",
                )
                if frag and resolved.is_file() and resolved.suffix.lower() == ".md":
                    target_prose, _ = split_markdown(read_text(resolved))
                    target_anchors = collect_anchors(target_prose)
                    self.assertIn(
                        urllib.parse.unquote(frag),
                        target_anchors,
                        f"{rel_path}:{lineno} broken cross-file anchor {raw}",
                    )

    def test_root_readme_links_and_anchors(self) -> None:
        self._assert_links_resolve("README.md")
        self._assert_links_resolve("README-CN.md")

    def test_docs_links_and_anchors(self) -> None:
        for rel in ("docs/GUIDE.md", "docs/GUIDE_CN.md", "docs/TESTING.md", "docs/TESTING_CN.md"):
            self._assert_links_resolve(rel)


if __name__ == "__main__":
    unittest.main()
