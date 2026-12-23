# MediCheck 1.0 — project handoff

A laboratory result review portal with a React/TypeScript interface, FastAPI API, SQLite local demo and PostgreSQL deployment configuration. All seeded people and measurements are synthetic.

## Run the demonstration

Install Python 3.11 or newer. On Windows double-click `Start-MediCheck.cmd`. On macOS/Linux run `bash start-medicheck.sh`. The launcher creates a virtual environment, installs dependencies (internet required initially), and opens http://localhost:8000. The compiled frontend is included; Node is not needed to run it.

Sign in as `doctor`, `patient`, `lab`, or `admin`, password `MediCheck-Demo-2026!`. These credentials are for local demonstration only. Additional accounts are doctor2 and patient2 through patient4.

Try: lab enters a measurement → assigned doctor opens it, creates and approves a draft → doctor explicitly releases the result → patient sees the released result, approved explanation, history and PDF. Draft approval and result release are separate actions.

## Included capabilities

- Responsive English/Turkish role-specific dashboards, history charts with table alternatives, date filters and notifications.
- Manual intake, validated CSV preview and atomic confirmation, PDF text extraction and optional OCR with mandatory human review.
- Versioned demographic/specimen/context rules and immutable result snapshots; unknown or ambiguous matches remain unclassified.
- Assigned-doctor access, immutable draft versions, explicit approval/rejection, separate release, protected PDF/report downloads and basic FHIR R4 export.
- Account administration, assignments, catalogue and rule management, audit trail, messaging and appointments.
- JWT sessions, revocation, CSRF/origin checks, scrypt passwords, encrypted sensitive database fields, login throttling and security headers.
- Durable generic-email outbox with retry worker; configurable LLM draft adapter with template fallback; trainable advisory model isolated from clinical classification and release.

## Deployment

Run `python scripts/configure.py`, then `docker compose up --build`. This creates PostgreSQL and app containers with persistent volumes. API documentation: `/docs`; health: `/api/health`.

For production set APP_ENV=production, DEMO_MODE=0, secure cookies and your HTTPS PUBLIC_ORIGIN in `.env`, configure PORTAL_DOMAIN, then use the TLS overlay: `docker compose -f compose.yaml -f compose.tls.yaml up --build -d`. Review generated configuration before exposure. Start with a fresh database; disabling demo mode does not remove existing demo accounts. Preserve DATA_KEY with database backups: losing it makes encrypted fields unreadable. Back up the database and keys separately and test restoration. Initial schema uses create_all; future schema changes require reviewed migrations.

SMTP delivery requires your SMTP credentials and the mail profile (`docker compose --profile mail up -d`). Email contains a generic portal notice, no result values. Delivery is at least once: a crash after SMTP acceptance can produce a duplicate. LLM drafts require provider credentials, an approved data-processing arrangement and clinician review. No live email or paid LLM calls were made during validation.

## Development and checks

`npm ci`, `npm run typecheck`, `npm run build` rebuild the frontend. `python -m unittest discover -s tests -v` runs backend tests. Scripts include browser checks, load measurements and synthetic-model training. Read `docs/VALIDATION.md` for evidence and limits. Dependencies are pinned in requirements files and package-lock.json.

## Clinical and AI scope

Research examples cover adult plasma potassium and random plasma glucose only. Sources and exact settings are in `docs/CLINICAL-SOURCES.md`. Outside demo mode, rules require explicit local approval. No universal thresholds, diagnostic accuracy or readiness for patient care are claimed.

The bundled model is trained on synthetic data, not a clinically validated model. Install requirements-ml.txt and run `python ml/train.py --help` for training options. Use appropriately consented, de-identified, patient-disjoint real data and external validation before clinical evaluation. The model only advises the doctor; it never publishes, changes a laboratory flag or diagnoses a patient.
