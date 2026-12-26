# Verification record — discovery improvement

## Checks

- 52 automated tests passed, including real Chromium rendering, sitemap/index traversal, public subdomain scope, discovery priorities, XML limits, and founder/guest-speaker affiliation tests.
- Ruff lint and format checks passed; pip reports no broken requirements.
- PowerShell launcher syntax validated. Its underlying Python CLI was exercised in the live runs.
- The initial verification record is preserved in VERIFICATION_INITIAL.md.

## Latest live results

The report combines the latest Postman result from the three-company batch with fresh Supabase and Vapi runs after the navigation-budget refinement. Source retrieval timestamps are retained per page. No facts were manually inserted into the sample output.

| Domain | Status | Pages | Public emails | Verified people | Reported tokens |
| --- | --- | ---: | ---: | ---: | ---: |
| postman.com | partial | 7 | 4 | 1 | 9,170 |
| supabase.com | partial | 7 | 5 | 0 | 9,546 |
| vapi.ai | partial | 7 | 1 | 2 | 9,945 |

Vapi now includes support@vapi.ai from https://docs.vapi.ai/support and founders Jordan Dearsley (Founder & CEO) and Nikhil Gupta (Founder & CTO) from https://vapi.ai/vapicon-2026. The sitemap and discovered links were used by the program; company-specific people, addresses, and paths were not hardcoded.

The seven-page budget now favors contact discovery early, then deprioritizes repeated contact routes once a company email is present. Support subdomains, appointment announcements, and speaker pages are eligible. Login/dashboard routes and guest-company affiliations are excluded.

Partial statuses remain because unsupported candidates were removed during validation. They do not mean that crawling or API calls failed. The verified fields remain usable and each should be reviewed against its citation. LLM output can vary between runs; the narrow structured-text founder parser reduces omissions without guessing affiliations or URLs.

All API cost figures use configured standard rates, not actual invoice amounts, and exclude earlier development runs. OpenAI/Ollama are covered by adapter tests, not live provider calls. Remote CI has not been executed. No GitHub repository, recording, or submission email was published automatically.
