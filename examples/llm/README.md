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
