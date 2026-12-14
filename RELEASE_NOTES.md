# Release candidate 1.0.1

This is the finalized candidate archive prepared for the 4ARKS AI-E take-home project.

## Included improvements
- Accurate extraction of explicit website page counts (e.g. 5-page).
- INR client budget and stated delivery window extraction.
- Relevant feature list instead of a generic placeholder.
- Clarification questions limited to information that remains unknown.
- Zero-quantity integration line when an integration is requested but its implementation details are not confirmed.
- UI budget comparison and PDF commercial facts.
- Automated bakery regression test.

## Verification performed
- Python compile check: passed.
- Included 20-case deterministic evaluation: passed.
- Bakery regression: passed.
- PDF generation smoke test: passed.

## Not claimed as verified
The build container did not include Flask or google-genai, and internet access was unavailable. Therefore full Flask server/browser integration, Render deployment, and live Gemini API calls have not been independently tested in this environment. Run the Windows verification checklist in README before submission.

## Freeze this release
After your local tests pass, create a Git tag `v1.0.1` and keep a backup copy of this archive. A Git tag records the release point; it does not prevent an authorized repository owner from changing files.
