# Delivery plan and sprint log

## Program goal

Move from a promising prototype to a reproducibly runnable, measurable, secure, and maintainable portfolio system.

## Sprint 0 — Baseline

- Cloned and inspected `fix/boot-blockers`.
- Confirmed missing lockfiles, CI, integration tests, and operational docs.
- Identified Alembic driver mismatch as a boot blocker.

## Sprint 1 — Reproducibility

- Added `backend/requirements.lock` with CPU-only torch.
- Added `frontend/package-lock.json`.
- Added GitHub Actions for lint, format, migrations, tests, and frontend build.
- Added production frontend Docker build and backend locked install.
- Fixed Alembic to use psycopg2 explicitly.
- Verified frontend build, backend import, migrations, and unit tests.

## Sprint 2 — Integration and isolation

- Added eight PostgreSQL/API integration tests.
- Covered upload → ingestion → retrieval → cited answer, streaming, dedup, abstention, tenant denial, and private visibility.
- Fixed short documents being discarded by the chunker.

## Sprint 3 — Evaluation

- Expanded dataset from 3 to 50 questions.
- Added eight-document synthetic corpus.
- Added configurable offline benchmark with vector-weight comparisons and percentiles.
- Added no-answer abstention and false-evidence metrics.
- Real-model run blocked by 2 GB host RAM; no results claimed.

## Sprint 4 — Hardening

- Added database dedup constraints and race handling.
- Added file-signature validation.
- Made CORS origins configurable.
- Added phase-level OpenTelemetry spans.
- Added concurrent upload and invalid-content tests.

## Sprint 5 — Documentation

- Rewrote README around verified status.
- Added quickstart, evaluation, performance, runbook, threat model, and API guide.
- Recorded remaining gaps explicitly.

## Decision pending

Keep BGE-M3 and run the benchmark on a 4 GB+ host, or switch to a smaller embedding model for local benchmarking.
