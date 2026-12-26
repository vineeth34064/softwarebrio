# Lead Atlas — Autonomous Lead Enrichment Agent

A Python agent that researches company domains with headless Chromium, cleans the rendered pages, and asks Gemini for schema-constrained company intelligence. Every retained contact and person has a verifiable source excerpt. The output includes an audit trail and a portable HTML report.

For step-by-step commands and a spoken demo script, see [How to use](HOW_TO_USE.md). On an already configured Windows checkout, `./run-agent.ps1` runs the assignment targets and opens the report.

## Quick start

Requires Python 3.11+ and an internet connection. Python 3.13 is used for local verification.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m playwright install chromium
Copy-Item .env.example .env
# Edit .env and set GEMINI_API_KEY. Do not commit it.
.venv\Scripts\python -m lead_enrichment --input domains.json
Start-Process report.html
```

If `.env` is already configured, **do not overwrite it** with the example. On macOS/Linux, use `.venv/bin/python`; install Chromium system dependencies with `python -m playwright install --with-deps chromium` when needed.

The assignment's three targets are in `domains.json`: `postman.com`, `supabase.com`, and `vapi.ai`.

The checked-in `output.json` and `report.html` are generated from a real Chromium + Gemini run. See [verification results](docs/VERIFICATION.md) for the observed results and limits. `schemas/output.schema.json` documents the full output contract. `requirements.lock` records the exact runtime and test package versions used locally; to reproduce them, install it before installing this project with `pip install -e . --no-deps`.

```powershell
# Direct domain arguments
.venv\Scripts\python -m lead_enrichment postman.com supabase.com vapi.ai

# Save pages without LLM charges
.venv\Scripts\python -m lead_enrichment --input domains.json --crawl-only --output artifacts/crawl.json

# Re-run extraction using saved pages, without another website crawl
.venv\Scripts\python -m lead_enrichment --from-crawl artifacts/crawl.json --output artifacts/reextracted.json

# Bound page requests and choose output paths
.venv\Scripts\python -m lead_enrichment postman.com --max-pages 5 --output artifacts/postman.json --report artifacts/postman.html
```

Exit codes: `0` completed (including partial data), `1` one or more domains failed, `2` configuration/startup/file error, `130` interrupted. Completed company results are atomically checkpointed after each domain. An interrupted in-progress domain must be retried.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `LLM_PROVIDER` | `gemini` | `gemini`, `openai`, or `ollama` |
| `LLM_MODEL` | Provider-specific | Gemini defaults to `gemini-3.5-flash-lite` |
| `GEMINI_API_KEY` | None | Gemini Developer API credential |
| `OPENAI_API_KEY` | None | OpenAI / compatible provider credential |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | Endpoint supporting strict JSON Schema outputs |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Local Ollama server |
| `MAX_PAGES` | `7` | Maximum attempted pages per company, 1–20 |
| `CONTEXT_TOKENS` | `12000` | Clean source budget, using the cl100k tokenizer as a proxy |
| `PAGE_TIMEOUT_SECONDS` | `30` | Timeout per browser navigation attempt |
| `LLM_TIMEOUT_SECONDS` | `120` | Timeout per provider request |
| `INPUT_USD_PER_MILLION` | Empty | Optional input price for estimated cost |
| `OUTPUT_USD_PER_MILLION` | Empty | Optional output price for estimated cost |

Environment variables override `.env`. For Ollama, set `LLM_PROVIDER=ollama` and `LLM_MODEL` to an installed instruction-following model that supports JSON Schema. For OpenAI, set `LLM_PROVIDER=openai`, `LLM_MODEL=gpt-4o-mini`, and your key. Only the Gemini path is used for the submitted live run; alternative adapter contracts are tested with mocked HTTP responses.

Model availability and prices change. Set prices from your provider's current plan; an unset price is reported as `null`, never falsely reported as free. Gemini usage includes reported thinking tokens. Counts include successful responses to invalid-output retries. A timed-out provider request may still be billable even if usage was not returned. Ollama's zero API charge excludes hardware and electricity.

## Architecture

```mermaid
flowchart LR
    A[Domain list] --> B[Validate and check public DNS]
    B --> C[Robots policy]
    C --> D[Playwright rendered pages]
    D --> E[Discover and rank company links]
    E --> D
    D --> F[Clean text and token budget]
    F --> G[LLM with JSON Schema]
    G --> H[Pydantic validation]
    H --> I[Evidence verification]
    I --> J[JSON checkpoint and HTML report]
```

| Module | Responsibility |
| --- | --- |
| `crawler.py` | Isolated browser contexts, hydration wait, ranked navigation, robots, retries, failure records |
| `discovery.py` | Bounded sitemap/index discovery with URL scope, size, request, and XML limits |
| `content.py` | Strip scripts/styles/SVG/navigation, retain public links, normalize URLs, budget context |
| `llm.py` | Gemini/OpenAI/Ollama adapters, strict schema, bounded retries, token/cost accounting |
| `models.py` | Pydantic contracts for intelligence, provenance, pages, and batch output |
| `grounding.py` | Verify quotes, emails, person names/roles and affiliation; recover explicit founder entries; cap confidence |
| `pipeline.py` | Per-domain isolation, deadlines, cached extraction, durable checkpoints |
| `report.py` | Escaped, responsive, self-contained HTML report |
| `cli.py` | CLI, configuration validation, exit codes |

The navigation loop follows discovered same-company links and stops at a fixed page budget. It also allows public `docs`, `help`, `support`, and `developers` subdomains; dashboard/login subdomains stay outside its scope. Sitemap discovery reads at most three sitemap documents, two MB per document, and 5,000 locations per document. It prioritizes company/leadership announcements, speaker pages, and real support routes over customer stories and product use-case slugs. It does not require a general agent framework or allow an LLM to execute arbitrary browser actions. The crawler strips query strings and fragments to avoid tracking duplicates and crawl traps.

## Output and interpretation

`output.json` contains `results`, one record per domain:

- `intelligence.company_overview`: two-sentence summary, or `null`.
- `target_audience`: supported ideal customer profile, or `null`.
- `contact_points`: public emails with a source URL and exact quote.
- `key_people`: names, roles, personal LinkedIn URLs when observed, and evidence.
- `data_confidence_score`: model estimate capped by a deterministic evidence/completeness heuristic.
- `pages`: cleaned text, source URL, retrieval time, status, and diagnostic for each attempted page.
- `usage`: provider-reported tokens, request attempts, and optional cost estimate.
- `warnings`: missing/removed evidence or domain failure details.

`success` means all four information categories have data and all attempted pages succeeded. `partial` means useful intelligence exists but a category is absent, a page failed, or an evidence item was removed. `failed` means no grounded intelligence was produced. `crawled` identifies deliberate retrieval-only runs. A partial result is expected for companies that do not publish emails or leadership details.

The score is **not a calibrated probability**. A source quote proves that text appeared on a page; it does not independently establish that the statement is current or true. Semantic interpretation of summaries and association of a LinkedIn URL with a person still merit human review. In addition to the LLM, a narrow parser recovers explicit `Name / Founder & CEO @ Company` speaker entries that the model omits. These candidates go through the same evidence and affiliation checks; guest affiliations are excluded.

## Resilience and boundaries

- Pages use bounded timeouts and up to two navigation attempts; transient LLM/network failures receive up to three attempts with backoff.
- 401/403/429 pages and detected challenge pages are recorded without attempts to bypass access controls.
- `robots.txt` is honored; missing robots files allow crawling, while unavailable/denied policies fail closed.
- One company failure does not prevent the next company from running. Missing data stays null/empty.
- Model outputs are schema validated. Page text is treated as untrusted data. Unsupported source quotes, emails, names/roles, and personal profile links are removed.
- Domain input and browser requests reject local/private addresses. This is a local developer tool, **not a hardened multi-tenant crawler**: use a network-isolated worker with egress controls before exposing it to untrusted public inputs. DNS prechecks do not replace network enforcement.
- The tool reads public pages; it does not log in, submit forms, send outreach, or scrape LinkedIn profiles. Only public LinkedIn links already on the company site are retained.
- A fixed hydration window may miss unusually delayed content. The page budget and text budget may miss relevant material on large sites. External search enrichment is not implemented.

## Tests and checks

```powershell
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m ruff check src tests
.venv\Scripts\python -m ruff format --check src tests
```

Tests cover JavaScript-rendered content in real Chromium using deterministic routes, 404/bot challenge handling, robots, invalid domains, token limits, evidence rejection, provider schemas/retries/usage, per-domain failure isolation, checkpoints, and HTML escaping. Tests make no paid LLM calls. The first tokenizer use downloads the public cl100k vocabulary and caches it locally.

See [submission guidance](docs/SUBMISSION.md) for the 2–3 minute walkthrough and the personal screening answer you must supply. No implementation can guarantee zero future bugs or third-party outages; the verification record documents exactly what was exercised.

## API references

- [Gemini structured outputs](https://ai.google.dev/gemini-api/docs/structured-output)
- [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing)
- [OpenAI structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
- [Playwright browser contexts and routing](https://playwright.dev/python/docs/network)
