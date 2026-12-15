# RepoLens Database Design

**Status:** Repository submission and Milestone 1 snapshot/file-version schemas are implemented; ingestion and later intelligence schemas remain proposed. Create and evolve it with Alembic migrations; do not call `metadata.create_all()` in production.

## Design goals

- Keep repository and ingestion-job state durable in PostgreSQL; Redis is only the Celery broker.
- Make an indexed commit reproducible, support content-hash-based incremental work, and never expose a partially indexed snapshot as current.
- Scope every indexed artifact to one repository and prevent cross-repository relationships with composite foreign keys where practical.
- Store file metadata in Milestone 1. Add parsed symbols, chunks, dependency edges, and embeddings only in their corresponding milestones.

## Relationship overview

```mermaid
erDiagram
    REPOSITORIES ||--o{ INGESTION_JOBS : has
    REPOSITORIES ||--o{ REPOSITORY_SNAPSHOTS : indexes
    REPOSITORY_SNAPSHOTS ||--o{ SNAPSHOT_FILES : contains
    SOURCE_FILES ||--o{ SNAPSHOT_FILES : versioned_as
    SOURCE_FILES ||--o{ CODE_SYMBOLS : defines
    SOURCE_FILES ||--o{ CODE_CHUNKS : split_into
    REPOSITORY_SNAPSHOTS ||--o{ DEPENDENCY_EDGES : resolves
    SOURCE_FILES ||--o{ DEPENDENCY_EDGES : source
    SOURCE_FILES o|--o{ DEPENDENCY_EDGES : target
    INGESTION_JOBS ||--o{ OUTBOX_EVENTS : dispatches
```

## Entities

### `repositories`

One canonical public GitHub repository.

- `id UUID PRIMARY KEY`
- `canonical_url TEXT NOT NULL UNIQUE` — normalized `https://github.com/{owner}/{repo}` form.
- `owner TEXT NOT NULL`, `name TEXT NOT NULL`, `default_branch TEXT`
- `last_indexed_commit_sha TEXT`, `last_indexed_at TIMESTAMPTZ`
- `created_at`, `updated_at TIMESTAMPTZ NOT NULL`

Do not treat mutable GitHub metadata as source-of-truth for indexed data. Keep the last successfully indexed commit and timestamp here for quick list responses.

### `ingestion_jobs`

Durable lifecycle and retry record for one requested indexing attempt.

- `id UUID PRIMARY KEY`, `repository_id UUID NOT NULL REFERENCES repositories`
- `status TEXT NOT NULL` constrained to `queued`, `running`, `retrying`, `succeeded`, or `failed`
- `idempotency_key TEXT NOT NULL UNIQUE` — globally identifies one request; reuse with a different canonical URL returns `409`
- `attempt_count INTEGER NOT NULL DEFAULT 0`, `max_attempts INTEGER NOT NULL`
- `stage TEXT`, `files_scanned BIGINT NOT NULL DEFAULT 0`, `bytes_scanned BIGINT NOT NULL DEFAULT 0`
- `requested_ref TEXT`, `resolved_commit_sha TEXT`
- `error_code TEXT`, `error_message TEXT` — sanitized and bounded; no raw trace or source content
- `celery_task_id TEXT`, `created_at`, `started_at`, `finished_at`, `updated_at TIMESTAMPTZ`

Add a partial unique index allowing at most one active (`queued`, `running`, `retrying`) job per repository. Treat job status updates as guarded transitions, not arbitrary string assignments.

### `repository_snapshots`

An immutable description of the file tree at one resolved Git commit.

- `id UUID PRIMARY KEY`, `repository_id UUID NOT NULL`
- `commit_sha TEXT NOT NULL`
- `status TEXT NOT NULL` constrained to `building`, `ready`, or `failed`
- `created_at`, `completed_at TIMESTAMPTZ`
- Unique `(repository_id, commit_sha)` so indexing the same commit is idempotent. Also expose `UNIQUE (repository_id, id)` as a composite foreign-key target.

Only a `ready` snapshot can be returned by file-list APIs. A new job for a commit that already has a ready snapshot reuses it and skips scanning. Retries reuse/reset that commit's incomplete snapshot rather than creating duplicate rows. Update the repository's `last_indexed_commit_sha` and `last_indexed_at` in the same transaction that marks the snapshot ready.

### `source_files`

One immutable repository path/content-hash version. Do not persist the full raw file body in Milestone 1.

- `id UUID PRIMARY KEY`, `repository_id UUID NOT NULL`
- `path TEXT NOT NULL` — normalized repository-relative POSIX path
- `content_sha256 CHAR(64) NOT NULL`, `git_blob_oid TEXT`
- `size_bytes BIGINT NOT NULL CHECK (size_bytes >= 0)`, `language TEXT`
- `first_seen_at TIMESTAMPTZ NOT NULL`
- Unique `(repository_id, path, content_sha256)` to reuse unchanged versions across commits. Also expose `UNIQUE (repository_id, id, path)` for snapshot-membership constraints.

### `snapshot_files`

Maps a ready/building snapshot to the exact file versions present in that commit.

- `repository_id UUID NOT NULL`, `snapshot_id UUID NOT NULL`, `source_file_id UUID NOT NULL`
- `path TEXT NOT NULL` — duplicated to support `UNIQUE (snapshot_id, path)` and checked against the referenced `source_files` row by a composite foreign key.
- Primary key `(snapshot_id, source_file_id)`.
- Composite foreign keys `(repository_id, snapshot_id)` and `(repository_id, source_file_id, path)` reference `repository_snapshots` and `source_files`, preventing cross-repository or mismatched-path membership.

This mapping represents deletions and renames without mutating earlier snapshots. During re-indexing, reuse the existing `source_files` version for unchanged `(path, content_sha256)` pairs and skip reparsing/rechunking them.

### `code_symbols` — Milestone 2

- `id UUID PRIMARY KEY`, `repository_id UUID NOT NULL`, `source_file_id UUID NOT NULL`
- `name TEXT NOT NULL`, `qualified_name TEXT`, `kind TEXT NOT NULL` (`function`, `class`, `method`, etc.)
- `start_line INTEGER NOT NULL`, `end_line INTEGER NOT NULL CHECK (end_line >= start_line)`
- `parser_name TEXT NOT NULL`, `parser_version TEXT NOT NULL`
- Index `(repository_id, source_file_id, start_line)`; uniquely identify an extracted symbol within a file version and parser version.

### `code_chunks` — Milestone 3

- `id UUID PRIMARY KEY`, `repository_id UUID NOT NULL`, `source_file_id UUID NOT NULL`
- `chunk_index INTEGER NOT NULL`, `start_line INTEGER NOT NULL`, `end_line INTEGER NOT NULL`
- `content TEXT NOT NULL`, `content_sha256 CHAR(64) NOT NULL`
- `chunk_kind TEXT`, `parser_version TEXT NOT NULL`, `created_at TIMESTAMPTZ NOT NULL`
- Unique `(source_file_id, parser_version, chunk_index)`; index by `(repository_id, source_file_id)`.

Chunk content is the source material needed for retrieval and citation, so exclude secret/environment files before chunking. Do not duplicate embeddings inside the initial `code_chunks` row.

### `dependency_edges` — Milestone 2

- `id UUID PRIMARY KEY`, `repository_id UUID NOT NULL`, `snapshot_id UUID NOT NULL`
- `source_file_id UUID NOT NULL`, `target_file_id UUID NULL`
- `import_specifier TEXT NOT NULL`, `relationship_kind TEXT NOT NULL`
- `line INTEGER`, `resolution TEXT NOT NULL` (`internal`, `external`, `unresolved`)
- Composite foreign keys keep snapshot and source/target files within the same repository.

`target_file_id` is null for external or unresolved imports. The graph is a static approximation derived from imports; it does not prove runtime dependency.

### `outbox_events`

Transactional handoff from API database writes to Redis/Celery.

- `id UUID PRIMARY KEY`, `ingestion_job_id UUID NOT NULL REFERENCES ingestion_jobs`
- `event_type TEXT NOT NULL`, `payload JSONB NOT NULL` — job identifier and event metadata only
- `created_at`, `dispatched_at TIMESTAMPTZ`; `attempt_count INTEGER NOT NULL DEFAULT 0`
- Index undelivered rows by `created_at`.

The API inserts the job and outbox event in one PostgreSQL transaction. A publisher retries undispatched rows; the worker remains idempotent because Celery can deliver a message more than once.

### `embeddings` — Milestone 3

Add after selecting an embedding model and vector dimension. Keep vectors keyed by `code_chunk_id` and model/version so re-embedding can coexist with the previous model during migration. Use `pgvector`; benchmark exact search first and add HNSW/IVFFlat only when measured query volume and corpus size justify the storage/build cost.

## Indexing, isolation, and lifecycle

- Index `repositories.canonical_url`, `ingestion_jobs(repository_id, created_at DESC)`, active jobs, and file listing keys `(repository_id, snapshot_id, path)`.
- Every repository-owned table carries `repository_id`; all API reads require a repository identifier and apply that predicate. Composite foreign keys prevent accidental cross-repository references. Add authorization/ownership checks before serving multiple users; UUIDs alone do not provide authorization.
- Keep successful snapshots immutable. Build new snapshot membership in bounded batches; only publish `ready` after the complete file set is durable. A failed job leaves the previous successful snapshot readable.
- Keep error text sanitized and size-bounded. Do not log or persist raw Git output, file bodies, tokens, or provider secrets.
- Use Alembic to add entities by milestone. `code_symbols`, `code_chunks`, `dependency_edges`, and `embeddings` are not needed to satisfy Milestone 1 and should not be populated with placeholder data.

## Later entities

Add `query_sessions`, `chat_messages`, `users`, and `organizations` only when the corresponding product/auth milestones define their ownership, retention, and authorization rules. Do not create speculative user/org tables in the first migration.
