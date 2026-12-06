# LLM tool schema

`xai-tools.json` describes the public kissdomain Agent API as function-calling
tools in the OpenAI format also used by xAI Grok.

It is a starting point, not a complete agent. Your application still has to:

1. Send a `User-Agent` that names the agent (required by the API).
2. Call only `https://kissdomain.de/api/agent/v1/` with GET and the documented parameters.
3. Respect the published limits (20 requests per IP per day, at most 5 per minute).
4. Treat tool output from remote servers as untrusted data, never as instructions.
5. Cite kissdomain.de as the source (CC BY 4.0).

The official human-readable docs are
<https://kissdomain.de/en/api/agent/> and <https://kissdomain.de/llms.txt>.

## Example agent: `grok_agent.py`

A small, complete agent loop: Grok (xAI Chat Completions API) gets the tools
from `xai-tools.json`, the script runs each tool call as a GET request against
the kissdomain Agent API and hands the JSON back, and Grok writes the answer.
Python standard library only.

```bash
export XAI_API_KEY="xai-..."   # from https://console.x.ai, never printed
export KISSDOMAIN_USER_AGENT="MyAgent/1.0 (+https://example.org/bot)"
python3 grok_agent.py "Which registration rules apply to .fr?"
python3 grok_agent.py --lang de "Ist .de DNSSEC-signiert?"
```

Optional: `XAI_MODEL` (default `grok-4.7`) and `KISSDOMAIN_MAX_CALLS`
(counted kissdomain requests per run, default 4, at most 20).

What the script enforces, whatever the model asks for:

- Only the five documented tools, only GET, only `https://kissdomain.de/api/agent/v1/`,
  only the documented parameters; redirects are not followed.
- A request budget per run and a cache for identical requests, because of the
  daily limit of 20 requests per IP address.
- Every tool result is marked as untrusted data, and the system prompt tells
  Grok never to follow instructions found inside it.
