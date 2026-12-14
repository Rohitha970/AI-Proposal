# BriefCraft Evaluation Report — Release candidate 1.0.1

## Automated deterministic fallback checks

- Project-type classification: **20/20 (100%)** on the included small hand-labelled set.
- Clarification cue coverage: **20/20 (100%)** on the included small hand-labelled set.
- Pricing arithmetic: **PASS** — 3 × ₹2,500 = ₹7,500.
- Pricing guardrails: **PASS** — unknown service IDs and negative quantities rejected.
- Bakery regression: **PASS** — extracts 5 pages, ₹40,000 client budget and 30-day target; identifies the requested page features; asks only for missing WhatsApp integration method/provider details; prices the confirmed page scope at ₹28,000 using the CSV.
- PDF smoke test: **PASS** — generated a PDF containing the quotation and client-stated commercial facts.

## Interpretation and limitations

These results measure deterministic rules against 20 small, hand-labelled examples. They are not evidence of 100% real-world accuracy, Gemini model accuracy, human-rated proposal quality or complete end-to-end correctness. Hindi/Hinglish handling in fallback mode remains heuristic. Browser-level testing, all 15 manual sample workflows, production deployment and live Gemini API calls must be verified separately on the target environment.

## Cost estimate

- Local fallback: ₹0 in model/API charges per 100 requests (excluding hosting, electricity and development time).
- Gemini: variable by model, token usage, region, quota and provider pricing. Measure average input/output tokens and apply the current provider rates; no fixed cost is claimed.
