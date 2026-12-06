# Changelog

All notable changes to this documentation repository are listed here.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and version numbers follow [Semantic Versioning](https://semver.org/).

The live Agent API is versioned separately (`api_version` in each response).
This changelog is only for the files in this repository.

## [Unreleased]

### Added

- `examples/llm/grok_agent.py`: example agent in which Grok (xAI) uses the
  Agent API as tools, with a per-run request budget, a cache and strict
  argument checks.

### Fixed

- `examples/llm/xai-tools.json`: `kissdomain_api_info` no longer offers a
  `lang` parameter, because the info endpoint rejects it.

## [0.1.0] - 2026-12-06

### Added

- README (English, with a short German section) describing the public kissdomain Agent API.
- OpenAPI 3.1 snapshot of the official public description at
  <https://kissdomain.de/api/agent/openapi.json> (API version 1.1.0).
- Minimal Python (standard library) and JavaScript (Node.js `fetch`) examples
  that call the live public API.
- Optional LLM tool definitions in `examples/llm/` for function calling.
- MIT license draft for this repository's documentation and example code.
