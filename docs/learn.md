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

## Current boundary

This step publishes job IDs to Redis but does not yet register or run a Celery ingestion task. The next backend step must implement the task consumer, claim jobs with guarded state transitions, and verify duplicate delivery behavior.
