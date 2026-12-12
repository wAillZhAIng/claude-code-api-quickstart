# Claude Code & Cursor API Quickstart + Prompt Cache Verifier

A zero-dependency toolkit and configuration guide for developers running **Claude Code CLI**, **Cursor IDE**, and **Codex CLI** with native Anthropic `/v1/messages` (preserving `cache_control` Prompt Cache & Extended Thinking) and OpenAI `/v1/responses`.

## 1. Why Prompt Cache Verification Matters

When coding on medium-to-large repositories, Claude Code sends 30K–100K input tokens per turn. If an intermediate proxy translates Anthropic requests into OpenAI Chat format and strips `cache_control` blocks, every turn bills at 100% input cost instead of the ~10% `cache_read_input_tokens` rate.

Run the included zero-dependency `check_prompt_cache.py` script (Python 3 stdlib only) to verify your endpoint actually returns `cache_read_input_tokens > 0`:

```bash
export ANTHROPIC_BASE_URL="https://nblol.cc"
export ANTHROPIC_AUTH_TOKEN="<YOUR_API_KEY>"
python check_prompt_cache.py --model claude-sonnet-4-5
```

### Extended Thinking & SSE Stream Continuity Check (`check_sse_thinking.py`)

When running long repository refactors with Extended Thinking enabled, poorly configured reverse proxies often cut off SSE streams around 60–90s or silently drop `thinking_delta` / `signature_delta` blocks during format translation.

Run `check_sse_thinking.py` (Python 3 stdlib only) to verify `text/event-stream` delivery, `thinking_delta`, `signature_delta`, and clean `message_stop` termination:

```bash
export ANTHROPIC_BASE_URL="https://nblol.cc"
export ANTHROPIC_AUTH_TOKEN="<YOUR_API_KEY>"
python check_sse_thinking.py --model claude-sonnet-4-20250514 --budget 2048
```

## 2. 30-Second Setup (No Extra Tools Required)

### Claude Code CLI (macOS / Linux)
```bash
export ANTHROPIC_BASE_URL="https://nblol.cc"
export ANTHROPIC_AUTH_TOKEN="<YOUR_API_KEY>"
claude
```

### Claude Code CLI (Windows PowerShell)
```powershell
$env:ANTHROPIC_BASE_URL="https://nblol.cc"
$env:ANTHROPIC_AUTH_TOKEN="<YOUR_API_KEY>"
claude
```

### Cursor IDE
1. Open **Cursor Settings -> Models**
2. Enable **Override OpenAI Base URL** and set `https://nblol.cc/v1`
3. Paste your API key and click **Verify**

### Codex CLI
```bash
export OPENAI_BASE_URL="https://nblol.cc/v1"
export OPENAI_API_KEY="<YOUR_API_KEY>"
codex
```

## 3. References
- Native dual-protocol gateway used in testing: https://nblol.cc
- Deep-dive writeup (Chinese, Zhihu EP.03): https://zhuanlan.zhihu.com/p/2114775385711892187
