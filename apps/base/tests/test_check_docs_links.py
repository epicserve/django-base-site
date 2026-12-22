"""Tests for the stdlib-only external documentation link checker (scripts/check_docs_links.py)."""

from __future__ import annotations

import importlib.util
import re
import socket
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from django.conf import settings

import pytest

SCRIPT_PATH = Path(settings.BASE_DIR) / "scripts" / "check_docs_links.py"


def _load_module() -> Any:
    spec = importlib.util.spec_from_file_location("check_docs_links", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


linkcheck = _load_module()


class _StubHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return

    def _handle(self, method: str) -> None:
        if self.path == "/ok":
            self.send_response(200)
            self.end_headers()
            if method == "GET":
                self.wfile.write(b"ok")
            return

        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "/ok")
            self.end_headers()
            return

        if self.path == "/head-405":
            status = 405 if method == "HEAD" else 200
            self.send_response(status)
            self.end_headers()
            return

        if self.path == "/head-403":
            status = 403 if method == "HEAD" else 200
            self.send_response(status)
            self.end_headers()
            return

        if self.path == "/head-drop":
            if method == "HEAD":
                self.close_connection = True
                return
            self.send_response(200)
            self.end_headers()
            return

        if self.path == "/server-error":
            self.send_response(500)
            self.end_headers()
            return

        self.send_response(404)
        self.end_headers()

    def do_HEAD(self) -> None:
        self._handle("HEAD")

    def do_GET(self) -> None:
        self._handle("GET")


@pytest.fixture(scope="class")
def stub_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _StubHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    try:
        yield f"http://{host}:{port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


class TestExtractUrlsFromMarkdown:
    def test_extracts_markdown_links_refs_autolinks_and_bare_urls(self):
        markdown = "\n".join(
            [
                "Inline [docs](https://a.test/docs) and ![img](https://a.test/logo.png).",
                'With title [titled](https://a.test/titled "My Title") and angle [ang](<https://a.test/ang>).',
                "Balanced parens [wiki](https://a.test/Foo_(bar)) and nested [![b](https://a.test/b.svg)](https://a.test/t).",
                "Autolink <https://a.test/auto> and bare https://a.test/bare.",
                "Bold bare **https://a.test/bold/**, parens (https://a.test/parens), wiki https://a.test/Py_(lang).",
                "[ref]: https://a.test/ref",
                "[angle-ref]: <https://a.test/angle-ref>",
            ]
        )

        extracted = linkcheck.extract_urls_from_markdown(markdown)

        assert extracted == [
            (1, "https://a.test/docs"),
            (1, "https://a.test/logo.png"),
            (2, "https://a.test/titled"),
            (2, "https://a.test/ang"),
            (3, "https://a.test/Foo_(bar)"),
            (3, "https://a.test/b.svg"),
            (3, "https://a.test/t"),
            (4, "https://a.test/auto"),
            (4, "https://a.test/bare"),
            (5, "https://a.test/bold/"),
            (5, "https://a.test/parens"),
            (5, "https://a.test/Py_(lang)"),
            (6, "https://a.test/ref"),
            (7, "https://a.test/angle-ref"),
        ]

    def test_ignores_fenced_code_blocks_and_inline_code_spans(self):
        markdown = "\n".join(
            [
                "Before https://a.test/before",
                "```bash",
                "curl https://a.test/in-backtick-fence",
                "```",
                "~~~",
                "[nope](https://a.test/in-tilde-fence)",
                "~~~",
                "Inline `https://a.test/in-code` and ``code `https://a.test/in-double` span``.",
                "Code in [link `label`](https://a.test/after-code-label) still extracts.",
                "After https://a.test/after",
            ]
        )

        extracted = linkcheck.extract_urls_from_markdown(markdown)

        assert extracted == [
            (1, "https://a.test/before"),
            (9, "https://a.test/after-code-label"),
            (10, "https://a.test/after"),
        ]

    def test_ignores_non_http_links_and_bare_schemes(self):
        markdown = "\n".join(
            [
                "[relative](other.md#section) and [mail](mailto:hi@a.test) and [anchor](#top).",
                "Bare scheme https:// without a host should be ignored.",
            ]
        )

        assert linkcheck.extract_urls_from_markdown(markdown) == []


class TestCollectLinks:
    def test_filters_local_placeholders_and_excludes_and_deduplicates_fragments(self, tmp_path):
        (tmp_path / "a.md").write_text(
            "\n".join(
                [
                    "Local http://localhost:8000/ and http://127.0.0.1:8000/ and https://app.example.com/",
                    "[one](https://a.test/page#first)",
                    "[excluded](https://github.com/epicserve/django-base-site/blob/main/README.md)",
                ]
            ),
            encoding="utf-8",
        )
        nested = tmp_path / "sub"
        nested.mkdir()
        (nested / "b.md").write_text("[two](https://a.test/page#second)\n", encoding="utf-8")
        (nested / "ignored.txt").write_text("https://a.test/not-markdown\n", encoding="utf-8")

        excludes = [re.compile(r"github\.com/epicserve/django-base-site/blob/")]
        links, file_count = linkcheck.collect_links(tmp_path, excludes=excludes)

        assert file_count == 2
        assert list(links.keys()) == ["https://a.test/page"]
        assert [(occ.path.name, occ.line, occ.url) for occ in links["https://a.test/page"]] == [
            ("a.md", 2, "https://a.test/page#first"),
            ("b.md", 1, "https://a.test/page#second"),
        ]

        links_with_local, _ = linkcheck.collect_links(tmp_path, excludes=excludes, include_local=True)
        assert "http://localhost:8000/" in links_with_local
        assert "http://127.0.0.1:8000/" in links_with_local
        assert "https://app.example.com/" in links_with_local


class TestCheckLinksAndCli:
    def test_check_url_handles_ok_redirect_head_fallbacks_and_errors(self, stub_server):
        assert linkcheck.check_url(f"{stub_server}/ok").ok is True
        assert linkcheck.check_url(f"{stub_server}/redirect").ok is True
        assert linkcheck.check_url(f"{stub_server}/head-405").ok is True
        assert linkcheck.check_url(f"{stub_server}/head-403").ok is True
        assert linkcheck.check_url(f"{stub_server}/head-drop").ok is True

        missing = linkcheck.check_url(f"{stub_server}/missing")
        assert missing.ok is False
        assert missing.status == 404
        assert missing.error == "HTTP 404"

        server_error = linkcheck.check_url(f"{stub_server}/server-error")
        assert server_error.ok is False
        assert server_error.status == 500

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            unused_port = sock.getsockname()[1]
        unreachable = linkcheck.check_url(f"http://127.0.0.1:{unused_port}/down", timeout=2.0)
        assert unreachable.ok is False
        assert unreachable.error

    def test_cli_reports_broken_links_with_file_and_line_and_honors_excludes(self, stub_server, tmp_path, capsys):
        first = tmp_path / "one.md"
        second = tmp_path / "two.md"
        first.write_text(
            f"[ok]({stub_server}/ok)\n[fallback]({stub_server}/head-405)\n[bad]({stub_server}/missing#a)\n",
            encoding="utf-8",
        )
        second.write_text(f"Also broken: {stub_server}/missing#b\n", encoding="utf-8")

        exit_code = linkcheck.main([str(tmp_path), "--include-local"])
        captured = capsys.readouterr()

        assert exit_code == 1
        assert f"{first}:3: HTTP 404 {stub_server}/missing#a" in captured.err
        assert f"{second}:1: HTTP 404 {stub_server}/missing#b" in captured.err
        assert "1 broken" in captured.err

        # Excluding the broken path lets the run succeed.
        exit_code_excluded = linkcheck.main([str(tmp_path), "--include-local", "--exclude", r"/missing"])
        captured_excluded = capsys.readouterr()

        assert exit_code_excluded == 0
        assert "all OK" in captured_excluded.out

    def test_cli_skips_local_urls_by_default_and_handles_invalid_args(self, tmp_path, capsys):
        (tmp_path / "local.md").write_text("See http://localhost:9/nope and https://example.com/nope.\n")

        assert linkcheck.main([str(tmp_path)]) == 0
        assert "Checked 0 unique external URL(s)" in capsys.readouterr().out

        assert linkcheck.main([str(tmp_path / "does-not-exist")]) == 2
        assert "does not exist" in capsys.readouterr().err

        assert linkcheck.main([str(tmp_path), "--exclude", "[invalid"]) == 2
        assert "invalid --exclude regex" in capsys.readouterr().err

    def test_script_runs_as_standalone_cli(self, stub_server, tmp_path):
        md_file = tmp_path / "doc.md"
        md_file.write_text(f"[ok]({stub_server}/ok)\n", encoding="utf-8")

        proc = subprocess.run(  # noqa: S603 (the link-checker script shipped in this repository)
            [sys.executable, str(SCRIPT_PATH), str(tmp_path), "--include-local"],
            capture_output=True,
            text=True,
            check=False,
        )

        assert proc.returncode == 0, proc.stderr
        assert "Checked 1 unique external URL(s) across 1 file(s): all OK." in proc.stdout
