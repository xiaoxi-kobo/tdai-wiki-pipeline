import argparse
import io
import re
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import conv2wiki  # noqa: E402
import kb  # noqa: E402

FORBIDDEN_PATTERNS = [
    ("OpenAI/TDAI API key", re.compile(r"\bsk-[A-Za-z0-9_-]{12,}\b")),
    ("GitHub PAT", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("Private Key Header", re.compile(r"BEGIN [A-Z ]*PRIVATE KEY")),
    ("Real team_id", re.compile(r"(?<![A-Za-z0-9-])team-(?!xxxx|yyyy|placeholder|demo)[a-z0-9]{8,}\b")),
    ("Real user_id", re.compile(r"(?<![A-Za-z0-9-])usr-(?!xxxx|yyyy|placeholder|demo)[a-z0-9]{8,}\b")),
    ("Real agent_id", re.compile(r"(?<![A-Za-z0-9-])agt-(?!xxxx|yyyy|placeholder|demo)[a-z0-9]{8,}\b")),
    ("Real wiki_id", re.compile(r"(?<![A-Za-z0-9-])wiki-(?!xxxx|yyyy|aaaa|bbbb|demo)[a-z0-9]{8,}\b")),
    ("Hardcoded user home path", re.compile(r"/home/[a-z0-9_-]+/|/Users/[A-Za-z0-9_-]+/")),
    ("Non-loopback IPv4", re.compile(r"\b(?!127\.0\.0\.1\b|0\.0\.0\.0\b)(?:\d{1,3}\.){3}\d{1,3}\b")),
]
SCAN_SUFFIXES = {".py", ".md", ".json", ".env", ".txt", ".sh", ".yaml", ".yml", ".toml"}


class TestPipeline(unittest.TestCase):
    def test_fetch_l1_reverse_pagination_and_limit(self):
        all_items = [
            {"id": f"m_{i:03d}", "created_at": f"2026-01-01T00:{i // 60:02d}:{i % 60:02d}Z"}
            for i in range(150, 0, -1)
        ]

        def fake_core_call(path, body):
            self.assertEqual(path, "/v2/atomic/query")
            off, lim = body["offset"], body["limit"]
            return {"items": all_items[off:off + lim]}

        with mock.patch.object(conv2wiki, "core_call", side_effect=fake_core_call):
            got = conv2wiki.fetch_l1("agt-demo", "usr-demo", "team-demo", since="2026-01-01T00:00:30Z", limit=10)

        self.assertEqual(len(got), 10)
        self.assertEqual(got[0]["id"], "m_031")
        self.assertEqual(got[-1]["id"], "m_040")

    def test_kb_cmd_list_handles_null_page_count(self):
        fake_resp = {
            "items": [
                {"wiki_id": "wiki-demo-1", "status": "draft", "page_count": None, "name": "Draft"},
                {"wiki_id": "wiki-demo-2", "status": "ready", "page_count": 7, "name": "Ready"},
            ]
        }
        buf = io.StringIO()
        with mock.patch.object(kb, "call", return_value=fake_resp), redirect_stdout(buf):
            kb.cmd_list(argparse.Namespace(team="team-demo"))
        out = buf.getvalue()
        self.assertIn("wiki-demo-1", out)
        self.assertIn("pages=0", out)
        self.assertIn("wiki-demo-2", out)
        self.assertIn("pages=7", out)

    def test_kb_list_bindings_paginates_past_20(self):
        all_rows = [{"asset_id": f"a_{i}", "asset_type": "llm_wiki"} for i in range(125)]

        def fake_meta(path, body):
            self.assertEqual(path, "/v3/meta/agent-fixed-asset/list")
            off, lim = body["offset"], body["limit"]
            return {"items": all_rows[off:off + lim], "total": len(all_rows)}

        with mock.patch.object(kb, "meta_call", side_effect=fake_meta):
            got = kb._list_bindings("agt-demo")
        self.assertEqual(len(got), 125)

    def test_no_secrets_or_private_identifiers_in_repo(self):
        out = subprocess.check_output(
            ["git", "-C", str(ROOT), "ls-files", "--cached", "--others", "--exclude-standard"],
            text=True,
        )
        files = [ROOT / line.strip() for line in out.splitlines() if line.strip()]
        findings = []
        this_file = Path(__file__).resolve()
        for path in files:
            if not path.is_file() or path.resolve() == this_file:
                continue
            if path.suffix.lower() not in SCAN_SUFFIXES and path.name not in (".gitignore", "LICENSE"):
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            rel = path.relative_to(ROOT)
            for label, pat in FORBIDDEN_PATTERNS:
                for m in pat.finditer(text):
                    line_no = text.count("\n", 0, m.start()) + 1
                    findings.append(f"{rel}:{line_no} [{label}] matched '{m.group(0)}'")
        self.assertEqual(findings, [], "发现疑似敏感信息或真实部署标识泄露：\n" + "\n".join(findings))


if __name__ == "__main__":
    unittest.main()
