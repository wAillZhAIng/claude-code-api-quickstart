#!/usr/bin/env python3
"""Zero-dependency Anthropic /v1/messages Prompt Cache & latency verifier."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request


def call_messages(base_url: str, api_key: str, model: str, user_text: str) -> tuple[dict, float]:
    url = base_url.rstrip("/") + "/v1/messages"
    system_prefix = (
        "You are a concise code review assistant. Follow repository conventions strictly.\n"
        + ("Rule: keep diffs minimal, deterministic, and well-tested. " * 260)
    )
    payload = {
        "model": model,
        "max_tokens": 32,
        "system": [
            {
                "type": "text",
                "text": system_prefix,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        "messages": [{"role": "user", "content": user_text}],
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        },
        method="POST",
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=60) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    return body, (time.perf_counter() - t0) * 1000.0


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify Anthropic Prompt Cache hit rate on any gateway")
    parser.add_argument("--base-url", default=os.getenv("ANTHROPIC_BASE_URL", "https://nblol.cc"))
    parser.add_argument("--api-key", default=os.getenv("ANTHROPIC_AUTH_TOKEN") or os.getenv("ANTHROPIC_API_KEY", ""))
    parser.add_argument("--model", default="claude-sonnet-4-5")
    args = parser.parse_args()

    if not args.api_key:
        print("Error: set ANTHROPIC_AUTH_TOKEN (or pass --api-key)", file=sys.stderr)
        return 1

    print(f"Testing native /v1/messages Prompt Cache on {args.base_url} (model={args.model})...")
    for idx, prompt in enumerate(["Reply OK only (turn 1).", "Reply OK only (turn 2)."], start=1):
        try:
            body, ms = call_messages(args.base_url, args.api_key, args.model, prompt)
        except urllib.error.HTTPError as err:
            print(f"[Turn {idx}] HTTP {err.code}: {err.read().decode('utf-8', 'replace')[:300]}", file=sys.stderr)
            return 2
        usage = body.get("usage", {})
        print(
            f"[Turn {idx}] {ms:.0f}ms | input={usage.get('input_tokens', 0)} "
            f"| cache_write={usage.get('cache_creation_input_tokens', 0)} "
            f"| cache_read={usage.get('cache_read_input_tokens', 0)} "
            f"| output={usage.get('output_tokens', 0)}"
        )
        if idx == 1:
            time.sleep(1.5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
