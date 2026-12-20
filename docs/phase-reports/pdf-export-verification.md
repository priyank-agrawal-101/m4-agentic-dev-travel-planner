# PDF export and future requests

Implemented and verified locally on 20 December 2026.

Stored itineraries now offer **Download PDF** alongside JSON and Markdown. The
backend generates the PDF from the authorized stored `PlanningResult`; exports do
not enqueue a job, regenerate a plan or call a model. Failed/unresolved stored
results preserve their status, available draft and review issues in the PDF.

The printable A4 document includes status/run metadata, requirements, accommodation,
whole-party AED budget, each day's stops and transport, review/revisions, assumptions,
cost evidence and source links. It uses packaged TrueType fonts, wrapping tables,
repeated table headers and page numbers. Data is escaped before ReportLab markup
parsing. Unknown activity/meal costs are labeled unpriced rather than treated as free.

`GET /v1/runs/{run_id}/export?format=pdf` returns binary `application/pdf`, a `.pdf`
attachment filename and `Cache-Control: no-store`, under the existing session
ownership checks. The Next.js proxy validates type/signature, preserves the bytes
and retains JSON error handling. Export controls wrap on mobile. OpenAPI/generated
frontend contracts and the hosted replay script include PDF.

Verification:

- 201 Python tests, including PDF extraction, status/evidence preservation, long
  escaped names, stored-result immutability, repeatable export and HTTP ownership.
- 19 Chrome browser tests, including a PDF download with a `.pdf` filename and PDF
  signature through the UI/proxy, plus existing mobile, keyboard and recovery flows.
- Actual localhost UI download through the restarted backend and signed proxy.
- Python Ruff/format/mypy, frontend types/lint/build and contract drift checks,
  dependency compatibility and Python sdist/wheel build.
- A 16-page seven-day sample (about 73 KB) rendered locally; page overview, cover,
  day table, review and final source page were visually checked for legibility,
  wrapping and page breaks.

Sample: `output/pdf/dubai-itinerary-sample.pdf`. Local download verification is in
`data/runtime/pdf-export/`. Rendered inspection pages are in ignored `tmp/pdfs/`.
ReportLab and Pillow are pinned runtime dependencies; pypdf supports development
checks. Local PyMuPDF rendering tools are not required in the hosted backend image.

The requested USD/INR currency switcher (fixed or live rates), current-events
internet search, weather/temperature and map visualization are recorded in
[feature-requests.md](../feature-requests.md). They remain requested/deferred and were
not added to the current runtime. Hosting verification remains pending.
