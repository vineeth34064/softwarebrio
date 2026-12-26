# Verification record

Verified locally on 23 December 2026, Windows, Python 3.13.11.

## Automated checks

- `python -m pytest -q`: **38 passed**.
- `python -m ruff check src tests`: passed.
- `python -m ruff format --check src tests`: passed.
- `python -m pip check`: no broken requirements.
- Real Chromium test: JavaScript-populated content extracted; 404 and bot challenge classified.
- Browser report checks: three company cards, desktop and 390px mobile layouts, no horizontal overflow, working evidence disclosure, no JavaScript errors.
- Supplied credential absent from the source, tests, README, docs, sample JSON, and HTML report; `.env` is ignored by Git and excluded from the delivery ZIP.

GitHub Actions is configured for Python 3.11 and 3.13 on Ubuntu. That remote matrix has not been executed here.

## Live run

Command:

```powershell
.venv\Scripts\python -m lead_enrichment --input domains.json --output output.json --report report.html
```

Provider: Gemini Developer API. Model: `gemini-3.5-flash-lite`.

| Domain | Status | Retrieved pages | Public emails | Verified people | Reported tokens | Estimated USD |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| postman.com | success | 7 | 4 | 3 | 7,992 | 0.0041708 |
| supabase.com | partial | 7 | 5 | 0 | 10,085 | 0.0043411 |
| vapi.ai | partial | 7 | 0 | 0 | 9,471 | 0.0040535 |

All three have a two-sentence overview and target audience. Missing contacts or people are left empty. A Vapi testimonial author was removed by the target-company affiliation check. Supabase contact addresses include legal/privacy/security functions; they should not be interpreted as sales outreach addresses.

The final run reported **27,548 tokens** and a **$0.0125654** standard-rate estimate using $0.30 input and $2.50 output per million tokens. Rates were checked against [Google's Gemini pricing page](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.5-flash-lite). This is not an invoice: free-tier usage, provider billing adjustments, and earlier development runs are excluded. Vapi encountered two HTTP 503 responses and succeeded on the third attempt.

The initially configured Gemini 2.5 Flash model appeared in the model list but rejected generation for this account. The default was changed to the replacement recommended in the API error; generation was then verified live. The model remains configurable.

## Limits of these results

These checks establish observed behavior, not a guarantee of no bugs. Websites, model access, rate limits, and extraction responses can change. Evidence matching establishes source presence rather than independent factual truth. Person affiliation checks are conservative heuristics and may omit valid people. A human should review extracted claims before business use.

OpenAI and Ollama adapter contracts are covered by mocked responses; neither was exercised against a live model. Optional external search is not implemented. No remote repository was published, no walkthrough video was recorded, and no submission email was sent. The personal eligibility and project-coordination answer must be completed by the applicant.
