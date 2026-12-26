# Run the lead enrichment agent

## On this computer

The Python environment, Chromium browser, and Gemini credential are already configured locally. Open PowerShell in the project folder.

Run the three assignment targets and open the report automatically:

```powershell
.\run-agent.ps1
```

Run only Vapi:

```powershell
.\run-agent.ps1 -Domains vapi.ai
```

Run your own company list:

```powershell
.\run-agent.ps1 -Domains 'example.com','another-company.com' -MaxPages 10
```

If your Windows policy does not allow PowerShell scripts, use the Python commands directly:

```powershell
.venv\Scripts\python -m lead_enrichment --input domains.json
Start-Process report.html
```

The report opens after the run finishes. The terminal shows the pages being crawled and each company's result. A typical three-company run takes several minutes, depending on website and API response times.

Each run replaces `output.json` and `report.html`. Copy them elsewhere first if you want to preserve an older run. `output.json` checkpoints after each completed company; `report.html` is written after the batch finishes. The localhost preview opened in ChatGPT is a separate viewing session; the launcher opens the newly generated file directly and does not depend on that preview server.

## On a different computer

Install Python 3.11 or newer, extract the project, and run:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m playwright install chromium
Copy-Item .env.example .env
notepad .env
```

Set `GEMINI_API_KEY` to your own key, save the file, then run the agent. Do not overwrite an already configured `.env`, show it during recordings, or upload it to GitHub. The delivery ZIP never includes the local key.

## Read the results

- **Overview and ideal customer profile:** what the company does and who it serves.
- **Public contact points:** addresses actually published in retrieved sources. A privacy or legal address is not a sales contact.
- **Leadership and team:** names and roles with source evidence. No guessed LinkedIn URLs.
- **Evidence and research trail:** expand to see the source pages and supporting quotations.
- **Success:** all required categories have verified data, and attempted pages succeeded.
- **Partial:** useful data exists, but a category is missing or a page/evidence check failed.
- **Failed:** no grounded intelligence was produced; check the terminal notes.

The score summarizes evidence/completeness, not guaranteed factual accuracy. Review the sources before using the results.

## Useful commands

```powershell
# Test the implementation without paid API calls
.venv\Scripts\python -m pytest -q

# Retrieve websites without an LLM call
.venv\Scripts\python -m lead_enrichment vapi.ai --crawl-only --output artifacts/crawl.json

# Retry extraction from saved pages without crawling again
.venv\Scripts\python -m lead_enrichment --from-crawl artifacts/crawl.json --output artifacts/retry.json
```

## Short demonstration script

“This is my autonomous lead enrichment agent. I provide company domains, and the pipeline retrieves public pages with Playwright, including JavaScript-rendered content. It discovers relevant links, public documentation pages, and sitemap entries, while keeping a fixed crawl budget.

“It removes scripts and navigation noise, limits the context size, and asks Gemini to return a strict JSON schema. Every retained contact or person has source evidence. It checks company affiliation so that customer testimonials and guest speakers are not automatically treated as employees.

“I’ll run the three assignment domains now. The terminal shows the research progress. Once the run completes, I can open this report and expand the evidence for each company. The JSON contains the structured results, source pages, token usage, and cost estimate.

“If a website or API call fails, the pipeline records the failure and continues with the next company. When information is unavailable, it remains empty rather than being invented. The automated tests cover browser rendering, discovery, evidence validation, and failure handling.”

Use your own words and explain any partial results honestly. See `docs/SUBMISSION.md` for the recording outline and personal screening question.
