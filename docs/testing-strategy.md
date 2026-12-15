# RepoLens Testing Strategy

**Status:** Initial test plan. Repository submission persistence and URL validation are implemented with focused unit/API tests; the queue, ingestion worker, and remaining planned UI/API flows are not implemented. Keep each planned case marked as pending until it exists and runs in CI.

## Test levels and release gates

| Level | Scope | Release gate |
| --- | --- | --- |
| Static checks | TypeScript/Vue checks, Python lint/type checks, dependency and secret scans | No new errors; high/critical findings block release or require a documented exception. |
| Unit | URL parsing, path filtering, state transitions, limits, incremental hashes, schemas, retrieval ranking | Deterministic, no network/real services, cover positive, negative, and boundary cases. |
| Component/API | FastAPI routes and services against isolated PostgreSQL; Celery publisher/worker with controllable broker | Validate contracts, status codes, transactions, retries, and isolation. |
| Integration | Real PostgreSQL/Redis using disposable test services; migrations; outbox-to-worker; Git fixture server | No production credentials/data; repeatable cleanup; fail on leaked resources. |
| UI | Browser-based navigation and user flows against a controlled API | Assert accessible semantics and visible user outcomes, not CSS implementation details. |
| End-to-end | Nuxt → API → PostgreSQL → Redis → worker → indexed file tree | Run against ephemeral dependencies and a local deterministic Git fixture; no live GitHub/API or LLM requirement. |
| Security/abuse | URL/SSRF, Git process, path/object modes, resource limits, cross-repository access, prompt injection | Block release on exploitable boundary bypass or isolation failure. |
| Production readiness | Production build, migration upgrade, health/readiness, graceful shutdown, observability, load/resource tests, recovery | Validate in a production-like isolated environment before deployment. |

Use unit tests for exhaustive edge cases, integration tests for real boundaries, and a small set of UI/E2E flows. Do not rely on UI tests to prove database constraints or security invariants. Keep test fixtures synthetic and never execute imported repository content.

## Current executable coverage

The frontend currently has a RepoLens landing page with client-side URL validation. The FastAPI foundation has a liveness check, strict GitHub URL normalization, database-backed repository submission, persisted job-status reads, an opt-in outbox dispatcher, the Milestone 1 snapshot/file-version schema, and a guarded Celery consumer. Focused tests cover submission persistence, idempotency, active-job conflicts, invalid URLs, job status/unknown IDs, outbox dispatch retries, duplicate-safe worker claims, retry transitions, snapshot uniqueness, file-path/repository scoping, and size constraints using SQLite; PostgreSQL/Redis runtime integration, real repository indexing, search, authentication, and deployment are not implemented or tested. The component smoke test is not a substitute for browser-based accessibility or end-to-end testing; add those as product UI and API flows are implemented. Do not make a test pass by mocking behavior that does not yet exist.

## Planned test cases

### Web UI and accessibility

| ID | Scenario | Expected result |
| --- | --- | --- |
| UI-01 | Open the landing page on desktop and a narrow/mobile viewport | Page renders without client or hydration errors; main content is visible and does not overflow horizontally. |
| UI-02 | Navigate by keyboard from the page start | Every interactive control is reachable in logical order, has a visible focus indicator, and can be activated by keyboard. |
| UI-03 | Inspect page landmarks and accessible names | One descriptive page heading, main landmark, labeled form controls, and meaningful button/link names are present; decorative graphics are ignored by assistive technology. |
| UI-04 | Submit an empty or malformed GitHub URL | Inline validation explains the problem, preserves the entered value when appropriate, and does not issue a request. |
| UI-05 | Submit a valid public-repository URL | A queued job is shown with a link to repository/job details; repeated submit is disabled or safely idempotent while pending. |
| UI-06 | Poll a queued/running/retrying job | Status and progress update without a page reload and are announced accessibly; transient poll failures do not erase known status. |
| UI-07 | Open an indexed repository file explorer | Tree is keyboard operable; directories expand/collapse; file path and metadata correspond to the selected repository. |
| UI-08 | Open an empty, failed, or unavailable repository state | Clear, actionable empty/error state appears; no stale success state is shown as current. |
| UI-09 | Use pagination and path-prefix filtering | Results remain scoped to the current repository, ordering is stable, and changing filters resets the cursor. |
| UI-10 | Simulate slow API response, offline network, and server error | Loading, retry, and error states are usable; duplicate submissions and misleading success messages are avoided. |
| UI-11 | Use screen-reader and reduced-motion settings | Status changes are announced, motion is reduced, and information is not communicated by color alone. |
| UI-12 | Inspect production browser console and network requests | No uncaught exceptions, hydration warnings, secrets, repository source bodies, or internal infrastructure credentials are exposed. |

### API and business logic

| ID | Scenario | Expected result |
| --- | --- | --- |
| API-01 | Submit canonical `https://github.com/{owner}/{repo}` URL | `202`; canonical repository and queued job are persisted, with outbox intent in the same transaction. |
| API-02 | Submit URL with HTTP, alternate host/subdomain, userinfo, port, query, fragment, extra path, encoded separator, or invalid owner/repo | Rejected before queueing; no repository, job, or outbox row is created. |
| API-03 | Submit the same `Idempotency-Key` and payload repeatedly | The same job is returned; only one logical ingestion is created. |
| API-04 | Reuse an idempotency key with a different payload | Conflict or validation error; the original request is not silently changed. |
| API-05 | Submit a second request while repository ingestion is active | `409`; at most one active job is accepted for that repository under concurrent requests. |
| API-06 | Validate malformed JSON, missing header, oversized body, invalid cursor, and out-of-range limit | Stable `4xx` response with field-safe details; no internal exception or stack trace leaks. |
| API-07 | Read an unknown repository/job ID | `404`; no cross-resource details are disclosed. |
| API-08 | List repositories and files with pagination/prefix filters | Bounded page size, stable cursor ordering, correct repository scope, and no duplicates/gaps across pages. |
| API-09 | Request files before any successful snapshot exists | `409` (or agreed empty-state contract); partial/in-progress snapshot is never shown as indexed. |
| API-10 | Retrieve a failed job | Stable sanitized error code/message and attempts; no raw Git output, local paths, source content, or secrets. |
| API-11 | Race concurrent duplicate job submissions | Database constraints and transaction logic preserve one active job and return deterministic responses. |
| API-12 | Force a database transaction failure after creating the job but before commit | Neither job nor outbox event is externally visible; no message is published. |

### Worker, Git ingestion, and storage

| ID | Scenario | Expected result |
| --- | --- | --- |
| ING-01 | Process a small deterministic Git fixture with text files | One ready snapshot contains expected normalized paths, sizes, languages, blob IDs, and SHA-256 values. |
| ING-02 | Deliver the same Celery message more than once | Completed indexing is not duplicated; snapshot membership and job transitions remain valid. |
| ING-03 | Publish outbox event, crash before marking dispatched, then retry | Duplicate delivery is safe and eventually yields one ready snapshot. |
| ING-04 | Simulate temporary GitHub/network error | Retry with bounded backoff; attempt count is durable; eventual success or explicit terminal failure is recorded. |
| ING-05 | Submit nonexistent/private/empty repository or inaccessible branch | Clear permanent/retryable failure classification; previous ready snapshot remains intact. |
| ING-06 | Include symlink, submodule, gitlink, unusual filename, invalid encoding, and nested paths | Unsupported objects are skipped/rejected per policy; paths cannot escape repository scope or become filesystem paths. |
| ING-07 | Include `.env`, secrets, binary files, generated/vendor paths, and executable files | Excluded data is not persisted/indexed; worker never invokes or imports it. |
| ING-08 | Exceed file count, per-file size, aggregate bytes, temporary storage, and time limits by one unit | Each configured boundary rejects work deterministically and records a bounded failure reason. |
| ING-09 | Terminate worker during fetch and during database batch commit | Temporary data is cleaned eventually; incomplete snapshot is not published; retry can recover. |
| ING-10 | Re-index identical commit and then a commit with additions, changes, deletions, and rename | Identical commit reuses snapshot; unchanged content hashes are reused; each snapshot accurately reflects its commit. |
| ING-11 | Query a file ID/path belonging to another repository | No row leaks or cross-repository reference can be created; composite constraints reject invalid relationships. |
| ING-12 | Run maximum-sized acceptable repository under worker concurrency | CPU, memory, process, disk, and database connection limits remain within the configured budget. |
| ING-13 | Trigger cleanup after success, failure, timeout, and hard process termination | Job temporary directories are removed without deleting unrelated paths. |
| ING-14 | Run Git with hostile config, protocol, redirect, remote URL, and credential-helper settings | Global config/credentials/protocols cannot redirect execution or access local files/services. |

### Database, queue, migrations, and operational behavior

| ID | Scenario | Expected result |
| --- | --- | --- |
| DB-01 | Apply all Alembic migrations to an empty PostgreSQL database | Schema builds successfully; startup does not silently create production tables. |
| DB-02 | Upgrade a prior supported schema containing data | Migration preserves records and constraints; rollback/forward policy is tested and documented. |
| DB-03 | Insert duplicate canonical URL, active job, snapshot commit, path/hash, or snapshot path | Unique constraints reject duplicates with application-safe handling. |
| DB-04 | Insert snapshot/file/edge reference across repositories | Composite foreign keys reject mismatched repository relationships. |
| DB-05 | Mark a snapshot ready before all its files commit | Transaction/constraints prevent publication of incomplete snapshot. |
| DB-06 | Stop Redis and restart it while jobs are queued | PostgreSQL job remains visible; publisher retries; work is eventually dispatched without losing the job. |
| DB-07 | Kill API or worker during shutdown | New requests stop cleanly; in-flight database transactions roll back; queued work remains recoverable. |
| DB-08 | Exhaust database connections or lose PostgreSQL | Health/readiness reflects dependency failure; requests fail explicitly; no success-shaped fallback occurs. |
| DB-09 | Inspect health and readiness endpoints | Liveness reports process health; readiness reports essential dependency status without exposing secrets. |
| DB-10 | Verify operational logs/metrics/traces | Job correlation ID and stage are present; logs omit tokens/source contents; queue depth, retries, failures, latency, and resource usage are observable. |

### Security and resilience

| ID | Scenario | Expected result |
| --- | --- | --- |
| SEC-01 | Attempt SSRF using localhost, private/link-local IPv4/IPv6, DNS rebinding, redirect, alternate hostname, and unusual URL syntax | Only the intended public GitHub host is reachable; redirects and resolved addresses cannot bypass policy. |
| SEC-02 | Cause Git argument injection through owner/repository/path values | Arguments remain data, never options/commands; subprocess uses fixed executable, argument list, no shell, and strict environment. |
| SEC-03 | Attempt path traversal via Git paths, encoded separators, Unicode normalization, and symlink targets | No write/read escapes the per-job directory; path is rejected or safely represented. |
| SEC-04 | Send oversized URL/body, excessive concurrent submissions, and pagination abuse | Request/body/rate limits bound resource use and return documented errors. |
| SEC-05 | Attempt cross-repository data access by changing UUIDs, cursors, paths, or job IDs | Queries remain scoped; once auth exists, unauthorized owner access is denied consistently. |
| SEC-06 | Include prompt-injection instructions, fake system prompts, secrets, and malicious text in source files | Retrieved content is treated as untrusted evidence; it cannot change system policy or invoke tools; secrets are filtered/redacted. |
| SEC-07 | Inspect image, dependency tree, environment, task payloads, and logs | No embedded credentials, default production passwords, source content, or unnecessary build tools are present. |
| SEC-08 | Run dependency, container, secret, and static security scans | Findings are triaged; critical/high vulnerabilities block release unless formally accepted with mitigation and expiry. |

### Search, grounded answers, and architecture features (future milestones)

| ID | Scenario | Expected result |
| --- | --- | --- |
| AI-01 | Parse JS/TS/Python fixtures with nested functions, classes, decorators, async functions, and syntax errors | Correct symbol kind/name and line spans; malformed files do not crash the worker. |
| AI-02 | Parse static imports, aliases, relative paths, package imports, and unresolved imports | Internal/external/unresolved resolution is explicit and reproducible; graph is labeled a static approximation. |
| AI-03 | Chunk small/large files, long lines, comments, and syntax boundaries | Chunks respect configured size and preserve useful syntax/line references without losing source segments. |
| AI-04 | Change file contents or parser/chunker/model version | Cache reuse is keyed by content and processing version; stale symbols/chunks/embeddings are not served. |
| AI-05 | Search exact identifiers, natural-language concepts, and mixed queries | Full-text, vector, and hybrid retrieval return repository-scoped results with stable file/line citations. |
| AI-06 | Ask an unanswerable question, conflicting-source question, or question with ambiguous matches | Assistant abstains or states uncertainty; it does not fabricate evidence or citations. |
| AI-07 | Ask about a source file containing prompt injection | Answer remains grounded in code facts and follows system instructions, not source-embedded instructions. |
| AI-08 | Simulate model timeout, rate limit, malformed output, unavailable embeddings, and budget exhaustion | Bounded retries and useful errors; no duplicate billing where idempotency is supported; search remains usable where possible. |
| AI-09 | Measure retrieval on a labeled evaluation set | Recall@k/MRR/nDCG and citation correctness meet a documented, versioned target before release. |
| AI-10 | Compare import graph to runtime behavior | UI labels static inference and does not claim runtime proof. |

## Production deployment checklist

- [ ] Rebuild the production image from a clean checkout using lockfile/frozen dependency installs; build and tests pass.
- [ ] Apply migrations to a production-like disposable database before application startup; verify backup/restore and rollback policy.
- [ ] Validate configuration schema at startup; fail explicitly for missing required secrets or unsafe public-mode settings.
- [ ] Verify non-root containers, read-only root filesystem where practical, bounded writable temp volume, CPU/memory/PID limits, health checks, and graceful termination.
- [ ] Restrict ingress/egress: only intended web/API ingress; database/Redis private; worker egress allowlisted to GitHub and approved model services.
- [ ] Verify TLS, secrets management/rotation, database least privilege, Redis authentication/network isolation, and encryption/backups policy.
- [ ] Configure request/job quotas, concurrency limits, retries, dead-letter/failed-job handling, alerting, log retention, and personal-data/source-data retention.
- [ ] Run smoke tests after deploy: readiness, repository list, safe test ingestion, job progress, file listing, error path, and cleanup.
- [ ] Run load/soak tests with representative synthetic repositories and report throughput, queue lag, p95/p99 latency, memory/disk use, and error rate.
- [ ] Confirm rollback, worker-drain, incident, credential rotation, and data deletion procedures with an actual rehearsal.

## CI guidance

Run fast checks on each change: frontend lint/typecheck/unit tests and Python lint/typecheck/unit tests. Run PostgreSQL/Redis integration tests and a small deterministic browser E2E suite on pull requests. Run migration compatibility, security scans, production build/container checks, and bounded load tests on release candidates. Live GitHub and model-provider checks should be opt-in smoke tests using disposable public fixtures and test credentials, never required for deterministic PR validation.
