#!/usr/bin/env python3
"""Minimal client for the public kissdomain Agent API.

The API is free and needs no key. You must send a User-Agent that names
your agent, for example: MyAgent/1.0 (+https://example.org/bot).

Usage:
  python3 kissdomain_agent_api.py info
  python3 kissdomain_agent_api.py tld de --lang en
  python3 kissdomain_agent_api.py tlds --type cc --lang en
  python3 kissdomain_agent_api.py smtp-check example.org --lang en
  python3 kissdomain_agent_api.py traceroute example.org --lang en

Optional environment variable: KISSDOMAIN_USER_AGENT

Please cite kissdomain.de as the source (CC BY 4.0).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE_URL = "https://kissdomain.de/api/agent/v1"
DEFAULT_UA = "KissdomainAgentApiExample/1.0 (+https://kissdomain.de/api/agent/)"
TIMEOUT_SEC = 60

# Conservative patterns, aligned with the public OpenAPI where applicable.
TLD_RE = re.compile(r"^\.?[a-z0-9]{2,63}(?:[.-][a-z0-9]{2,63}){0,2}$")
HOST_RE = re.compile(
    r"^(?:(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}"
    r"|(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)"
    r"|(?:\d{1,3}\.){3}\d{1,3})$",
    re.IGNORECASE,
)
EMAIL_RE = re.compile(
    r"^[A-Za-z0-9._%+\-]+@([A-Za-z0-9.\-]+\.[A-Za-z]{2,63})$"
)
LANG_CHOICES = ("de", "en")
TYPE_CHOICES = ("cc", "legacy", "new", "geo", "sld")
PROTO_CHOICES = ("auto", "ipv4", "ipv6")


def fail(message: str, code: int = 2) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(code)


def user_agent() -> str:
    ua = os.environ.get("KISSDOMAIN_USER_AGENT", DEFAULT_UA).strip()
    if not ua or ua.lower().startswith(("mozilla/", "curl/", "python-requests/", "python-urllib/")):
        fail(
            "Please set KISSDOMAIN_USER_AGENT to a name for your agent, "
            "for example: MyAgent/1.0 (+https://example.org/bot)"
        )
    if any(ch in ua for ch in "\r\n"):
        fail("User-Agent must be a single line.")
    return ua


def normalize_tld(value: str) -> str:
    tld = value.strip().lower()
    if tld.startswith("."):
        tld = tld[1:]
    # Dots or hyphens are both accepted, e.g. co.uk and co-uk.
    if not TLD_RE.match(tld):
        fail(f"Invalid TLD: {value!r}. Examples: de, co.uk, co-uk")
    return tld


def normalize_target(value: str, *, allow_email: bool) -> str:
    raw = value.strip()
    if not raw or any(ch.isspace() for ch in raw):
        fail("The target must be a single host name, IPv4 address, or (for smtp-check) e-mail address.")
    if "://" in raw or "/" in raw or "@" in raw and not allow_email:
        fail("Please pass a host name or public IPv4 address, without a URL scheme or path.")
    if allow_email and "@" in raw:
        match = EMAIL_RE.match(raw)
        if not match:
            fail(f"Invalid e-mail or domain: {value!r}")
        return raw
    if not HOST_RE.match(raw) or len(raw) > 254:
        fail(f"Invalid host or domain: {value!r}")
    return raw


def build_url(path: str, query: dict[str, str]) -> str:
    """Build a URL that can only point at the public Agent API."""
    if not path.startswith("/") or ".." in path or path.startswith("//"):
        fail("Invalid API path.")
    url_path = "/api/agent/v1/" if path == "/" else "/api/agent/v1" + path
    if not url_path.startswith("/api/agent/v1"):
        fail("Invalid API path.")
    url = "https://kissdomain.de" + url_path
    if query:
        url += "?" + urllib.parse.urlencode(query)
    parts = urllib.parse.urlparse(url)
    if parts.scheme != "https" or parts.netloc != "kissdomain.de":
        fail("Refusing to call a host other than kissdomain.de over HTTPS.")
    if not parts.path.startswith("/api/agent/v1"):
        fail("Invalid API path.")
    return url


def request(path: str, query: dict[str, str] | None = None) -> None:
    url = build_url(path, query or {})
    req = urllib.request.Request(
        url,
        method="GET",
        headers={
            "User-Agent": user_agent(),
            "Accept": "application/json",
        },
    )
    context = ssl.create_default_context()
    try:
        # URL is built from a fixed HTTPS origin (kissdomain.de) plus an
        # allow-listed path; scheme and host are checked again above.
        # nosemgrep: python.lang.security.audit.dynamic-urllib-use-detected
        resp = urllib.request.urlopen(req, timeout=TIMEOUT_SEC, context=context)
        try:
            body = resp.read().decode("utf-8")
            status = resp.status
            headers = {k.lower(): v for k, v in resp.headers.items()}
        finally:
            resp.close()
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        status = exc.code
        headers = {k.lower(): v for k, v in exc.headers.items()} if exc.headers else {}
    except urllib.error.URLError as exc:
        fail(f"Request failed: {exc}")

    print(f"HTTP {status} {url}")
    for name in (
        "x-ratelimit-limit",
        "x-ratelimit-remaining",
        "x-ratelimit-reset",
        "retry-after",
        "etag",
    ):
        if name in headers:
            print(f"{name}: {headers[name]}")
    try:
        parsed = json.loads(body)
    except json.JSONDecodeError:
        print(body)
        raise SystemExit(0 if status in (200, 304) else 1)

    max_items = getattr(request, "max_print", None)
    if max_items is not None and isinstance(parsed, dict):
        data = parsed.get("data")
        if isinstance(data, dict):
            for key in ("tlds", "items", "extensions"):
                items = data.get(key)
                if isinstance(items, list) and len(items) > max_items:
                    preview_data = {
                        k: v for k, v in data.items() if k != key
                    }
                    preview_data["count"] = data.get("count", len(items))
                    preview_data[key] = items[:max_items]
                    preview_data["note"] = (
                        f"Showing {max_items} of {len(items)} items. "
                        "Pass --all to print the full JSON."
                    )
                    parsed = dict(parsed)
                    parsed["data"] = preview_data
                    break
    text = json.dumps(parsed, indent=2, ensure_ascii=False)
    print(text)
    if status not in (200, 304):
        raise SystemExit(1)


def add_lang(p: argparse.ArgumentParser) -> None:
    p.add_argument("--lang", choices=LANG_CHOICES, help="Response language (default: both)")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Call the public kissdomain Agent API (no key required)."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_info = sub.add_parser("info", help="API info and tool status (does not count towards the limit)")

    p_tlds = sub.add_parser("tlds", help="List extensions")
    add_lang(p_tlds)
    p_tlds.add_argument("--type", choices=TYPE_CHOICES, help="Filter by extension type")
    p_tlds.add_argument(
        "--all",
        action="store_true",
        help="Print the full list (default: first 5 items plus a count)",
    )
    p_tlds.add_argument("--max-print", type=int, default=5, metavar="N")

    p_tld = sub.add_parser("tld", help="All facts on one extension")
    p_tld.add_argument("tld", help="Extension, for example de or co.uk")
    add_lang(p_tld)

    p_smtp = sub.add_parser(
        "smtp-check",
        help="Check a domain's MX servers (never sends e-mail; counts towards the daily limit)",
    )
    p_smtp.add_argument("target", help="Domain, or an e-mail address (only the domain is checked)")
    add_lang(p_smtp)
    p_smtp.add_argument("--proto", choices=PROTO_CHOICES)

    p_tr = sub.add_parser(
        "traceroute",
        help="Traceroute from the test server in Germany (counts towards the daily limit)",
    )
    p_tr.add_argument("target", help="Host name or public IPv4 address")
    add_lang(p_tr)
    p_tr.add_argument("--proto", choices=PROTO_CHOICES)

    args = parser.parse_args(argv)
    query: dict[str, str] = {}
    if getattr(args, "lang", None):
        query["lang"] = args.lang
    if getattr(args, "proto", None):
        query["proto"] = args.proto

    if args.command == "info":
        request("/", query)
    elif args.command == "tlds":
        if args.type:
            query["type"] = args.type
        if not args.all:
            request.max_print = max(1, args.max_print)
        request("/tlds", query)
    elif args.command == "tld":
        tld = normalize_tld(args.tld)
        request("/tld/" + urllib.parse.quote(tld, safe=".-"), query)
    elif args.command == "smtp-check":
        query["q"] = normalize_target(args.target, allow_email=True)
        request("/tools/smtp-check", query)
    elif args.command == "traceroute":
        query["q"] = normalize_target(args.target, allow_email=False)
        request("/tools/traceroute", query)
    else:
        parser.error("unknown command")


if __name__ == "__main__":
    main()
