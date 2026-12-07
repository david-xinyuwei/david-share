"""Offline tests for Agents/M365-Morning-Sweep. No M365, Azure, or network calls.

    python -m unittest discover -s tests -v

Verifies:
1. Static AST syntax, default constants, route branches, and embedded fallback HTML of live_server.py.
2. Pure helper logic and M365 auth-profile / account-cache state transitions with isolated stdlib stubs.
3. HTTP handler routing, Basic Auth enforcement, POST body bounds, and non-interactive error paths.
4. Screenshot asset integrity (PNG signatures) and evidence-number parity across README, docs, and code.
"""

import ast
import base64
import hashlib
import importlib.util
import io
import json
import os
import re
import sys
import tempfile
import types
import unittest
from email.message import Message
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
LIVE_SERVER_PATH = ROOT / "live_server.py"
CONSUMER_TENANT_ID = "9188040d-6c67-4c5b-b112-36a304b66dad"

EXPECTED_SCREENSHOTS = [
    "images/graph-auth-flow/01-device-code-enter-code.png",
    "images/graph-auth-flow/02-personal-account-email-code.png",
    "images/graph-auth-flow/04-personal-account-consent-permissions.png",
    "images/graph-auth-flow/05-personal-account-consent-real-redacted.png",
    "images/graph-auth-flow/06-personal-account-all-done-redacted.png",
]


def _make_stub_modules(token_cache_path: str):
    """Build minimal in-memory stubs for msal and morning_sweep without network or external deps."""
    fake_msal = types.ModuleType("msal")

    class _FakeTokenCache:
        def __init__(self):
            self._data = ""
            self.has_state_changed = False

        def deserialize(self, state):
            self._data = state

        def serialize(self):
            return self._data

    class _FakePublicClientApplication:
        def __init__(self, client_id, authority=None, token_cache=None):
            self.client_id = client_id
            self.authority = authority
            self.token_cache = token_cache

        def get_accounts(self):
            return []

        def remove_account(self, account):
            return None

        def initiate_device_flow(self, scopes=None):
            return {
                "user_code": "TEST-CODE",
                "verification_uri": "https://microsoft.com/devicelogin",
                "expires_in": 900,
                "interval": 5,
            }

        def acquire_token_silent(self, scopes, account=None):
            return None

    class _FakeConfidentialClientApplication:
        def __init__(self, client_id, authority=None, client_credential=None):
            self.client_id = client_id
            self.authority = authority
            self.client_credential = client_credential

        def acquire_token_for_client(self, scopes=None):
            return {"error": "invalid_client", "error_description": "stub"}

    fake_msal.SerializableTokenCache = _FakeTokenCache
    fake_msal.PublicClientApplication = _FakePublicClientApplication
    fake_msal.ConfidentialClientApplication = _FakeConfidentialClientApplication

    fake_ms = types.ModuleType("morning_sweep")
    fake_ms.TOKEN_CACHE_FILE = token_cache_path
    fake_ms.CLIENT_ID = ""
    fake_ms.AUTHORITY_TENANT = "organizations"
    fake_ms.GRAPH_AUTH_PROFILE = "enterprise"
    fake_ms.ENABLE_TEAMS = True
    fake_ms.USE_SP_AUTH = False
    fake_ms.SP_TENANT = ""
    fake_ms.SP_CLIENT_ID = ""
    fake_ms.SP_CLIENT_SECRET = ""
    fake_ms.SP_TARGET_USER = ""
    fake_ms.GRAPH_BASE = "https://graph.microsoft.com/v1.0"
    fake_ms.SCOPES = [
        "https://graph.microsoft.com/User.Read",
        "https://graph.microsoft.com/Mail.Read",
        "https://graph.microsoft.com/Mail.Send",
        "https://graph.microsoft.com/Calendars.Read",
        "https://graph.microsoft.com/Contacts.Read",
        "https://graph.microsoft.com/People.Read",
        "https://graph.microsoft.com/Chat.Read",
    ]
    for fn_name in (
        "get_token",
        "fetch_recent_emails",
        "fetch_today_calendar",
        "fetch_recent_chats",
        "fetch_user_profile",
        "fetch_people",
        "analyze_with_llm",
    ):
        setattr(fake_ms, fn_name, lambda *a, **kw: None)

    return fake_msal, fake_ms


def _load_live_server(tmp_dir: str):
    """Import live_server.py with isolated env, stubs, and restored working directory."""
    saved_cwd = os.getcwd()
    token_cache = os.path.join(tmp_dir, "token_cache.json")
    fake_msal, fake_ms = _make_stub_modules(token_cache)
    spec = importlib.util.spec_from_file_location("live_server_offline_test", LIVE_SERVER_PATH)
    module = importlib.util.module_from_spec(spec)
    try:
        with mock.patch.dict(sys.modules, {"msal": fake_msal, "morning_sweep": fake_ms}):
            spec.loader.exec_module(module)
    finally:
        os.chdir(saved_cwd)
    module.M365_CONFIG_FILE = os.path.join(tmp_dir, ".m365_connection.json")
    return module, fake_ms


def _invoke_handler(module, method: str, path: str, headers=None, body: bytes = b""):
    """Invoke Handler.do_GET or Handler.do_POST entirely in memory without opening a socket."""
    handler = module.Handler.__new__(module.Handler)
    msg = Message()
    for k, v in (headers or {}).items():
        msg[k] = v
    if body and "Content-Length" not in msg:
        msg["Content-Length"] = str(len(body))
    handler.headers = msg
    handler.path = path
    handler.rfile = io.BytesIO(body)
    handler.wfile = io.BytesIO()
    recorded = {"status": None, "headers": {}, "error": None}

    def send_response(code, message=None):
        recorded["status"] = code

    def send_header(key, value):
        recorded["headers"][key] = value

    def end_headers():
        return None

    def send_error(code, message=None):
        recorded["status"] = code
        recorded["error"] = message

    handler.send_response = send_response
    handler.send_header = send_header
    handler.end_headers = end_headers
    handler.send_error = send_error

    if method == "GET":
        handler.do_GET()
    elif method == "POST":
        handler.do_POST()
    else:
        raise ValueError(f"Unsupported method {method}")

    return recorded["status"], recorded["headers"], handler.wfile.getvalue()


def _basic_auth_header(user: str, password: str) -> dict:
    token = base64.b64encode(f"{user}:{password}".encode("utf-8")).decode("ascii")
    return {"Authorization": f"Basic {token}"}


class TestLiveServerAstAndConstants(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = LIVE_SERVER_PATH.read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.source, filename=str(LIVE_SERVER_PATH))

    def test_live_server_parses_and_defines_expected_symbols(self):
        top_funcs = {
            node.name for node in self.tree.body if isinstance(node, ast.FunctionDef)
        }
        expected_funcs = {
            "get_data_hash",
            "_json_response",
            "_delegated_scopes",
            "_channel_model",
            "_discover_all_cached_accounts",
            "_current_m365_status",
            "_persist_m365_expected_account",
            "_select_m365_account",
            "_disconnect_m365_account",
            "_get_graph_token_for_web_action",
            "_apply_m365_runtime_config",
            "run_analysis",
            "_start_refresh_now",
            "poll_and_analyze",
        }
        self.assertTrue(expected_funcs <= top_funcs)

        classes = {
            node.name: {
                m.name for m in node.body if isinstance(m, ast.FunctionDef)
            }
            for node in self.tree.body
            if isinstance(node, ast.ClassDef)
        }
        self.assertIn("Handler", classes)
        self.assertTrue({"check_auth", "require_auth", "do_GET", "do_POST"} <= classes["Handler"])

    def test_default_constants_and_limits_in_source(self):
        self.assertIn('os.getenv("PORT", "8088")', self.source)
        self.assertIn('os.getenv("DASHBOARD_USER", "admin")', self.source)
        self.assertIn('os.getenv("DASHBOARD_PASSWORD", "changeme")', self.source)
        self.assertIn('os.getenv("POLL_INTERVAL", "15")', self.source)
        self.assertIn('os.getenv("EMAIL_HOURS", "168")', self.source)
        self.assertIn("MAX_POST_BODY = 1048576", self.source)
        self.assertIn(CONSUMER_TENANT_ID, self.source)
        self.assertIn("1 <= hours <= 720", self.source)
        self.assertIn('api_version="2025-04-01-preview"', self.source)
        self.assertIn("max_completion_tokens=500", self.source)
        self.assertIn("r.status_code == 202", self.source)

    def test_public_paths_and_all_route_handlers_present(self):
        self.assertIn("public_paths = {'/api/health', '/api/schema'}", self.source)
        expected_paths = [
            "'/'",
            "'/dashboard.html'",
            "'/morning_sweep_dashboard.html'",
            "'/api/data'",
            "'/api/schema'",
            "'/api/health'",
            "'/api/m365/status'",
            "'/api/m365/connect/status'",
            "'/api/insights'",
            "'/api/m365/select'",
            "'/api/m365/disconnect'",
            "'/api/send-mail'",
            "'/api/optimize-draft'",
            "'/api/refresh'",
            "'/api/m365/connect/start'",
        ]
        for route in expected_paths:
            self.assertIn(route, self.source)

    def test_embedded_fallback_dashboard_html_polling_and_endpoints(self):
        html_assign = None
        for node in self.tree.body:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id == "DASHBOARD_HTML":
                        html_assign = ast.literal_eval(node.value)
        self.assertIsNotNone(html_assign)
        self.assertIn("fetch('/api/data')", html_assign)
        self.assertIn("fetch('/api/send-mail'", html_assign)
        self.assertIn("},10000);", html_assign)


class TestPureHelpersAndAuthProfiles(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._saved_env = dict(os.environ)
        for key in (
            "PORT",
            "DASHBOARD_USER",
            "DASHBOARD_PASSWORD",
            "POLL_INTERVAL",
            "EMAIL_HOURS",
            "CLIENT_ID",
            "TENANT_ID",
            "AUTHORITY_TENANT",
            "GRAPH_AUTH_PROFILE",
            "GRAPH_SCOPES",
            "ENABLE_TEAMS",
            "M365_ACCOUNT_EMAIL",
            "M365_DEFAULT_PERSONAL_EMAIL",
            "M365_DEFAULT_ENTERPRISE_EMAIL",
            "USE_SP_AUTH",
            "SP_TARGET_USER",
        ):
            os.environ.pop(key, None)
        self.mod, self.fake_ms = _load_live_server(self._tmp.name)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._saved_env)
        self._tmp.cleanup()

    def test_get_data_hash_is_deterministic_and_detects_subject_change(self):
        emails = [{"subject": "Q2 Review"}, {"subject": "Weekly Sync"}]
        chats = [{"id": "c1", "lastMessagePreview": {"createdDateTime": "2026-06-01T08:00:00Z", "body": {"content": "Hello team"}}}]
        h1 = self.mod.get_data_hash(emails, chats)
        h2 = self.mod.get_data_hash(emails, chats)
        self.assertEqual(h1, h2)
        self.assertEqual(len(h1), 32)
        changed = [{"subject": "Q2 Review (Updated)"}, {"subject": "Weekly Sync"}]
        self.assertNotEqual(h1, self.mod.get_data_hash(changed, chats))

    def test_get_data_hash_uses_first_50_chars_of_chat_preview_and_falls_back_to_id(self):
        prefix = "A" * 50
        c_short = [{"id": "c1", "lastMessagePreview": {"createdDateTime": "2026-06-01T09:00:00Z", "body": {"content": prefix + "tail1"}}}]
        c_same_prefix = [{"id": "c1", "lastMessagePreview": {"createdDateTime": "2026-06-01T09:00:00Z", "body": {"content": prefix + "tail2"}}}]
        c_diff_prefix = [{"id": "c1", "lastMessagePreview": {"createdDateTime": "2026-06-01T09:00:00Z", "body": {"content": "B" + prefix[1:]}}}]
        self.assertEqual(self.mod.get_data_hash([], c_short), self.mod.get_data_hash([], c_same_prefix))
        self.assertNotEqual(self.mod.get_data_hash([], c_short), self.mod.get_data_hash([], c_diff_prefix))

        no_preview_a = [{"id": "chat-101"}]
        no_preview_b = [{"id": "chat-102"}]
        expected = hashlib.md5(json.dumps(["chat-101"], sort_keys=True).encode()).hexdigest()
        self.assertEqual(self.mod.get_data_hash([], no_preview_a), expected)
        self.assertNotEqual(self.mod.get_data_hash([], no_preview_a), self.mod.get_data_hash([], no_preview_b))

    def test_delegated_scopes_personal_returns_6_and_omits_chat_read(self):
        scopes = self.mod._delegated_scopes("personal")
        self.assertEqual(len(scopes), 6)
        self.assertFalse(any(s.endswith("/Chat.Read") for s in scopes))
        # Even if enable_teams=True is passed, personal never includes Chat.Read
        self.assertEqual(self.mod._delegated_scopes("personal", enable_teams=True), scopes)

    def test_delegated_scopes_enterprise_returns_7_and_honors_disable_teams(self):
        scopes_full = self.mod._delegated_scopes("enterprise")
        self.assertEqual(len(scopes_full), 7)
        self.assertIn("https://graph.microsoft.com/Chat.Read", scopes_full)

        scopes_no_teams = self.mod._delegated_scopes("enterprise", enable_teams=False)
        self.assertEqual(len(scopes_no_teams), 6)
        self.assertNotIn("https://graph.microsoft.com/Chat.Read", scopes_no_teams)

    def test_channel_model_reflects_teams_availability(self):
        personal_channels = self.mod._channel_model("personal", False)
        self.assertEqual(len(personal_channels), 4)
        by_id = {c["id"]: c for c in personal_channels}
        self.assertEqual([by_id[k]["available"] for k in ("mail", "calendar", "people")], [True, True, True])
        self.assertFalse(by_id["teams"]["available"])
        self.assertIn("Personal Microsoft accounts", by_id["teams"]["reason"])

        ent_channels = self.mod._channel_model("enterprise", True)
        self.assertTrue(all(c["available"] for c in ent_channels))
        self.assertIsNone({c["id"]: c for c in ent_channels}["teams"]["reason"])

    def test_apply_and_persist_m365_runtime_config_isolated(self):
        scopes = self.mod._delegated_scopes("personal")
        self.mod._apply_m365_runtime_config(
            "personal", "consumers", "client-123", scopes, False, "alice@outlook.com"
        )
        saved = json.loads(Path(self.mod.M365_CONFIG_FILE).read_text(encoding="utf-8"))
        self.assertEqual(saved["env"]["GRAPH_AUTH_PROFILE"], "personal")
        self.assertEqual(saved["env"]["AUTHORITY_TENANT"], "consumers")
        self.assertEqual(saved["env"]["ENABLE_TEAMS"], "false")
        self.assertEqual(saved["env"]["M365_ACCOUNT_EMAIL"], "alice@outlook.com")
        self.assertEqual(self.fake_ms.GRAPH_AUTH_PROFILE, "personal")
        self.assertFalse(self.fake_ms.ENABLE_TEAMS)

        self.mod._persist_m365_expected_account("")
        updated = json.loads(Path(self.mod.M365_CONFIG_FILE).read_text(encoding="utf-8"))
        self.assertNotIn("M365_ACCOUNT_EMAIL", updated["env"])

    def test_current_m365_status_disconnected_and_app_only(self):
        status = self.mod._current_m365_status()
        self.assertEqual(status["connection_state"], "disconnected")
        self.assertFalse(status["connected"])
        self.assertEqual(len(status["channels"]), 4)

        self.fake_ms.USE_SP_AUTH = True
        sp_status = self.mod._current_m365_status()
        self.assertEqual(sp_status["connection_state"], "app_only")
        self.assertTrue(sp_status["connected"])

    def test_select_and_disconnect_without_cached_tokens(self):
        self.assertEqual(self.mod._select_m365_account(""), {"ok": False, "error": "username is required"})
        self.assertEqual(
            self.mod._select_m365_account("unknown@example.com"),
            {"ok": False, "error": "Account is not connected in this app"},
        )
        disc = self.mod._disconnect_m365_account("unknown@example.com")
        self.assertTrue(disc["ok"])
        self.assertEqual(disc["removed"], [])


class TestHttpHandlersOffline(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._saved_env = dict(os.environ)
        for key in ("PORT", "DASHBOARD_USER", "DASHBOARD_PASSWORD", "POLL_INTERVAL", "EMAIL_HOURS", "CLIENT_ID", "USE_SP_AUTH"):
            os.environ.pop(key, None)
        self.mod, self.fake_ms = _load_live_server(self._tmp.name)
        self.auth = _basic_auth_header(self.mod.AUTH_USER, self.mod.AUTH_PASS)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._saved_env)
        self._tmp.cleanup()

    def test_public_health_endpoint_without_auth(self):
        status, _, raw = _invoke_handler(self.mod, "GET", "/api/health")
        self.assertEqual(status, 200)
        payload = json.loads(raw.decode("utf-8"))
        self.assertEqual(payload["status"], "warming_up")
        self.assertEqual(payload["email_hours"], 168)
        self.assertEqual(payload["poll_interval"], 15)

        self.mod.current_data = {
            "priority_emails": [{"subject": "Test"}],
            "contact_profiles": [{"name": "Alex"}],
            "_meta": {"timestamp": "2026-06-01T08:00:00"},
        }
        status2, _, raw2 = _invoke_handler(self.mod, "GET", "/api/health")
        self.assertEqual(status2, 200)
        payload2 = json.loads(raw2.decode("utf-8"))
        self.assertEqual(payload2["status"], "ok")
        self.assertEqual(payload2["emails_count"], 1)
        self.assertEqual(payload2["contacts_count"], 1)

    def test_public_schema_endpoint_exposes_all_13_routes_and_briefing_groups(self):
        status, _, raw = _invoke_handler(self.mod, "GET", "/api/schema")
        self.assertEqual(status, 200)
        schema = json.loads(raw.decode("utf-8"))
        self.assertEqual(len(schema["endpoints"]), 13)
        self.assertIn("POST /api/m365/select", schema["endpoints"])
        public_routes = [k for k, v in schema["endpoints"].items() if "(public)" in v]
        auth_routes = [k for k, v in schema["endpoints"].items() if "(requires Basic Auth)" in v]
        self.assertEqual(len(public_routes), 2)
        self.assertEqual(len(auth_routes), 11)
        for key in (
            "greeting",
            "priority_emails",
            "action_items",
            "cross_check_insights",
            "contact_profiles",
            "relationship_network",
            "draft_replies",
            "_meta",
        ):
            self.assertIn(key, schema["data_schema"])

    def test_protected_routes_require_valid_basic_auth(self):
        for method, route in (
            ("GET", "/"),
            ("GET", "/api/data"),
            ("GET", "/api/m365/status"),
            ("POST", "/api/send-mail"),
        ):
            status, headers, _ = _invoke_handler(self.mod, method, route)
            self.assertEqual(status, 401, f"Expected 401 on {method} {route}")
            self.assertEqual(headers.get("WWW-Authenticate"), 'Basic realm="Morning Sweep"')

        bad_auth = _basic_auth_header("admin", "wrong-password")
        status_bad, _, _ = _invoke_handler(self.mod, "GET", "/api/data", headers=bad_auth)
        self.assertEqual(status_bad, 401)

    def test_root_serves_embedded_fallback_html_with_valid_auth(self):
        status, headers, raw = _invoke_handler(self.mod, "GET", "/", headers=self.auth)
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers.get("Content-Type", ""))
        self.assertIn("Morning Sweep — Live", raw.decode("utf-8"))

    def test_connect_start_app_only_returns_admin_requirements(self):
        body = json.dumps({"profile": "app-only"}).encode("utf-8")
        status, _, raw = _invoke_handler(self.mod, "POST", "/api/m365/connect/start", headers=self.auth, body=body)
        self.assertEqual(status, 200)
        payload = json.loads(raw.decode("utf-8"))
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["state"], "admin_configuration_required")
        self.assertEqual(len(payload["required_env"]), 5)
        self.assertEqual(len(payload["required_permissions"]), 4)
        self.assertIn("Do not paste client secrets", payload["message"])

    def test_connect_start_rejects_bad_profile_missing_client_id_and_invalid_email(self):
        status1, _, raw1 = _invoke_handler(
            self.mod, "POST", "/api/m365/connect/start", headers=self.auth,
            body=json.dumps({"profile": "unknown"}).encode("utf-8"),
        )
        self.assertEqual(status1, 400)
        self.assertIn("Unsupported M365 connection profile", raw1.decode("utf-8"))

        status2, _, raw2 = _invoke_handler(
            self.mod, "POST", "/api/m365/connect/start", headers=self.auth,
            body=json.dumps({"profile": "personal", "account_email": "alice@outlook.com"}).encode("utf-8"),
        )
        self.assertEqual(status2, 400)
        self.assertIn("CLIENT_ID is not configured", raw2.decode("utf-8"))

        status3, _, raw3 = _invoke_handler(
            self.mod, "POST", "/api/m365/connect/start", headers=self.auth,
            body=json.dumps({"profile": "personal", "client_id": "cid-1", "account_email": "not-an-email"}).encode("utf-8"),
        )
        self.assertEqual(status3, 400)
        self.assertIn("Enter the email address", raw3.decode("utf-8"))

    def test_send_mail_enforces_post_body_limit_and_required_fields(self):
        oversized_headers = dict(self.auth)
        oversized_headers["Content-Length"] = str(self.mod.MAX_POST_BODY + 1)
        status_big, _, raw_big = _invoke_handler(self.mod, "POST", "/api/send-mail", headers=oversized_headers)
        self.assertEqual(status_big, 400)
        self.assertIn("1048576", raw_big.decode("utf-8"))

        for missing in ("to", "subject", "body"):
            payload = {"to": "a@example.com", "subject": "Hi", "body": "Hello"}
            payload.pop(missing)
            status_m, _, raw_m = _invoke_handler(
                self.mod, "POST", "/api/send-mail", headers=self.auth,
                body=json.dumps(payload).encode("utf-8"),
            )
            self.assertEqual(status_m, 400)
            self.assertIn(f"Missing required field: {missing}", raw_m.decode("utf-8"))

    def test_get_graph_token_for_web_action_fails_cleanly_without_cache(self):
        token, err = self.mod._get_graph_token_for_web_action()
        self.assertIsNone(token)
        self.assertIn("No cached M365 login found", err)

    def test_connect_status_unknown_flow_returns_404(self):
        status, _, raw = _invoke_handler(
            self.mod, "GET", "/api/m365/connect/status?id=does-not-exist", headers=self.auth
        )
        self.assertEqual(status, 404)
        payload = json.loads(raw.decode("utf-8"))
        self.assertEqual(payload["state"], "not_found")


class TestAssetsAndEvidenceParity(unittest.TestCase):
    def test_five_graph_auth_screenshots_exist_and_have_valid_image_signatures(self):
        png_magic = b"\x89PNG\r\n\x1a\n"
        jpeg_magic = b"\xff\xd8\xff"
        self.assertEqual(len(EXPECTED_SCREENSHOTS), 5)
        for rel in EXPECTED_SCREENSHOTS:
            path = ROOT / rel
            self.assertTrue(path.is_file(), f"Missing screenshot {rel}")
            data = path.read_bytes()
            self.assertGreater(len(data), 1000, f"Screenshot unexpectedly small: {rel}")
            self.assertTrue(
                data.startswith(png_magic) or data.startswith(jpeg_magic),
                f"Invalid PNG/JPEG header: {rel}",
            )

    def test_readme_and_docs_files_exist_with_required_backlinks(self):
        for rel in (
            "README.md",
            "README-CN.md",
            "docs/EXPLANATION.md",
            "docs/EXPLANATION_CN.md",
            "docs/TESTING.md",
            "docs/TESTING_CN.md",
        ):
            p = ROOT / rel
            self.assertTrue(p.is_file(), f"Missing {rel}")
            self.assertGreater(p.stat().st_size, 100, f"Empty {rel}")

        for cn_doc in ("docs/EXPLANATION_CN.md", "docs/TESTING_CN.md"):
            text = (ROOT / cn_doc).read_text(encoding="utf-8")
            self.assertIn("](../README-CN.md)", text)
            self.assertIn("](../README.md)", text)

    def test_evidence_numbers_match_code_and_explanation(self):
        code = LIVE_SERVER_PATH.read_text(encoding="utf-8")
        explanation = (ROOT / "docs" / "EXPLANATION.md").read_text(encoding="utf-8")
        readme_en = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_cn = (ROOT / "README-CN.md").read_text(encoding="utf-8")

        # Numbers grounded in live_server.py
        code_backed = ["8088", "15", "168", "720", "1048576", "500", "202", "2025-04-01-preview", CONSUMER_TENANT_ID]
        for token in code_backed:
            self.assertIn(token, code, f"{token} not found in live_server.py")
            norm_en = readme_en.replace(",", "")
            norm_cn = readme_cn.replace(",", "")
            self.assertIn(token, norm_en, f"{token} missing in README.md")
            self.assertIn(token, norm_cn, f"{token} missing in README-CN.md")

        # Numbers grounded in docs/EXPLANATION.md (2026-06-01 validation & pricing)
        doc_backed = ["2026-06-01", "99.99", "129.99", "403", "3072"]
        for token in doc_backed:
            self.assertIn(token, explanation.replace(",", ""), f"{token} not found in docs/EXPLANATION.md")
            self.assertIn(token, readme_en.replace(",", ""), f"{token} missing in README.md")
            self.assertIn(token, readme_cn.replace(",", ""), f"{token} missing in README-CN.md")

        # Exact endpoint and scope counts verified against live_server.py
        self.assertEqual(len(re.findall(r'"(?:GET|POST) /[^"]*"\s*:', code)), 13)
        self.assertIn("13", readme_en)
        self.assertIn("13", readme_cn)


if __name__ == "__main__":
    unittest.main()
