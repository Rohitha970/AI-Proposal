# BriefCraft — AI Proposal & Quotation Generator (4ARKS AI-E)

A Flask application that converts rough client briefs, WhatsApp messages and meeting notes into a structured digital-services proposal. It supports English, Hindi and Hinglish input, asks clarification questions, prices only from a CSV rate card, exports PDF, creates a WhatsApp summary, and stores reusable proposal drafts locally.

## Features implemented

- Text input for free-text briefs, WhatsApp chats and meeting notes.
- 15 realistic built-in sample briefs covering websites, e-commerce, mobile apps, CRM, SEO, social media and paid ads.
- Gemini generation when a valid API key/model is configured; deterministic local fallback when the key is absent or the Gemini request/response fails.
- Structured output: project classification, summary, extracted client budget and deadline, requirements, missing information, relevant questions, deliverables, features, milestones, timeline, exclusions and assumptions.
- Conservative quantities: explicit page counts are split into one base landing page plus additional pages; unconfirmed quantities remain zero and are not priced. The UI explains pending confirmations.
- Budget comparison: extracts a client-stated INR budget when clearly present and compares it with the rate-card subtotal; it never treats the budget as a price.
- Clarification filtering: avoids asking again for page counts, budget and deadline already explicitly stated; asks for integration details when the provider/data flow remains unclear.
- Authoritative `data/rate_card.csv`. The model never sets prices; server-side Decimal arithmetic calculates every line and total. Unknown IDs, negative quantities, duplicate IDs and unreasonable quantities are rejected.
- Editable quote quantities with server-side repricing.
- Downloadable PDF proposal and copyable WhatsApp-ready summary.
- Local SQLite proposal history: save and reload proposals.
- Health and rate-card endpoints.
- 20-case deterministic evaluation covering project type and clarification cues, plus pricing arithmetic and guardrail checks.

## Windows setup (PowerShell)

Open this folder in VS Code, then run in its terminal:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Open `.env`. For local fallback-only use, leave `GEMINI_API_KEY` blank. For Gemini, add your own Google AI Studio API key and choose a model that is enabled for your account/project. Do not commit `.env`.

Start the app:

```powershell
python app.py
```

Open http://127.0.0.1:5000. Keep the terminal open while using it.

## Model and fallback

- Model integration: Google Gemini through `google-genai`.
- Default configured model ID: `gemini-2.5-flash`; change `GEMINI_MODEL` only to a model available to your Google AI Studio project.
- The API key is optional. If missing, or if the API call/JSON validation fails, the deterministic fallback is used and the UI displays the source/status.
- Gemini free-tier availability, quotas and price depend on the user's account, region, model and current provider terms. This app does not promise free quota or automatically enable paid billing.

## Rate card and calculation rules

`data/rate_card.csv` contains synthetic demonstration prices in INR, not a real agency quote or market research. Each line amount is `confirmed quantity × CSV rate`. The server reads the CSV and recalculates the quote on every edit and PDF request. The browser cannot submit its own rate or total. Tax, hosting, third-party subscriptions and advertising spend are excluded unless separately represented by a rate-card service. A zero quantity means the scope needs confirmation; it is not a confirmed price.

## Evaluation

Run:

```powershell
python evaluation/evaluate.py
```

Current deterministic fallback results on the included labelled set:

- Project type classification: 20/20 (100%).
- Clarification cue coverage: 20/20 (100%).
- Pricing arithmetic: passed (3 × ₹2,500 = ₹7,500).
- Pricing guardrails: passed (unknown service ID and negative quantity rejected).
- Bakery regression: passed (5-page scope, ₹40,000 budget, 30-day target, feature extraction and pending WhatsApp integration details).

These are **small, hand-labelled local fallback tests**, not a claim of 100% real-world accuracy, Gemini accuracy, human-rated proposal quality or end-to-end accuracy. Before submission, manually test all 15 sample briefs and at least 5 fresh briefs, record actual Gemini behaviour if configured, and retain representative outputs in the report.

### Approximate cost per 100 requests

- Local fallback: ₹0 in model/API charges per 100 requests (excluding hosting, electricity and developer time).
- Gemini: variable; cannot be stated honestly without the selected model's current input/output token prices and measured average token counts. Estimate using: `100 × (avg input tokens × input price/token + avg output tokens × output price/token)`. If requests remain within the provider's eligible free quota, API charges may be ₹0; quota and availability are not guaranteed. Do not enable paid billing unless you choose to.

## Assumptions and limitations

- Sample briefs and rate-card prices are synthetic; no real customer data is included.
- Missing budget, deadline, page/screen/module/post counts and integration providers are asked about rather than silently invented.
- Timelines remain provisional until scope, dependencies and client deadline are confirmed.
- Hindi/Hinglish interpretation in the local fallback is heuristic; Gemini language quality must be reviewed by a human.
- SQLite proposal history is local to this deployment. For production multi-user use, add authentication, access controls, managed database, backups and retention policy.
- PDF is implemented. DOCX export is not implemented.
- This is a drafting aid; an agency employee must review scope, quantities, timeline, taxes and commercial terms before sending a client proposal.

## Deployment

Use a production WSGI host (not Flask's development server). Typical Render start command:

```bash
gunicorn app:app
```

Set `GEMINI_API_KEY` (optional), `GEMINI_MODEL`, `FLASK_SECRET_KEY`, and `FLASK_DEBUG=false` as host environment variables. Do not upload `.env`, local SQLite data or generated PDFs.

## Security / data handling

- `.env`, SQLite database, bytecode and generated PDFs are excluded by `.gitignore`.
- Request size is limited to 200 KB.
- Use mock/sample data only. Do not enter personal or real customer information.
- Do not commit keys, passwords or real client briefs.


## Release note — 1.0.1 (finalized candidate)

This release candidate improves deterministic extraction of page counts, INR budget and client-stated delivery windows; extracts explicitly named website features; limits clarification questions to genuinely missing information; displays a budget comparison; and includes the client-stated budget/deadline in the PDF. The bakery regression case is included in the automated evaluation.

Before treating this as production-ready, run the complete browser workflow on the target Windows machine and verify the Gemini path with the user's own configured API key. The packaging environment used to prepare this archive did not have Flask or google-genai installed, so a full Flask server/browser integration test and live Gemini API test were not performed here.
