# Backend Learnings

## Outbox dispatch

- Repository submission stores the repository, queued job, and outbox event in one PostgreSQL transaction. If the API crashes before publishing, the event remains available for a later poll.
- The dispatcher reads pending rows in creation order and uses `FOR UPDATE SKIP LOCKED` so multiple API instances can claim different events without blocking each other.
- Publishing is at-least-once, not exactly-once. A broker publish can succeed just before the database transaction fails, so a worker must make job processing idempotent.
- Redis transports task messages; PostgreSQL remains authoritative for jobs and outbox state. Keep task payloads limited to the job ID.
- A broker failure leaves the event pending, increments its attempt count, and is logged. The next poll retries it.

## Why PostgreSQL here

PostgreSQL is the chosen database for this backend, not an optional optimization:

**Advantages**

- Durable transactions keep the job and its dispatch intent atomic.
- Row-level locks with `SKIP LOCKED` support concurrent outbox dispatchers across API instances.
- Partial indexes efficiently find only undispatched events.
- PostgreSQL is already the planned source of truth for job state and later repository snapshots.

**Trade-offs**

- Local development and tests need a database service, increasing setup and operational work compared with SQLite.
- Holding a row lock while publishing to Redis keeps dispatcher logic simple but makes the transaction duration depend on broker latency; keep batches bounded and broker timeouts short.
- A database commit failure after a successful publish can produce duplicate messages. Consumers still need guarded state transitions and idempotent processing.
- Redis remains a separate service to operate; PostgreSQL transactions cannot make external broker delivery exactly-once.

SQLite remains useful for fast unit tests, but it does not exercise PostgreSQL row-locking behavior. Validate concurrent dispatch against PostgreSQL before relying on multi-instance operation.

## Snapshot and file-version schema

- `repository_snapshots` identifies one immutable file tree per repository commit. A unique repository/commit constraint makes the same commit reusable.
- `source_files` stores metadata for a path/content-hash version, not raw source bodies. Unchanged versions can be reused by later snapshots.
- `snapshot_files` records membership for each snapshot. Its composite foreign keys enforce that the snapshot, source-file version, repository, and copied path agree.
- The schema protects membership and uniqueness, but application code must still build all membership rows transactionally before changing a snapshot to `ready`.

## Current boundary

The Celery task consumer now claims queued or retrying jobs with a conditional state transition, increments the durable attempt count, and ignores terminal or already-running deliveries. Success, retryable failure, permanent failure, and unexpected failure update PostgreSQL directly. The worker processor is still a boundary to implement: it must fetch and scan repositories before snapshot persistence is added.
