#!/usr/bin/env python3
"""Check external HTTP(S) links in Markdown documentation files using only the Python standard library."""

from __future__ import annotations

import argparse
import http.client
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

DEFAULT_TIMEOUT = 15.0
DEFAULT_WORKERS = 10
USER_AGENT = "Mozilla/5.0 (compatible; django-base-site-linkcheck/1.0)"

FENCE_OPEN_RE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})(.*)$")
REF_DEF_RE = re.compile(r"^[ \t]{0,3}\[[^\]]+\]:[ \t]*(?:<([^>\s]+)>|(\S+))")
AUTOLINK_RE = re.compile(r"<(https?://[^>\s]+)>")
BARE_URL_RE = re.compile(r"https?://[^\s<>]+")

TRAILING_PUNCTUATION = ".,;:!?'\"*_~|"
BRACKET_PAIRS = (("(", ")"), ("[", "]"), ("{", "}"))

LOCAL_AND_PLACEHOLDER_HOSTS = frozenset(
    {
        "localhost",
        "127.0.0.1",
        "0.0.0.0",  # noqa: S104 (host allowlist entry for skipping local URLs, not binding a socket)
        "::1",
        "example.com",
        "example.org",
        "example.net",
        "example.invalid",
    }
)
LOCAL_AND_PLACEHOLDER_SUFFIXES = (
    ".localhost",
    ".example.com",
    ".example.org",
    ".example.net",
    ".example.invalid",
)


@dataclass(frozen=True)
class LinkOccurrence:
    path: Path
    line: int
    url: str


@dataclass(frozen=True)
class CheckResult:
    url: str
    ok: bool
    status: int | None = None
    error: str | None = None


def strip_inline_code(line: str) -> str:
    """Replace inline code spans (`` `...` ``, `` ``...`` ``, etc.) with spaces."""
    result: list[str] = []
    i = 0
    length = len(line)
    while i < length:
        if line[i] != "`":
            result.append(line[i])
            i += 1
            continue

        j = i
        while j < length and line[j] == "`":
            j += 1
        ticks = line[i:j]
        tick_len = j - i

        search_pos = j
        end = -1
        while True:
            pos = line.find(ticks, search_pos)
            if pos == -1:
                break
            before_ok = pos == 0 or line[pos - 1] != "`"
            after_pos = pos + tick_len
            after_ok = after_pos == length or line[after_pos] != "`"
            if before_ok and after_ok:
                end = after_pos
                break
            search_pos = pos + 1

        if end != -1:
            result.append(" " * (end - i))
            i = end
        else:
            result.append(ticks)
            i = j

    return "".join(result)


def clean_bare_url(url: str) -> str:
    """Trim trailing sentence punctuation and unmatched closing brackets from a bare URL."""
    while url:
        stripped = url.rstrip(TRAILING_PUNCTUATION)
        if stripped != url:
            url = stripped
            continue

        trimmed = False
        for opener, closer in BRACKET_PAIRS:
            if url.endswith(closer) and url.count(closer) > url.count(opener):
                url = url[:-1]
                trimmed = True
                break
        if not trimmed:
            break
    return url


def _extract_inline_link_destinations(line: str) -> tuple[list[str], str]:
    """Extract destinations from Markdown inline links ``[text](dest)`` and mask them out of the line."""
    urls: list[str] = []
    chars = list(line)
    i = 0
    length = len(line)

    while i < length - 1:
        if line[i] == "]" and line[i + 1] == "(":
            pos = i + 2
            while pos < length and line[pos] in " \t":
                pos += 1
            if pos >= length:
                break

            dest_start = pos
            if line[pos] == "<":
                close_angle = line.find(">", pos + 1)
                if close_angle == -1:
                    i += 2
                    continue
                dest = line[pos + 1 : close_angle]
                dest_end = close_angle + 1
                close_paren = line.find(")", dest_end)
                mask_end = close_paren + 1 if close_paren != -1 else dest_end
            else:
                depth = 0
                while pos < length:
                    ch = line[pos]
                    if ch in " \t":
                        break
                    if ch == "(":
                        depth += 1
                    elif ch == ")":
                        if depth == 0:
                            break
                        depth -= 1
                    pos += 1
                dest = line[dest_start:pos]
                mask_end = pos + 1 if pos < length and line[pos] == ")" else pos

            if dest.startswith(("http://", "https://")):
                urls.append(dest)
            for k in range(dest_start, mask_end):
                chars[k] = " "
            i = mask_end
        else:
            i += 1

    return urls, "".join(chars)


def _is_valid_http_url(url: str) -> bool:
    parsed = urllib.parse.urlsplit(url)
    return parsed.scheme in {"http", "https"} and bool(parsed.hostname)


def extract_urls_from_markdown(text: str) -> list[tuple[int, str]]:
    """Extract ``(line_number, url)`` pairs for external HTTP(S) URLs, ignoring fenced code blocks and inline code."""
    results: list[tuple[int, str]] = []
    in_fence = False
    fence_char = ""
    fence_len = 0

    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        if in_fence:
            close_match = re.match(rf"^[ \t]{{0,3}}{re.escape(fence_char)}{{{fence_len},}}[ \t]*$", raw_line)
            if close_match:
                in_fence = False
            continue

        open_match = FENCE_OPEN_RE.match(raw_line)
        if open_match:
            marker, info = open_match.group(1), open_match.group(2)
            # CommonMark: info strings for backtick code fences cannot contain backticks.
            if not (marker[0] == "`" and "`" in info):
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
                continue

        cleaned = strip_inline_code(raw_line)

        ref_match = REF_DEF_RE.match(cleaned)
        if ref_match:
            dest = ref_match.group(1) or ref_match.group(2)
            if dest and _is_valid_http_url(dest):
                results.append((line_no, dest))
            continue

        inline_urls, remaining = _extract_inline_link_destinations(cleaned)
        for url in inline_urls:
            if _is_valid_http_url(url):
                results.append((line_no, url))

        def _collect_autolink(match: re.Match[str], current_line: int = line_no) -> str:
            url = match.group(1)
            if _is_valid_http_url(url):
                results.append((current_line, url))
            return " " * len(match.group(0))

        remaining = AUTOLINK_RE.sub(_collect_autolink, remaining)

        for bare_match in BARE_URL_RE.finditer(remaining):
            url = clean_bare_url(bare_match.group(0))
            if _is_valid_http_url(url):
                results.append((line_no, url))

    return results


def is_local_or_placeholder(url: str) -> bool:
    """Return True for loopback addresses and RFC 2606 example domains."""
    hostname = (urllib.parse.urlsplit(url).hostname or "").lower().rstrip(".")
    return hostname in LOCAL_AND_PLACEHOLDER_HOSTS or hostname.endswith(LOCAL_AND_PLACEHOLDER_SUFFIXES)


def normalize_url_for_request(url: str) -> str:
    """Strip the fragment component so identical pages with different anchors are checked once."""
    parts = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, parts.query, ""))


def collect_links(
    root: Path,
    *,
    excludes: Sequence[re.Pattern[str]] = (),
    include_local: bool = False,
) -> tuple[dict[str, list[LinkOccurrence]], int]:
    """Scan Markdown files under ``root`` and return ``({request_url: [LinkOccurrence, ...]}, file_count)``."""
    md_files = [root] if root.is_file() else sorted(root.rglob("*.md"))
    links_by_url: dict[str, list[LinkOccurrence]] = {}

    for path in md_files:
        text = path.read_text(encoding="utf-8")
        for line_no, url in extract_urls_from_markdown(text):
            if not include_local and is_local_or_placeholder(url):
                continue
            if any(pattern.search(url) for pattern in excludes):
                continue
            request_url = normalize_url_for_request(url)
            links_by_url.setdefault(request_url, []).append(LinkOccurrence(path=path, line=line_no, url=url))

    return links_by_url, len(md_files)


def _request_once(url: str, method: str, timeout: float) -> int:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError(f"Unsupported URL scheme: {parsed.scheme!r}")
    req = urllib.request.Request(  # noqa: S310 (scheme is validated to http/https above)
        url,
        method=method,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "*/*",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as response:  # noqa: S310 (scheme is validated to http/https above)
        return int(response.status)


def check_url(url: str, *, timeout: float = DEFAULT_TIMEOUT) -> CheckResult:
    """Check a single URL with HEAD, falling back to GET if HEAD fails with an HTTP or protocol error."""
    try:
        status = _request_once(url, "HEAD", timeout)
        if 200 <= status < 400:
            return CheckResult(url=url, ok=True, status=status)
    except urllib.error.HTTPError as exc:
        exc.close()
    except http.client.HTTPException:
        pass
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        return CheckResult(url=url, ok=False, error=str(reason))

    try:
        status = _request_once(url, "GET", timeout)
        if 200 <= status < 400:
            return CheckResult(url=url, ok=True, status=status)
        return CheckResult(url=url, ok=False, status=status, error=f"HTTP {status}")
    except urllib.error.HTTPError as exc:
        code = exc.code
        exc.close()
        return CheckResult(url=url, ok=False, status=code, error=f"HTTP {code}")
    except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        return CheckResult(url=url, ok=False, error=str(reason))


def check_links(
    links_by_url: dict[str, list[LinkOccurrence]],
    *,
    timeout: float = DEFAULT_TIMEOUT,
    workers: int = DEFAULT_WORKERS,
) -> dict[str, CheckResult]:
    """Check all deduplicated URLs concurrently and return results keyed by request URL."""
    if not links_by_url:
        return {}

    results: dict[str, CheckResult] = {}
    max_workers = max(1, min(workers, len(links_by_url)))
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(check_url, url, timeout=timeout): url for url in links_by_url}
        for future in as_completed(futures):
            result = future.result()
            results[result.url] = result
    return results


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Check external HTTP(S) links in Markdown documentation.")
    parser.add_argument(
        "path",
        nargs="?",
        default="docs",
        help="Markdown file or directory to scan recursively (default: docs).",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="REGEX",
        help="Skip URLs matching this regular expression (may be repeated).",
    )
    parser.add_argument(
        "--include-local",
        action="store_true",
        help="Also check localhost, loopback IP, and RFC 2606 example.* URLs.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help=f"Per-request timeout in seconds (default: {DEFAULT_TIMEOUT:g}).",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=DEFAULT_WORKERS,
        help=f"Maximum concurrent requests (default: {DEFAULT_WORKERS}).",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    root = Path(args.path)
    if not root.exists():
        print(f"Error: path does not exist: {root}", file=sys.stderr)
        return 2

    try:
        excludes = [re.compile(pattern) for pattern in args.exclude]
    except re.error as exc:
        print(f"Error: invalid --exclude regex: {exc}", file=sys.stderr)
        return 2

    links_by_url, file_count = collect_links(root, excludes=excludes, include_local=args.include_local)
    results = check_links(links_by_url, timeout=args.timeout, workers=args.workers)

    failures: list[tuple[LinkOccurrence, CheckResult]] = []
    for request_url, occurrences in links_by_url.items():
        result = results[request_url]
        if not result.ok:
            for occurrence in occurrences:
                failures.append((occurrence, result))

    failures.sort(key=lambda item: (str(item[0].path), item[0].line, item[0].url))

    for occurrence, result in failures:
        detail = result.error or f"HTTP {result.status}"
        print(f"{occurrence.path}:{occurrence.line}: {detail} {occurrence.url}", file=sys.stderr)

    checked = len(links_by_url)
    if failures:
        broken_urls = sum(1 for result in results.values() if not result.ok)
        print(
            f"Checked {checked} unique external URL(s) across {file_count} file(s): {broken_urls} broken.",
            file=sys.stderr,
        )
        return 1

    print(f"Checked {checked} unique external URL(s) across {file_count} file(s): all OK.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
