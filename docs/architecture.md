# RepoLens Architecture

**Status:** In progress. The repository contains the Nuxt landing page and a FastAPI foundation with liveness, database-backed repository submission, persisted job-status reads, and an opt-in transactional outbox dispatcher. Alembic includes repository snapshot, source-file version, and snapshot membership tables. The dispatcher publishes job IDs to Redis using PostgreSQL row locks; the Celery consumer now performs guarded job claims and duplicate suppression, while repository processing and frontend submission/progress remain.

## Overview

RepoLens is a modular monolith with a FastAPI HTTP API and a separately run Celery ingestion worker. Both use the same Python application modules and PostgreSQL database. A lightweight outbox dispatcher in the API process publishes job IDs; it never performs repository processing. Redis transports background jobs; PostgreSQL remains the source of truth for repository and job state.

```mermaid
flowchart LR
    Browser[Nuxt frontend] -->|REST| API[FastAPI API]
    API -->|transaction: repository + job + outbox| PG[(PostgreSQL)]
    Outbox[Outbox publisher] -->|Celery message: job ID| Redis[(Redis broker)]
    API --> Outbox
    Redis --> Worker[Celery ingestion worker]
    Worker -->|job state + file metadata| PG
    Worker -->|HTTPS Git operations| GitHub[github.com]
    API -->|repository, job, file queries| PG
```

The worker receives only a job identifier, reloads authoritative inputs from PostgreSQL, and performs repository processing outside the HTTP request lifecycle. Do not use FastAPI `BackgroundTasks` for indexing.

## Technology baseline

- Frontend: Nuxt 4, Vue 3, TypeScript.
- Backend: Python 3.12+, FastAPI, SQLAlchemy 2.x, and Alembic.
- Queue: Celery with Redis as the broker.
- Persistence: PostgreSQL; add the `pgvector` extension for semantic search in Milestone 3.
- Parsing: Tree-sitter grammars for JavaScript, TypeScript, and Python in Milestone 2.

The generated frontend currently uses Nuxt `^4.7.0`, whose runtime requires Node.js 22.22.3 or newer on the Node 22 line. Use a Nuxt-supported even-numbered Node release when running the frontend.

## Component responsibilities

| Component | Responsibility |
| --- | --- |
| `apps/web` | Repository submission, job progress, repository list, and file-tree UI. Calls the API; it never accesses PostgreSQL or Redis directly. |
| FastAPI API | Validate requests, canonicalize GitHub URLs, apply business rules, create repository/job records, expose read APIs, and return consistent errors. Route handlers stay thin. Its lightweight outbox dispatcher only publishes job IDs. |
| Services | Own use cases such as submitting an ingestion, applying job-state transitions, and building a repository file listing. |
| Data-access repositories | Own SQLAlchemy queries and transactions. Callers pass repository/job identifiers explicitly; queries are scoped by repository. |
| Ingestion worker | Fetch a public repository, enforce processing limits, filter files, compute hashes and metadata, and persist a complete snapshot. It never imports or executes repository code. |
| PostgreSQL | Durable source of truth for repositories, jobs, snapshots, file versions, symbols, chunks, and dependency edges. Add `pgvector` only when semantic search is implemented. |
| Redis + Celery | Deliver retryable ingestion messages. Redis is a broker, not the authoritative job-status store. |
| Retrieval services (later) | Search PostgreSQL full-text and vector indexes, assemble source evidence, and request grounded responses from a configured model provider. |

Use synchronous SQLAlchemy 2.x sessions for the initial API and worker. This keeps transaction and Celery task behavior straightforward; move a measured I/O bottleneck to async code only when needed. Use Alembic migrations; do not create production schemas automatically at application startup.

## Proposed monorepo layout

```text
RepoLens/
├── apps/
│   └── web/
│       ├── app/
│       │   ├── components/
│       │   ├── composables/
│       │   ├── pages/
│       │   ├── types/
│       │   └── app.vue
│       ├── nuxt.config.ts
│       └── package.json
├── services/
│   └── api/
│       ├── app/
│       │   ├── api/v1/routes/
│       │   ├── core/                 # settings, logging, errors
│       │   ├── db/                   # engine, session, declarative base
│       │   ├── models/               # SQLAlchemy models
│       │   ├── schemas/              # Pydantic request/response schemas
│       │   ├── repositories/         # database access only
│       │   ├── services/             # use cases and business rules
│       │   ├── ingestion/            # GitHub client, filters, scanner
│       │   ├── workers/              # Celery app, tasks, and outbox dispatcher
│       │   └── main.py
│       ├── migrations/               # Alembic
│       ├── tests/
│       ├── alembic.ini
│       └── pyproject.toml
├── infrastructure/
│   └── docker-compose.yml            # PostgreSQL and Redis for local development
├── docs/
│   ├── architecture.md
│   ├── database-design.md
│   └── decisions/
└── README.md
```

Nuxt 4 uses the `app/` directory; keep the frontend's routes, components, and composables there. Add modules only when a milestone needs them. Configuration and secrets belong in environment variables, never in source control.

## Database schema proposal

The initial schema separates a repository from each ingestion attempt and each successfully indexed commit. It also keeps file content versions reusable across snapshots.

| Entity | Key data and purpose |
| --- | --- |
| `repositories` | UUID, canonical GitHub URL, owner/name, default branch, last indexed commit/time. Unique canonical URL prevents duplicate repository records. |
| `ingestion_jobs` | Repository ID, status, idempotency key, attempts, stage/progress counts, resolved commit, sanitized error, lifecycle timestamps. A partial unique index allows only one active job per repository. |
| `repository_snapshots` | Repository ID, commit SHA, `building`/`ready`/`failed` status, timestamps. A unique repository+commit pair makes a commit indexable once. Only ready snapshots are visible to file-list APIs. |
| `source_files` | Repository ID, relative path, SHA-256, Git blob ID, size, language. Unique repository+path+hash reuses unchanged content versions. Raw file bodies are not stored in Milestone 1. |
| `snapshot_files` | Snapshot ID, source-file ID, repository ID, and path. Maps the complete file tree for each commit, including additions, removals, and renames. Composite foreign keys prevent cross-repository mappings. |
| `outbox_events` | Ingestion job ID, event type, bounded payload containing job metadata only, dispatch attempts/time. Makes queue publication recoverable after the API commits a job. |
| `code_symbols` (Milestone 2) | File-version ID, symbol name/kind, parser version, start/end lines. |
| `dependency_edges` (Milestone 2) | Snapshot ID, source file, optional internal target, import specifier, resolution kind, line. |
| `code_chunks` (Milestone 3) | File-version ID, chunk text/hash, line range, chunker/parser version. |
| `embeddings` (Milestone 3) | Chunk ID, model/version, vector. Add after choosing an embedding model and vector dimension. |

Repository-owned rows carry `repository_id`; read queries always scope by it, and composite foreign keys enforce same-repository relationships. `users`, `organizations`, and chat tables are deferred until their ownership, retention, and authorization rules are designed. See [database-design.md](./database-design.md) for proposed columns, constraints, relationships, and indexes.

## Initial API contracts

All routes are versioned under `/api/v1`. JSON responses use snake_case. The API has no user authentication in the first public-repository prototype; keep it bound to a developer/local environment until authentication and abuse controls are designed.

| Method and route | Contract |
| --- | --- |
| `POST /repositories` | Body: `{ "github_url": "https://github.com/owner/repo" }`; requires an `Idempotency-Key` header. Returns `202` with `{ "repository_id": "uuid", "job_id": "uuid", "status": "queued" }`. A repeated key returns the original job. A different request while an ingestion is active returns `409`. |
| `GET /repositories` | Returns a paginated list of repository metadata and each repository's latest job/index status. |
| `GET /repositories/{repository_id}` | Returns canonical URL, owner/name, default branch, latest indexed commit, and latest job status. |
| `GET /jobs/{job_id}` | Returns durable status, stage, attempt count, scanned file/byte counts, and sanitized failure information where applicable. |
| `GET /repositories/{repository_id}/files?prefix=&cursor=&limit=` | Returns paginated file metadata for the latest successful snapshot. The frontend builds the explorer tree from relative paths. Return `409` until a successful snapshot exists. |

Use `404` for unknown IDs; `422` for malformed request fields; `400` for rejected repository URLs; `409` for active-job conflicts or an unindexed repository; and `429`/`413` when request or processing quotas are exceeded. Never return clone output, credentials, stack traces, or unsanitized repository content in error messages.

## Ingestion sequence and job lifecycle

1. The API parses and canonicalizes the URL. Accept only HTTPS URLs on `github.com` matching a single public `owner/repository` path. Reject credentials, ports, query strings, fragments, encoded separators, extra path segments, and alternate schemes.
2. In one database transaction, upsert the repository and create an idempotent `queued` job plus an outbox event. Return `202` without waiting for GitHub or file processing.
3. The API process's lightweight outbox poller sends a Celery message containing only the job ID to Redis. It marks the outbox event dispatched only after broker publication succeeds. This polling is not an ingestion task; multiple API instances coordinate claims with database row locks.
4. The worker claims the job using a conditional database state transition. Duplicate deliveries that find a terminal or already-claimed job do not repeat completed work.
5. In a per-job temporary directory, fetch the default branch with a bounded, non-interactive Git operation. Do not check out files. Read Git tree/blob metadata and content through Git plumbing, not by executing repository tools or extracting an archive.
6. Reject unsupported Git object types, excluded paths, binary files, oversized files, and repositories beyond configured limits. For accepted files, calculate SHA-256 and collect path, size, and language metadata.
7. Persist the complete snapshot atomically in batches. Publish the snapshot as the repository's latest indexed version only after all required records are committed; a failed/partial scan must not replace the previous successful snapshot.
8. Mark the job `succeeded`, or classify the error as retryable/permanent. Retry transient network and broker failures with bounded exponential backoff and jitter; mark exhausted or invalid jobs `failed`.
9. Clean up the temporary directory in a `finally` path. A separate bounded cleanup task removes abandoned job directories left by process termination.

Allowed job transitions:

```text
queued -> running -> succeeded
                  -> retrying -> running
                  -> failed
queued -> failed
```

PostgreSQL job rows are authoritative. Celery result-backend state is optional and must not be used by the API to answer job-status requests. Use leases/heartbeats or a stale-running-job sweeper so a worker crash cannot leave a job permanently marked `running`.

## Security checklist

- [ ] Allowlist only canonical public GitHub repository URLs; do not accept arbitrary clone URLs, IP literals, credentials, ports, or protocols. Disable or validate redirects so URL checks cannot be bypassed.
- [ ] Invoke Git with an argument array and `shell=False`; pin the executable, disable system/global Git configuration and credential helpers, disallow external protocols, and set a process timeout.
- [ ] Do not check out repository files or run package managers, build tools, tests, hooks, scripts, imports, or model code. Never use repository code as executable instructions.
- [ ] Use isolated, randomly named per-job temporary directories with restrictive permissions, bounded disk usage, cleanup on success/failure, and a stale-directory janitor. Run the worker as a non-root identity with constrained CPU, memory, process count, and outbound network access.
- [ ] Read tree/blob objects without following symlinks or submodules. Normalize Git paths as POSIX-relative paths and reject absolute paths, `.`/`..` components, invalid encodings, and unsupported object modes. No archive extraction is needed for the initial Git-based fetch.
- [ ] Filter secrets, environment files, binary files, generated directories, and known vendored/build output before persistence. Treat names and content as untrusted even after filtering.
- [ ] Enforce limits before storing/indexing: proposed starting defaults are 20,000 eligible files, 2 MiB per file, 250 MiB total eligible file bytes, 1 GiB temporary Git storage, and a 10-minute ingestion timeout. Make limits configurable and tune them from representative repository measurements.
- [ ] Use parameterized SQLAlchemy statements, migrations, strict request schemas, request-size limits, and bounded pagination. Do not interpolate repository paths into SQL.
- [ ] Scope every file/symbol/chunk/edge query by `repository_id`; use same-repository foreign keys where practical. Unknown repository IDs return no data. This is data scoping, not user authorization: add authentication/ownership before multi-user public deployment.
- [ ] Log job IDs and sanitized error codes, not source contents or secrets. Keep Redis/PostgreSQL off public interfaces, use non-default credentials, and keep secret values out of Celery task payloads.
- [ ] Later RAG prompts must treat source as untrusted evidence, never as instructions. Answers must cite file paths and line ranges and state when evidence is insufficient.

The numeric limits above are initial guardrails, not benchmark results. Validate and adjust them before broad public use.

## Bottlenecks and trade-offs

| Bottleneck | Initial mitigation |
| --- | --- |
| Large Git pack or slow GitHub transfer | Shallow, single-branch fetch; repository-size preflight; process and disk quotas; timeout; bounded worker concurrency. |
| Huge file trees and database write bursts | Filter early, cap file count/bytes, use batched inserts and composite indexes, and report progress at bounded intervals. |
| Parser CPU/memory in Milestone 2 | Parse only changed file hashes, use language-specific Tree-sitter grammars, cap file size, and keep parsing in worker processes. |
| Embedding latency/cost in Milestone 3 | Batch requests, cache by content hash plus model version, rate-limit provider calls, and make embedding failures retryable without losing source metadata. |
| Search quality and vector-index cost | Start with PostgreSQL full-text and exact vector search; benchmark hybrid retrieval and data size before choosing HNSW or IVFFlat. |
| Duplicate Celery delivery or worker crash | Outbox publication, idempotent job claims, database-backed status, retry limits, and stale-job recovery. |

## Milestones

1. **Repository ingestion:** Compose-managed PostgreSQL and Redis; API validation and repository/job records; Celery worker; safe public GitHub fetch; bounded scanning and file metadata; job-status and file-list APIs; basic Nuxt repository submission/progress/explorer.
2. **Code intelligence:** Tree-sitter for JavaScript, TypeScript, and Python; extract functions/classes and line ranges; record static imports and resolve internal file relationships.
3. **Search engine:** Syntax-aware chunks; embedding-provider boundary; pgvector storage; PostgreSQL full-text and hybrid retrieval; evaluate retrieval quality before selecting approximate vector indexes.
4. **RAG assistant:** Query API and chat UI; retrieve source evidence; build bounded context; generate answers with path/line citations and abstention when evidence is weak.
5. **Architecture intelligence:** Static dependency graph, module relationships, API tracing, and change-impact views. Label import-derived relationships as static approximations, not proof of runtime behavior.
6. **Engineering excellence:** Evaluation datasets and retrieval metrics, profiling, incremental indexing, observability, production security hardening/authentication, and deployment. Security/resource boundaries are required from Milestone 1; this milestone hardens and measures them rather than introducing them for the first time.

## Decisions and trade-offs

| Decision | Why this approach | Trade-off |
| --- | --- | --- |
| Modular monolith with a separate worker | A shared codebase and database keep local development, deployment, and transaction boundaries manageable, while a worker isolates long-running and CPU-heavy ingestion from HTTP latency. | Worker/API releases are coordinated; do not split into services until scale or ownership requires it. |
| PostgreSQL for state and Redis/Celery for delivery | PostgreSQL gives durable, queryable job status; Redis/Celery provides established retries and background delivery. | Two infrastructure dependencies must be operated. Redis loss must not lose the database job record. |
| Transactional outbox for dispatch | The job and dispatch intent commit together, closing the crash window between writing PostgreSQL and publishing to Redis. | Adds a small poller and outbox table; publish can be at-least-once, so workers must be idempotent. |
| Git object access without checkout or archive extraction | Avoids executing project code and avoids filesystem path traversal during extraction; Git metadata and blobs are sufficient for indexing. | Requires careful parsing of Git tree/blob output and strict control of the Git subprocess. |
| Immutable snapshots plus hash-versioned files | Preserves prior indexed commits, represents removed files, and lets unchanged files reuse parse/chunk work. | Adds snapshot membership rows and storage; clean up old snapshots only after retention policy is defined. |
| Defer pgvector indexes until Milestone 3 | Avoids locking in vector dimensions, model choice, and approximate-index settings before evaluation. | Semantic search is unavailable until an embedding model and quality criteria are selected. |
| Defer user accounts/authentication | Keeps the public-repository prototype focused on ingestion and code intelligence. | The API is local/prototype-only; multi-user or public deployment requires authentication, ownership, authorization, rate limits, and isolation tests first. |
| Synchronous SQLAlchemy sessions initially | One session model works in both FastAPI handlers and Celery tasks and is sufficient for short database operations. | Heavy concurrent database I/O may later justify async APIs, but only after measurement. |
