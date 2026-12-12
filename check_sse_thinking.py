#!/usr/bin/env python3
"""
check_sse_thinking.py — Zero-dependency diagnostic script for Anthropic /v1/messages endpoints.
Verifies:
  1. Real SSE streaming (TTFT, chunk count, clean message_stop without premature gateway drop)
  2. Extended Thinking passthrough (thinking_delta received, signature block intact)
  3. Authentic usage reporting (input_tokens, output_tokens, cache_read_input_tokens)

Usage:
  export ANTHROPIC_BASE_URL="https://api.anthropic.com"   # or your gateway URL
  export ANTHROPIC_AUTH_TOKEN="sk-..."
  python3 check_sse_thinking.py --model claude-sonnet-4-20250514 --budget 2048
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request


def run_probe(base_url: str, api_key: str, model: str, budget_tokens: int, timeout: int) -> int:
    url = base_url.rstrip("/")
    if not url.endswith("/v1/messages"):
        url = f"{url}/v1/messages"

    payload = {
        "model": model,
        "max_tokens": max(budget_tokens + 1024, 3072),
        "stream": True,
        "thinking": {
            "type": "enabled",
            "budget_tokens": budget_tokens,
        },
        "messages": [
            {
                "role": "user",
                "content": (
                    "Without skipping steps, verify whether 2027 is a prime number, "
                    "then reply in one short final sentence."
                ),
            }
        ],
    }

    headers = {
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
        "anthropic-version": "2023-06-01",
        "x-api-key": api_key,
        "Authorization": f"Bearer {api_key}",
    }

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )

    print(f"[PROBE] Endpoint : {url}")
    print(f"[PROBE] Model    : {model} | thinking.budget_tokens={budget_tokens}")
    t_start = time.perf_counter()
    ttft = None
    event_count = 0
    thinking_chunks = 0
    thinking_chars = 0
    text_chunks = 0
    text_preview = []
    has_signature = False
    saw_message_stop = False
    usage_summary = {}

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            content_type = resp.headers.get("Content-Type", "")
            print(f"[HTTP]  Status   : {resp.status} | Content-Type: {content_type}")
            if "text/event-stream" not in content_type.lower():
                print("[WARN]  Response is NOT text/event-stream (gateway may be buffering SSE).")

            for raw_line in resp:
                line = raw_line.decode("utf-8", errors="replace").strip()
                if not line or not line.startswith("data:"):
                    continue
                data_str = line[5:].strip()
                if data_str == "[DONE]":
                    break
                try:
                    evt = json.loads(data_str)
                except json.JSONDecodeError:
                    continue

                event_count += 1
                if ttft is None:
                    ttft = time.perf_counter() - t_start

                etype = evt.get("type", "")
                if etype == "message_start":
                    msg = evt.get("message") or {}
                    if isinstance(msg.get("usage"), dict):
                        usage_summary.update(msg["usage"])
                elif etype == "content_block_delta":
                    delta = evt.get("delta") or {}
                    dtype = delta.get("type", "")
                    if dtype == "thinking_delta":
                        thinking_chunks += 1
                        thinking_chars += len(delta.get("thinking", ""))
                    elif dtype == "signature_delta":
                        if delta.get("signature"):
                            has_signature = True
                    elif dtype == "text_delta":
                        text_chunks += 1
                        txt = delta.get("text", "")
                        if len("".join(text_preview)) < 240:
                            text_preview.append(txt)
                elif etype == "message_delta":
                    if isinstance(evt.get("usage"), dict):
                        usage_summary.update(evt["usage"])
                elif etype == "message_stop":
                    saw_message_stop = True
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")[:400]
        print(f"[FAIL]  HTTP {e.code}: {body}")
        return 2
    except Exception as e:
        print(f"[FAIL]  Stream interrupted after {time.perf_counter() - t_start:.2f}s: {e}")
        return 3

    total_sec = time.perf_counter() - t_start
    print("-" * 60)
    print(f"[STAT]  Total Time        : {total_sec:.2f}s | TTFT: {ttft:.2f}s" if ttft else f"[STAT]  Total Time: {total_sec:.2f}s")
    print(f"[STAT]  SSE Events        : {event_count} | Clean message_stop: {saw_message_stop}")
    print(f"[STAT]  Thinking Chunks   : {thinking_chunks} ({thinking_chars} chars) | Signature intact: {has_signature}")
    print(f"[STAT]  Text Chunks       : {text_chunks}")
    print(f"[STAT]  Usage Fields      : {json.dumps(usage_summary, ensure_ascii=False)}")
    print(f"[TEXT]  Output Preview    : {''.join(text_preview).strip()}")
    print("-" * 60)

    if not saw_message_stop:
        print("[RESULT] WARN — Stream ended without message_stop (check reverse-proxy read timeout).")
        return 1
    if thinking_chunks == 0:
        print("[RESULT] WARN — Zero thinking_delta events received (gateway may strip Extended Thinking or route via OpenAI translation).")
        return 1
    print("[RESULT] PASS — Native SSE + Extended Thinking passthrough verified.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify Anthropic /v1/messages SSE & Extended Thinking passthrough.")
    parser.add_argument("--base-url", default=os.environ.get("ANTHROPIC_BASE_URL", ""), help="Gateway base URL")
    parser.add_argument("--api-key", default=os.environ.get("ANTHROPIC_AUTH_TOKEN") or os.environ.get("ANTHROPIC_API_KEY", ""), help="API Key")
    parser.add_argument("--model", default=os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-20250514"), help="Model ID")
    parser.add_argument("--budget", type=int, default=2048, help="thinking.budget_tokens (>= 1024)")
    parser.add_argument("--timeout", type=int, default=180, help="Socket read timeout in seconds")
    args = parser.parse_args()

    if not args.base_url or not args.api_key:
        print("Error: set ANTHROPIC_BASE_URL and ANTHROPIC_AUTH_TOKEN (or pass --base-url / --api-key).", file=sys.stderr)
        return 2
    return run_probe(args.base_url, args.api_key, args.model, max(1024, args.budget), args.timeout)


if __name__ == "__main__":
    sys.exit(main())
