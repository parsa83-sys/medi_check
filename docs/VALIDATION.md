# Validation record

- Backend: 24 automated tests passed, including role boundaries, unpublished content filtering, immutable drafts, stale import rejection, concurrent release idempotency, reassignment access removal, CSRF/origin checks and durable email failure handling. Full output: test-results.txt.
- Frontend: TypeScript check and production bundle completed. Browser run reached doctor approval/release and PDF download, patient Turkish persistence and three viewport captures, then laboratory intake. The complete browser suite did not finish; admin modal and final intake browser assertions remain unverified. Screenshots are included as inspection evidence, not a completed usability study.
- Import: 80/80 fields matched across 20 generated text PDFs. This does not measure scanned OCR accuracy or clinical-document generalization.
- Local load test: 100 concurrent requests completed successfully. See performance.json for measured latency and environment. This is a small SQLite synthetic dataset, not production sizing or a service-level guarantee.
- Synthetic model: held-out patient-disjoint precision 0.7241, recall 0.9130, F1 0.8077, ROC AUC 0.9657. These do not establish clinical performance; the requested 0.85 F1 target is not met by this demo.

Not executed: Docker/PostgreSQL integration, real SMTP delivery, live LLM provider, scanned OCR benchmark, external FHIR conformance validation, independent security assessment, real clinical model evaluation, and five-participant SUS usability study. Production operation requires clinical rule sign-off and deployment validation. Login throttling is per process; use shared gateway limits for multiple workers. Encryption covers sensitive fields, not every metadata column.
