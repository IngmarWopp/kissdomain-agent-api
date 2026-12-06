#!/usr/bin/env node
/**
 * Minimal client for the public kissdomain Agent API.
 *
 * The API is free and needs no key. You must send a User-Agent that names
 * your agent, for example: MyAgent/1.0 (+https://example.org/bot).
 *
 * Usage:
 *   node kissdomain-agent-api.mjs info
 *   node kissdomain-agent-api.mjs tld de --lang en
 *   node kissdomain-agent-api.mjs tlds --type cc --lang en
 *   node kissdomain-agent-api.mjs smtp-check example.org --lang en
 *   node kissdomain-agent-api.mjs traceroute example.org --lang en
 *
 * Optional environment variable: KISSDOMAIN_USER_AGENT
 *
 * Please cite kissdomain.de as the source (CC BY 4.0).
 * Requires Node.js 18 or later (built-in fetch).
 */

const BASE_URL = "https://kissdomain.de/api/agent/v1";
const DEFAULT_UA =
  "KissdomainAgentApiExample/1.0 (+https://kissdomain.de/api/agent/)";
const TIMEOUT_MS = 60_000;

const TLD_RE = /^\.?[a-z0-9]{2,63}(?:[.-][a-z0-9]{2,63}){0,2}$/;
const HOST_RE =
  /^(?:(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}|(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)|(?:\d{1,3}\.){3}\d{1,3})$/i;
const EMAIL_RE = /^[A-Za-z0-9._%+\-]+@([A-Za-z0-9.\-]+\.[A-Za-z]{2,63})$/;
const LANGS = new Set(["de", "en"]);
const TYPES = new Set(["cc", "legacy", "new", "geo", "sld"]);
const PROTOS = new Set(["auto", "ipv4", "ipv6"]);

function fail(message, code = 2) {
  console.error(message);
  process.exit(code);
}

function userAgent() {
  const ua = (process.env.KISSDOMAIN_USER_AGENT || DEFAULT_UA).trim();
  const lower = ua.toLowerCase();
  if (
    !ua ||
    lower.startsWith("mozilla/") ||
    lower.startsWith("curl/") ||
    lower.startsWith("python-requests/") ||
    lower.startsWith("node-fetch/")
  ) {
    fail(
      "Please set KISSDOMAIN_USER_AGENT to a name for your agent, for example: MyAgent/1.0 (+https://example.org/bot)",
    );
  }
  if (/\r|\n/.test(ua)) {
    fail("User-Agent must be a single line.");
  }
  return ua;
}

function normalizeTld(value) {
  let tld = value.trim().toLowerCase();
  if (tld.startsWith(".")) tld = tld.slice(1);
  if (!TLD_RE.test(tld)) {
    fail(`Invalid TLD: ${JSON.stringify(value)}. Examples: de, co.uk, co-uk`);
  }
  return tld;
}

function normalizeTarget(value, { allowEmail }) {
  const raw = value.trim();
  if (!raw || /\s/.test(raw)) {
    fail(
      "The target must be a single host name, IPv4 address, or (for smtp-check) e-mail address.",
    );
  }
  if (raw.includes("://") || raw.includes("/") || (raw.includes("@") && !allowEmail)) {
    fail("Please pass a host name or public IPv4 address, without a URL scheme or path.");
  }
  if (allowEmail && raw.includes("@")) {
    if (!EMAIL_RE.test(raw)) fail(`Invalid e-mail or domain: ${JSON.stringify(value)}`);
    return raw;
  }
  if (!HOST_RE.test(raw) || raw.length > 254) {
    fail(`Invalid host or domain: ${JSON.stringify(value)}`);
  }
  return raw;
}

function parseArgs(argv) {
  const args = {
    command: null,
    positional: [],
    lang: null,
    type: null,
    proto: null,
    all: false,
    maxPrint: 5,
  };
  if (argv.length === 0) {
    printHelp();
    process.exit(2);
  }
  args.command = argv[0];
  const rest = argv.slice(1);
  for (let i = 0; i < rest.length; i += 1) {
    const token = rest[i];
    if (token === "--lang") {
      const value = rest[(i += 1)];
      if (!LANGS.has(value)) fail(`--lang must be one of: ${[...LANGS].join(", ")}`);
      args.lang = value;
    } else if (token === "--type") {
      const value = rest[(i += 1)];
      if (!TYPES.has(value)) fail(`--type must be one of: ${[...TYPES].join(", ")}`);
      args.type = value;
    } else if (token === "--proto") {
      const value = rest[(i += 1)];
      if (!PROTOS.has(value)) fail(`--proto must be one of: ${[...PROTOS].join(", ")}`);
      args.proto = value;
    } else if (token === "--all") {
      args.all = true;
    } else if (token === "--max-print") {
      const value = Number(rest[(i += 1)]);
      if (!Number.isInteger(value) || value < 1) fail("--max-print must be a positive integer");
      args.maxPrint = value;
    } else if (token === "--help" || token === "-h") {
      printHelp();
      process.exit(0);
    } else if (token.startsWith("-")) {
      fail(`Unknown option: ${token}`);
    } else {
      args.positional.push(token);
    }
  }
  return args;
}

function printHelp() {
  console.log(`Usage:
  node kissdomain-agent-api.mjs info
  node kissdomain-agent-api.mjs tld <tld> [--lang de|en]
  node kissdomain-agent-api.mjs tlds [--type cc|legacy|new|geo|sld] [--lang de|en] [--all]
  node kissdomain-agent-api.mjs smtp-check <domain-or-email> [--lang de|en] [--proto auto|ipv4|ipv6]
  node kissdomain-agent-api.mjs traceroute <host-or-ipv4> [--lang de|en] [--proto auto|ipv4|ipv6]

The API is free and needs no key. Set KISSDOMAIN_USER_AGENT to name your agent.
Please cite kissdomain.de as the source (CC BY 4.0).`);
}

function buildUrl(path, query) {
  const url = new URL(BASE_URL + path);
  for (const [key, value] of Object.entries(query)) {
    if (value != null) url.searchParams.set(key, value);
  }
  return url;
}

async function request(path, query, { maxPrint } = {}) {
  const url = buildUrl(path, query);
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
  let response;
  try {
    response = await fetch(url, {
      method: "GET",
      headers: {
        "User-Agent": userAgent(),
        Accept: "application/json",
      },
      redirect: "manual",
      signal: controller.signal,
    });
  } catch (err) {
    fail(`Request failed: ${err.message || err}`);
  } finally {
    clearTimeout(timer);
  }

  const bodyText = await response.text();
  console.log(`HTTP ${response.status} ${url}`);
  for (const name of [
    "x-ratelimit-limit",
    "x-ratelimit-remaining",
    "x-ratelimit-reset",
    "retry-after",
    "etag",
  ]) {
    const value = response.headers.get(name);
    if (value) console.log(`${name}: ${value}`);
  }

  let parsed;
  try {
    parsed = JSON.parse(bodyText);
  } catch {
    console.log(bodyText);
    process.exit(response.ok ? 0 : 1);
  }

  let output = parsed;
  if (maxPrint && parsed && typeof parsed === "object") {
    const data = parsed.data;
    if (data && typeof data === "object" && !Array.isArray(data)) {
      for (const key of ["tlds", "items", "extensions"]) {
        const items = data[key];
        if (Array.isArray(items) && items.length > maxPrint) {
          const previewData = { ...data };
          previewData.count = data.count ?? items.length;
          previewData[key] = items.slice(0, maxPrint);
          previewData.note = `Showing ${maxPrint} of ${items.length} items. Pass --all to print the full JSON.`;
          output = { ...parsed, data: previewData };
          break;
        }
      }
    }
  }

  console.log(JSON.stringify(output, null, 2));
  if (!response.ok) process.exit(1);
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const query = {};
  if (args.lang) query.lang = args.lang;
  if (args.proto) query.proto = args.proto;

  switch (args.command) {
    case "help":
    case "--help":
    case "-h":
      printHelp();
      return;
    case "info":
      if (args.lang) fail("The info endpoint does not accept ?lang=.");
      await request("/", {});
      return;
    case "tlds":
      if (args.type) query.type = args.type;
      await request("/tlds", query, {
        maxPrint: args.all ? null : args.maxPrint,
      });
      return;
    case "tld":
      if (args.positional.length !== 1) fail("Usage: tld <tld>");
      await request(`/tld/${encodeURIComponent(normalizeTld(args.positional[0]))}`, query);
      return;
    case "smtp-check":
      if (args.positional.length !== 1) fail("Usage: smtp-check <domain-or-email>");
      query.q = normalizeTarget(args.positional[0], { allowEmail: true });
      await request("/tools/smtp-check", query);
      return;
    case "traceroute":
      if (args.positional.length !== 1) fail("Usage: traceroute <host-or-ipv4>");
      query.q = normalizeTarget(args.positional[0], { allowEmail: false });
      await request("/tools/traceroute", query);
      return;
    default:
      fail(`Unknown command: ${args.command}`);
  }
}

main();
