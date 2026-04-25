#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
验证 SearXNG 实例的 JSON 接口是否可用。

用法:
    python scripts/verify_searxng_json.py [--url URL]

退出码:
    0 — 验证通过 (PASS)
    1 — 验证失败 (FAIL)
"""

import argparse
import json
import os
import sys
from typing import List, Optional

import requests


def check_instance(base_url: str, timeout: int = 10) -> tuple[bool, str]:
    """Check if a SearXNG instance is responsive and returns valid JSON."""
    base = base_url.rstrip("/")
    test_url = f"{base}/search"
    params = {"q": "test", "format": "json", "language": "en-US"}

    try:
        resp = requests.get(test_url, params=params, timeout=timeout)
    except requests.exceptions.ConnectionError as exc:
        return False, f"Connection error: {exc}"
    except requests.exceptions.Timeout:
        return False, f"Timeout after {timeout}s"
    except requests.exceptions.RequestException as exc:
        return False, f"Request failed: {exc}"

    if resp.status_code != 200:
        return False, f"HTTP {resp.status_code}: {resp.text[:200]}"

    content_type = resp.headers.get("content-type", "")
    if "json" not in content_type:
        return False, f"Unexpected content-type: {content_type}"

    try:
        data = resp.json()
    except json.JSONDecodeError as exc:
        return False, f"Invalid JSON: {exc}"

    if not isinstance(data, dict):
        return False, f"Unexpected JSON type: {type(data).__name__}"

    # Some instances return {"results": [...]}, others may include error messages.
    if "error" in data:
        return False, f"Instance returned error: {data['error']}"

    return True, f"OK (results={len(data.get('results', []))})"


def discover_public_instances(timeout: int = 10) -> tuple[bool, str]:
    """Check if searx.space public instance feed is reachable."""
    url = "https://searx.space/data/instances.json"
    try:
        resp = requests.get(url, timeout=timeout)
    except requests.exceptions.RequestException as exc:
        return False, f"Public instance feed unreachable: {exc}"

    if resp.status_code != 200:
        return False, f"Public instance feed HTTP {resp.status_code}"

    try:
        data = resp.json()
    except json.JSONDecodeError as exc:
        return False, f"Public instance feed invalid JSON: {exc}"

    if not isinstance(data, dict) or not isinstance(data.get("instances"), dict):
        return False, "Public instance feed missing 'instances' key"

    count = len(data["instances"])
    return True, f"Public instance feed OK ({count} instances listed)"


def get_target_urls(args_url: Optional[str]) -> List[str]:
    """Resolve target SearXNG URLs from CLI arg or env var."""
    if args_url:
        return [args_url]

    env_urls = os.environ.get("SEARXNG_BASE_URLS", "").strip()
    if env_urls:
        return [u.strip() for u in env_urls.split(",") if u.strip()]

    return []


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify SearXNG JSON endpoint")
    parser.add_argument("--url", help="Single SearXNG base URL to check")
    parser.add_argument("--timeout", type=int, default=10, help="Request timeout in seconds")
    parser.add_argument("--public", action="store_true", help="Also verify public instance feed")
    args = parser.parse_args()

    urls = get_target_urls(args.url)
    overall_ok = True
    checked_any = False

    if urls:
        print(f"[verify_searxng_json] Checking {len(urls)} configured instance(s)...")
        for url in urls:
            ok, detail = check_instance(url, timeout=args.timeout)
            checked_any = True
            status = "PASS" if ok else "FAIL"
            print(f"  [{status}] {url} — {detail}")
            if not ok:
                overall_ok = False
    else:
        print("[verify_searxng_json] No SEARXNG_BASE_URLS configured.")

    if args.public or not urls:
        print("[verify_searxng_json] Checking public instance feed (searx.space)...")
        ok, detail = discover_public_instances(timeout=args.timeout)
        checked_any = True
        status = "PASS" if ok else "FAIL"
        print(f"  [{status}] searx.space — {detail}")
        if not ok:
            overall_ok = False

    if not checked_any:
        print("[verify_searxng_json] FAIL — nothing to check")
        return 1

    if overall_ok:
        print("[verify_searxng_json] OVERALL: PASS")
        return 0
    else:
        print("[verify_searxng_json] OVERALL: FAIL")
        return 1


if __name__ == "__main__":
    sys.exit(main())
