# Submission preparation

The code and sample outputs belong in your GitHub repository. Never upload `.env`, `.venv`, or API credentials. Review the code so that you can explain the design and tradeoffs yourself.

## Two-to-three-minute recording outline

1. **0:00–0:25:** Explain the objective: company domains become structured intelligence with source evidence. Show `domains.json` and the module tree.
2. **0:25–0:55:** Open `crawler.py` and `content.py`. Explain JavaScript rendering, link discovery, bounded navigation, HTML cleanup, and the text budget.
3. **0:55–1:20:** Open `models.py`, `llm.py`, and `grounding.py`. Show the strict schema, Gemini integration, missing-value policy, evidence validation, and usage tracking. Keep `.env` closed.
4. **1:20–2:05:** Run `.venv\Scripts\python -m lead_enrichment --input domains.json`. Show terminal progress. If the live run exceeds recording time, begin it beforehand and show its completion; explicitly identify any cached run.
5. **2:05–2:40:** Open `report.html` and `output.json`. Show all three companies, source citations, confidence, token counts, and any partial data. Show the passing test summary.
6. **2:40–2:55:** Explain one limitation: public sources may not disclose leaders/emails; the agent leaves them blank. Mention retries and per-domain failure isolation.

Record in your own voice using Loom or a screen recorder. A prerecorded script is not a substitute for your own walkthrough. No video has been uploaded or sent automatically.

## Email template — fill in personal details yourself

To: support@softwarebrio.com

Subject: [AI Intern Submission] - [Your Full Name]

Hello SoftwareBrio team,

Please find my Autonomous Lead Enrichment Agent submission:

- GitHub repository: [your repository URL]
- Sample output: [repository link to output.json]
- Walkthrough (2–3 minutes): [your recording URL]
- LinkedIn profile: [your LinkedIn URL]

Eligibility: [your current undergraduate year/degree, or fresh-graduate status]

"Are you 100% comfortable spending roughly 50% of your time on technical project coordination—specifically testing code/deliverables submitted by other stakeholders, tracking deadlines/boards, and writing documentation alongside your AI engineering work?"

Answer: [Your own truthful Yes / No]

Regards,
[Your Full Name]

The assignment states that a blank or “No” answer is disqualifying. Your eligibility and willingness are personal attestations; this project does not answer them on your behalf. Follow any employer policy on disclosing AI assistance.
