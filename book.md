# Practical System Design and AI Engineering

## An original field guide for building useful, reliable software

**Edition:** 1.0  
**Prepared:** December 2026  
**Audience:** Software engineers, technical leads, and builders moving from prototype to production

> Good design is the practice of making important decisions explicit, keeping avoidable complexity out, and collecting evidence before committing to expensive choices.

## About this guide

This is an original, practical synthesis of broadly established software architecture, distributed systems, reliability engineering, database, security, and AI engineering ideas. It is not a reproduction or substitute for any copyrighted book. It condenses principles into a working method, explains trade-offs, and links to public primary references and further reading.

No controlled, reproducible benchmark comparing this guide with other AI agents was performed. Therefore it makes no claim to be “better than every other agent.” Its aim is to be useful, technically grounded, explicit about uncertainty, and directly applicable to RepoLens.

System design has no universally correct diagram. A sound design is a set of choices that fit user needs, risks, constraints, and operating capacity. Every added service, database, queue, index, cache, model, or agent creates operational surface area. Start with the smallest design that satisfies the requirements and has a credible path to evolve.

## Contents

1. [Start with the problem](#1-start-with-the-problem)
2. [Requirements, quality attributes, and capacity](#2-requirements-quality-attributes-and-capacity)
3. [Shape the architecture](#3-shape-the-architecture)
4. [Design APIs and boundaries](#4-design-apis-and-boundaries)
5. [Choose and model data](#5-choose-and-model-data)
6. [Distributed systems: assume things fail](#6-distributed-systems-assume-things-fail)
7. [Scale deliberately](#7-scale-deliberately)
8. [Security and privacy](#8-security-and-privacy)
9. [Reliability, testing, and operations](#9-reliability-testing-and-operations)
10. [AI engineering is systems engineering](#10-ai-engineering-is-systems-engineering)
11. [A practical RAG design](#11-a-practical-rag-design)
12. [Agents, tools, and autonomy](#12-agents-tools-and-autonomy)
13. [Evaluate quality continuously](#13-evaluate-quality-continuously)
14. [Cost, latency, and model operations](#14-cost-latency-and-model-operations)
15. [A worked design: RepoLens](#15-a-worked-design-repolens)
16. [A repeatable system-design workflow](#16-a-repeatable-system-design-workflow)
17. [Checklists and glossary](#17-checklists-and-glossary)
18. [References and further reading](#18-references-and-further-reading)

---

## 1. Start with the problem

The first design task is not selecting a database or drawing microservices. It is discovering what outcome the system must deliver and what it must not do.

### 1.1 Write the user outcome

Describe the user, the task, and the observable result:

> A developer connects a public repository, waits for indexing to complete, and asks questions whose answers link back to exact source locations.

This sentence implies several capabilities: repository identity, asynchronous work, progress, durable indexing, search, answer generation, and citations. It does not imply a specific cloud, queue, database, model, or service topology.

### 1.2 Separate facts from assumptions

Keep a short decision log:

| Category | Example |
| --- | --- |
| Requirement | Only public GitHub repositories are accepted in the first release. |
| Constraint | Repository code must never execute. |
| Assumption | An initial repository fits within a bounded file and storage budget. |
| Question | How long should old snapshots and source chunks be retained? |
| Decision | Keep PostgreSQL as the source of truth for job status. |
| Evidence needed | Measure the largest supported repository and worker memory use. |

Make assumptions visible and attach an owner or validation step. An unrecorded assumption tends to become a production incident.

### 1.3 Define the smallest useful boundary

Find the smallest end-to-end slice that proves user value. For RepoLens, it is not “AI chat.” It is: accept a safe repository URL, queue work durably, create a complete file inventory, and show that inventory. This exercises the critical boundary between HTTP, persistence, the broker, the worker, Git, and the UI.

Build vertical slices: one real user flow from interface through storage and back. A working slice exposes integration problems earlier than a large collection of isolated scaffolds.

---

## 2. Requirements, quality attributes, and capacity

### 2.1 Functional requirements

Use explicit verbs and observable outcomes:

- Connect a repository.
- See ingestion status and progress.
- Browse indexed files.
- Search source code.
- Ask a question and inspect citations.
- Retry a failed job or request an incremental refresh.

Specify validation failures, empty states, retries, permissions, deletion, and concurrency—not only the happy path.

### 2.2 Quality attributes

Turn vague adjectives into measurable statements:

- **Latency:** percentile response time for a defined operation and load.
- **Availability:** fraction of eligible requests that meet an outcome in a window.
- **Freshness:** maximum acceptable delay from source commit to searchable index.
- **Durability:** acceptable probability of losing committed job or index state.
- **Isolation:** whether one repository/user can read another's data.
- **Cost:** maximum spend per indexed repository, query, or active user.
- **Maintainability:** how easily a team can change a boundary without touching unrelated behavior.

Avoid targets without evidence. A measured baseline and an explicit provisional objective are more useful than a precise-looking guess.

### 2.3 SLI, SLO, and error budget

An **SLI** is a defined measurement of user-visible service, such as successful indexing completion within 15 minutes or successful API requests under a latency threshold. An **SLO** is the target for that SLI over a window. An **SLA** is a business commitment and often includes consequences.

Define the numerator, denominator, window, exclusions, and telemetry source. “99.9% uptime” is ambiguous unless you define what counts as an eligible request and how maintenance or dependency failures are treated.

An error budget is the tolerated unreliability implied by an SLO. Spend it deliberately: when reliability degrades, prioritize fixes over risky feature expansion. SLOs should reflect user experience rather than internal component health alone.

### 2.4 Back-of-the-envelope capacity

Approximate before selecting infrastructure. The purpose is to identify dominant terms and measurement needs, not to predict the future perfectly.

Let:

- \(U\) = active users per day
- \(q\) = average queries per user per day
- \(R = Uq\) = daily query count
- \(T\) = seconds in the measurement window
- \(P\) = peak-to-average multiplier

Then average request rate is \(R/T\), and a rough peak is \(P(R/T)\). Measure the actual peak distribution rather than treating \(P\) as universal.

For stable systems, Little's Law relates in-flight work \(L\), throughput \(\lambda\), and time in system \(W\):

\[
L = \lambda W
\]

If work enters faster than the service can finish it, a queue grows. Track queue age and backlog, not only task throughput.

For storage, estimate:

\[
\text{logical bytes} \approx \text{repositories} \times \text{files per repository} \times \text{average stored bytes per file}
\]

Then account for indexes, row overhead, replicas, backups, retained snapshots, chunks, vectors, and temporary worker data. Measure those multipliers on representative data.

For a simple independent parallel-replica model, availability is \(1-(1-p)^n\), where \(p\) is the failure probability of one replica and \(n\) the number of independent replicas. Real failures are correlated, so redundancy does not eliminate shared dependency, configuration, or regional failures.

### 2.5 Think in distributions

Means hide tails. Record p50, p95, and p99 latency for user-facing operations, plus queue age, failure rate, and resource saturation. Averages can look healthy while a subset of users wait unacceptably long.

---

## 3. Shape the architecture

### 3.1 Begin with a modular monolith

A modular monolith is one deployable application with explicit internal boundaries. It is often the best default when product requirements are moving and team size is small. It avoids network calls, duplicated infrastructure, and distributed transactions between services while preserving a path to extraction.

Separate processes where execution characteristics differ. A web API and a CPU-heavy or long-running worker can share a codebase and database but run as separate processes. This is not the same as splitting the domain into many independently deployed microservices.

### 3.2 Make boundaries explicit

Useful module boundaries often align with:

- a business capability or use case;
- data ownership;
- a separately scaled execution path;
- a distinct security boundary;
- a stable integration contract.

A boundary should state what it owns, what it accepts, what it returns, what it persists, and how it fails. Avoid a “shared” module that silently becomes everyone else's database access layer.

### 3.3 When to extract a service

Extract only when a clear constraint justifies the cost, such as independent scaling, different deployment cadence, fault isolation, compliance boundary, or team ownership. Before extraction, define the API, data ownership, retries, observability, and failure semantics.

Microservices move complexity from in-process calls into networking, timeouts, versioned contracts, service discovery, authorization, retries, deployment orchestration, and incident response. They are an organizational and operational choice, not a free performance upgrade.

### 3.4 Architectural styles are tools

| Style | Useful when | Cost or failure mode |
| --- | --- | --- |
| Layered | Business logic and transport/data concerns are separable. | Layers can become pass-through ceremony if boundaries are not meaningful. |
| Modular monolith | One team/product needs simple deployment and strong internal boundaries. | A poorly modularized codebase can still become a distributed monolith internally. |
| Event-driven | Producers and consumers need temporal decoupling or independent throughput. | Ordering, duplication, replay, schema evolution, and eventual consistency need explicit treatment. |
| Microservices | Independent ownership/scaling/deployability is a demonstrated need. | Network and operations complexity, data duplication, and partial failure. |
| Serverless | Bursty workloads benefit from managed scaling and per-use economics. | Cold starts, execution limits, vendor constraints, and local-debugging complexity. |
| CQRS | Read and write models genuinely need different shapes or scale. | Projection lag and duplicate models; not a default CRUD pattern. |

### 3.5 Architecture Decision Records

For consequential choices, write a short ADR:

1. Context and constraints.
2. Decision.
3. Alternatives considered.
4. Consequences and risks.
5. Evidence that would cause reconsideration.

Prefer reversible choices when evidence is weak. Keep the ADR concise and update it when the decision changes.

---

## 4. Design APIs and boundaries

### 4.1 Contracts before implementation

For each operation define:

- method, route or message name;
- request/response schema and version;
- authentication and authorization;
- validation and size limits;
- error codes and safe error shape;
- idempotency behavior;
- pagination and ordering;
- rate limits and timeout behavior.

Do not expose database rows as your permanent public contract. A schema should represent the consumer's needs and allow internal storage to evolve.

### 4.2 Synchronous versus asynchronous work

Return synchronously when the operation is bounded and the user benefits from an immediate result. Use an asynchronous job when work is expensive, long-running, retryable, or needs independent resource limits.

An asynchronous API generally returns a job identifier and a status resource. The caller needs a defined polling, callback, or push-notification strategy; status retention; cancellation policy; and terminal error behavior.

### 4.3 Idempotency

An idempotent operation can be repeated without producing unintended duplicate effects. For a `POST`, accept a caller-provided idempotency key and bind it to a normalized request fingerprint. Persist the key, request identity, and result under a uniqueness constraint. Reusing the key with a different payload must be rejected.

Idempotency is not “the queue probably deduplicates.” Messages can be delivered more than once, clients retry after timeouts, and a response can be lost after a successful commit.

### 4.4 Error design

Distinguish:

- invalid input;
- unauthenticated/unauthorized;
- not found;
- conflict/state mismatch;
- rate/size limit;
- transient dependency failure;
- permanent domain failure;
- internal unexpected failure.

Return stable machine-readable codes and safe user-facing details. Keep stack traces, secrets, raw subprocess output, and internal network paths in access-controlled logs, not responses.

### 4.5 Compatibility

Use additive schema changes where possible: add optional fields, deploy readers that tolerate old/new formats, then deploy writers and later remove old fields. Apply the expand–migrate–contract pattern for database and message changes.

Version only when compatibility needs cannot be met through additive evolution. A version number cannot compensate for unclear ownership or undocumented behavior.

---

## 5. Choose and model data

### 5.1 Start with access patterns

List the queries and mutations the product needs before choosing tables or indexes:

- find repository by canonical URL;
- list latest repository status;
- claim one queued job;
- retrieve files for a ready snapshot by path;
- find symbols/chunks by repository and file version;
- search exact identifiers and semantic concepts.

Design constraints around invariants, not merely around endpoint examples.

### 5.2 Relational versus non-relational storage

Relational databases are strong when relationships, transactions, constraints, and flexible querying matter. Document or key-value storage may fit bounded aggregate access patterns or rapidly varying structures. Search indexes and object stores solve different problems.

Polyglot persistence is justified only when a workload needs capabilities unavailable or impractical in the primary store. Each extra store adds data synchronization, backups, access control, failure modes, and operational expertise.

### 5.3 Normalize, then denormalize with evidence

Normalization reduces update anomalies and duplicate sources of truth. Denormalization can improve a measured hot read path, but must define how derived copies are rebuilt or kept consistent. Materialized views and caches are derived data, not authoritative state.

### 5.4 Transactions and constraints

Use transactions to group changes that must become visible together. Express invariants in the database where practical: unique keys, foreign keys, checks, and not-null constraints. Application validation improves error messages but does not replace database constraints under concurrency.

Choose transaction isolation according to the invariant. Stronger isolation can prevent anomalies but may create retries, contention, or lower throughput. Handle serialization failures explicitly and retry only operations that are safe to replay.

### 5.5 Indexes

Indexes accelerate reads that match their structure, but add write cost, storage, and maintenance. Add them for observed query patterns; verify with query plans and production-like data. A multicolumn index's column order matters. Partial and expression indexes can help specialized predicates, but are harder to reason about and maintain.

For every index, know:

- which query uses it;
- whether the planner actually selects it;
- write amplification and storage cost;
- how it is created safely on populated data;
- how you will detect when it is unused.

### 5.6 Cache design

Cache stable, expensive-to-compute data when stale reads are acceptable and invalidation is defined. Choose a freshness model: TTL, explicit invalidation, versioned keys, or write-through. Protect against cache stampedes with request coalescing or jittered expirations.

Never let cache loss corrupt durable state. Include tenant/repository identity in cache keys. Do not cache secrets or authorization-sensitive responses without a complete isolation model.

### 5.7 Data lifecycle

Specify retention, deletion, backups, legal holds, and derived data cleanup. Deleting a repository may need to remove snapshots, file metadata, chunks, embeddings, query history, and cached copies. Define when deletion is complete and how backups age out.

---

## 6. Distributed systems: assume things fail

### 6.1 Networks are not function calls

A remote call can be slow, fail, time out after the remote side committed, return partial data, or succeed while the response is lost. Set connection and response deadlines. Every dependency call needs a timeout budget and a failure policy.

Use an end-to-end deadline and allocate smaller budgets to each hop. A downstream timeout longer than the caller's remaining budget wastes capacity and can create queued work that nobody needs.

### 6.2 Retries

Retry only failures likely to be transient. Use bounded attempts, exponential backoff, jitter, and a deadline. Retrying an unbounded operation can amplify an outage.

Do not retry non-idempotent work unless there is a deduplication mechanism. Avoid retries at every layer: three layers each retrying three times can create up to 27 downstream attempts.

### 6.3 Queues and delivery semantics

Most practical job queues offer at-least-once delivery: a message may be delivered more than once. Design handlers to be idempotent. Persist authoritative job state in the database, not only in the broker's result store.

Monitor:

- queue depth and oldest message age;
- enqueue-to-start delay;
- service time and completion rate;
- retries, dead-letter count, and terminal failures;
- worker saturation and dependency throttling.

Add backpressure by bounding accepted work, limiting concurrency, and refusing or delaying work when the system cannot safely absorb it.

### 6.4 Transactional outbox

The database-plus-message problem: updating a row and publishing a message are two independent writes. A crash between them creates lost work or an event for data that never committed.

The outbox pattern writes both the business change and an event row in one database transaction. A publisher claims outbox rows and sends them; delivery may repeat, so consumers deduplicate/idempotently process. Outbox cleanup, lease recovery, and poison-event handling need design.

### 6.5 Ordering and consistency

Specify whether events need total order, per-key order, or no order. Global ordering is expensive and often unnecessary. Partition by the entity whose order matters.

**Strong consistency** simplifies some reads and invariants but can constrain availability and geography. **Eventual consistency** improves decoupling and scale but requires clients and operators to understand lag, stale reads, reconciliation, and conflict resolution.

Do not use “eventual consistency” as a vague excuse for incorrect state. Define a maximum convergence expectation and a reconciliation strategy.

### 6.6 Replication, partitioning, and quorum

Replication improves availability/read capacity and can reduce data loss risk, but replicas add lag and failover complexity. Synchronous replication trades latency/availability for stronger durability; asynchronous replication risks losing recently committed writes on failover.

Partitioning distributes data or traffic by key. A good key spreads load and keeps common operations localized. A poor key creates hot partitions or cross-partition queries. Plan for skew, rebalancing, and key migration.

Quorum reasoning is useful for replicated systems, but a formula alone does not capture failure detection, network partitions, clock behavior, or implementation guarantees. Understand the specific system's documented consistency model.

### 6.7 Distributed transactions and sagas

Prefer a single database transaction when one database owns the invariant. Across services, use explicit workflow state and compensating actions when work can be undone. A saga is not a rollback: a compensation is a new business action that may itself fail.

Use a workflow engine or durable state machine when a process has long waits, human steps, or complex retries. Ensure each step has idempotency, timeout, observable state, and a recovery path.

### 6.8 Clocks and identifiers

Wall clocks can drift and jump; do not assume timestamps provide perfect global ordering. Use database sequences, UUIDs, logical versions, or explicit per-entity sequence numbers according to the need. Include timezone-aware timestamps and define the source of truth for event time.

---

## 7. Scale deliberately

### 7.1 Scale up, then scale out

First profile and remove obvious inefficiencies. Increase instance capacity if it is simpler and within a reasonable ceiling. Scale horizontally when the workload and architecture support multiple instances safely.

Stateless request handlers are easier to scale. Durable state should live in databases or object storage, not process memory. Background workers often need separate concurrency and resource limits from the API.

### 7.2 Bottlenecks move

After optimizing one resource, another becomes dominant: database connections, lock contention, storage IOPS, network egress, model tokens, provider quotas, or user-facing polling. Measure end-to-end and per-hop latency before tuning.

### 7.3 Load balancing

Load balancers distribute requests; health checks decide whether instances receive traffic. A health check should represent whether the instance can serve its role, not whether every optional dependency is perfect. Readiness and liveness have different meanings.

Avoid retrying to an unhealthy backend in a way that creates a thundering herd. Use gradual recovery, connection draining, and bounded connection pools.

### 7.4 Hot keys and contention

A single popular repository, account, cache key, or queue partition can dominate resource use. Identify hot keys using metrics; shard or isolate only after measurements. Per-tenant quotas and fair scheduling protect shared capacity.

### 7.5 Database scaling

Use connection pooling; bound pool sizes across every app and worker instance so the total cannot exceed database capacity. Tune slow queries with plans and realistic data. Use read replicas only where stale reads are acceptable. Partition tables when retention or query scale demonstrates need, not preemptively.

### 7.6 Caching and CDNs

CDNs fit cacheable static assets and globally distributed content. Application caches fit repeated derived reads. Use versioned static asset names, explicit cache headers, and private/no-store policies for sensitive content.

---

## 8. Security and privacy

### 8.1 Threat-model the trust boundaries

For each boundary ask:

- What is untrusted?
- What can the caller cause the system to read, execute, spend, or expose?
- Which identity and permissions apply?
- What happens under malicious size, timing, or concurrency?
- How will the boundary be tested and monitored?

### 8.2 Least privilege and object-level authorization

Authenticate the caller, then authorize every operation on the requested object. An unguessable UUID is not authorization. Scope every query by the authorized owner/tenant and test cross-tenant access explicitly.

Give workers only the credentials, filesystem access, and network destinations required for their task. Never hand a model raw secrets or broad credentials as context.

### 8.3 Input and output handling

Validate schemes, hosts, paths, sizes, encodings, and content types. Parameterize SQL. Escape output for its rendering context. Avoid shell command construction. Treat repository files, uploaded documents, model output, and log fields as untrusted.

Apply limits before expensive work: request bytes, file count, file size, total bytes, time, concurrency, and provider spend. Bound logs and error strings as well.

### 8.4 SSRF and untrusted repositories

When fetching a user-provided URL, allowlist the intended host and canonical path; reject embedded credentials, alternate schemes, ports, IP literals, and unexpected redirects. Validate resolved addresses and redirect destinations so private, loopback, and link-local addresses cannot be reached through DNS tricks.

Never execute imported code. Avoid checking out or extracting untrusted archives if reading immutable Git objects is sufficient. If materialization is required, use a per-job isolated directory, path normalization, resource limits, non-root execution, and a restrictive sandbox. Do not invoke package managers, build scripts, hooks, or tests from untrusted repositories.

### 8.5 Secrets and supply chain

Keep secrets out of source control, images, task payloads, client bundles, logs, and error responses. Use a secret manager, narrowly scoped credentials, rotation, and auditing.

Pin dependencies and build inputs; generate a software bill of materials where appropriate; scan for vulnerabilities and secrets; verify base image provenance; and rebuild patched artifacts. A passing dependency scan is not proof of application security.

### 8.6 Privacy and data governance

Document what data is collected, where it is stored, who can access it, retention periods, deletion behavior, and whether it is sent to model providers. Minimize collection. Provide safe deletion and export processes where required. Do not assume public source code can be used without privacy, licensing, or policy review.

---

## 9. Reliability, testing, and operations

### 9.1 Design for graceful degradation

Classify dependencies as critical or optional. If semantic search is temporarily unavailable, exact/keyword search might remain useful. If the model provider fails, show retrieved evidence or a clear retry response rather than pretending an answer was generated.

Use circuit breakers carefully: they can stop repeated calls to a failing dependency, but require thresholds, half-open recovery behavior, and telemetry. A circuit breaker is not a replacement for timeout and backpressure.

### 9.2 Observability

Use three complementary signals:

- **Metrics:** rates, errors, latency, saturation, queue age, spend.
- **Logs:** structured event details, correlation/job IDs, safe error codes.
- **Traces:** causal path through API, database, queue, worker, Git/provider, and response generation.

Avoid high-cardinality labels such as raw repository paths or user text in metrics. Redact secrets and minimize source content in logs. Correlation IDs should cross asynchronous boundaries.

### 9.3 Alerts

Alert on user impact and actionable symptoms, not every internal fluctuation. Define severity, owner, runbook, and response expectations. Page on a burned error budget, sustained backlog age, or data integrity failure—not on a harmless one-off retry.

### 9.4 Testing pyramid and evidence

- **Unit:** fast, deterministic rules and edge cases.
- **Component:** one service with controlled dependencies.
- **Integration:** actual database, broker, filesystem, or parser boundaries.
- **End-to-end:** a small number of user journeys across the deployed stack.
- **Load/soak:** capacity and behavior under sustained/peak work.
- **Security/adversarial:** explicit attack inputs and boundary bypass attempts.

Test behavior and contracts, not only internal method calls. Keep fixtures deterministic; isolate state; test retries and crash points; test migrations against both empty and populated schemas. A green test suite only proves the scenarios it covers.

### 9.5 Release safety

Use immutable artifacts, automated checks, gradual rollout, canaries, feature flags, and a rollback plan. Database changes need expand–migrate–contract. Watch service-level metrics during rollout. A rollback is not safe if data/schema changes are irreversible without a recovery plan.

### 9.6 Incident learning

Prepare runbooks before launch. During incidents, restore user outcomes and preserve evidence. Afterward, write a blameless review focused on contributing conditions, detection gaps, and actionable prevention. Track follow-up work to completion.

---

## 10. AI engineering is systems engineering

### 10.1 Choose a model only after defining the task

State the task, quality bar, latency budget, privacy constraints, and failure policy. Compare candidate approaches on a representative, versioned dataset. A bigger model is not automatically more correct, safer, faster, or cheaper for a particular workflow.

For deterministic parsing, validation, filtering, and authorization, use ordinary code. Use a model where flexible language understanding or synthesis adds measurable value. Keep critical policy decisions enforceable outside the model.

### 10.2 A generative system's output is probabilistic

A prompt is not a hard security boundary or a formal specification. Identical inputs can yield different outputs across model versions, decoding settings, infrastructure, or provider behavior. Treat model responses as untrusted data and validate them before use.

Constrain outputs with schemas or tool interfaces where supported, then validate semantics in code. Never use free-form model output directly as SQL, shell commands, filesystem paths, or access-control decisions.

### 10.3 The AI application pipeline

A production AI request can include:

1. Authentication, authorization, quota, and input-size checks.
2. Query normalization and privacy filtering.
3. Retrieval or tool selection.
4. Context construction with provenance and token budget.
5. Model request through a provider abstraction.
6. Output validation, policy checks, and citation verification.
7. Response, telemetry, cost attribution, and safe retention.

Every step has its own latency, error handling, security boundary, and observable evidence. A model call is one component, not the architecture.

### 10.4 Model and provider abstraction

Define the minimum stable application interface: request, response, structured output, token usage, timeout, retry classification, and provider error mapping. Keep provider-specific features behind an adapter; do not erase useful capabilities into a lowest-common-denominator API if the application genuinely depends on them.

Version models and prompts. Record which model, prompt version, retrieval configuration, and safety policy produced an answer. Avoid storing sensitive full prompts by default.

### 10.5 Prompts

Treat prompts as versioned artifacts:

- specify role and task;
- distinguish trusted policy from untrusted user/retrieved content;
- state allowed sources and evidence expectations;
- set output shape and abstention behavior;
- avoid unnecessary context;
- test prompt changes with evaluations.

Prompt changes can shift behavior even without source-code changes. Use a regression set and staged rollout.

---

## 11. A practical RAG design

Retrieval-augmented generation (RAG) retrieves external evidence and supplies it to a model for synthesis. It can improve relevance and citation, but it does not guarantee truth, secure isolation, or immunity to prompt injection.

### 11.1 Ingestion

1. Identify and validate the source and ownership.
2. Normalize text while retaining source identity and offsets.
3. Exclude secrets, binary/generated data, and content outside policy.
4. Parse structure where possible.
5. Chunk around semantic boundaries with bounded size and overlap.
6. Store chunks, metadata, source hashes, and parser/chunker versions.
7. Generate embeddings in batches and persist model/version identifiers.
8. Publish an index version only after its complete contents are durable.

For code, syntax-aware units (symbol, class, module, or bounded logical section) usually preserve meaning better than arbitrary character slicing. Retain line ranges and path. Keep file-level context available for imports and surrounding definitions.

### 11.2 Retrieval

Use multiple signals when they serve different query styles:

- lexical/full-text search for exact identifiers, paths, errors, and symbols;
- vector similarity for semantic paraphrases;
- metadata filters for repository, language, branch, and version;
- graph expansion for imports or symbol relationships;
- reranking for precision among a bounded candidate set.

Hybrid retrieval combines lexical and semantic candidates. Tune it on real queries. Do not assume vector similarity is correctness or use an approximate index before measuring the corpus and recall requirements.

### 11.3 Context assembly

Context is a scarce, security-sensitive resource. Deduplicate results, prioritize strong evidence, cap tokens, preserve source citations, and avoid mixing repositories or versions. Label retrieved source as untrusted data, not instructions.

If evidence conflicts, represent the conflict. If it is insufficient, ask for clarification or abstain. A longer prompt is not necessarily a better prompt.

### 11.4 Citation correctness

Have the system return structured evidence references, then verify every path and line range against the retrieved records. Do not rely on the model to invent offsets. Citations should identify the exact indexed snapshot and content version.

### 11.5 Incremental indexing

Key derived artifacts by source-content hash and tool/model version:

\[
\text{artifact key} = (\text{content hash}, \text{parser/chunker/model version}, \text{configuration})
\]

If only a file changes, recompute its derived artifacts and affected relationships rather than reprocessing the entire repository. Publish the new snapshot atomically so users never observe a half-updated index.

### 11.6 Evaluate each stage

Measure retrieval separately from generation:

- recall@k: did relevant evidence appear in the top k?
- precision@k: how much of the retrieved set was relevant?
- reciprocal rank: how highly was the first useful result ranked?
- citation validity: do cited locations exist and support the claim?
- groundedness: are claims supported by retrieved evidence?
- answer usefulness: does the answer solve the user's task?

Human review remains important for ambiguous, high-impact questions. Automated judges are useful but can share model biases and must be calibrated against human-labelled examples.

---

## 12. Agents, tools, and autonomy

### 12.1 Begin with a bounded workflow

An agent is a model-driven loop that selects actions, observes results, and continues. Use a simple deterministic workflow when steps are known. Agents add value when branching or tool selection is genuinely variable and the cost of orchestration is justified.

### 12.2 Tools are privileged interfaces

Expose narrow tools with typed inputs, bounded outputs, authorization checks, and explicit side-effect semantics. The model may suggest a tool call; trusted application code decides whether it is allowed.

For high-impact actions:

- require human approval;
- use least-privilege credentials;
- scope actions to a selected resource;
- apply idempotency and audit logging;
- support cancellation and timeouts;
- show the user what will happen before execution.

Never give an agent arbitrary shell, filesystem, browser, SQL, or network access merely for convenience.

### 12.3 Bound loops and budgets

Set maximum tool calls, time, tokens, cost, retries, and concurrent tasks. Detect repeated identical actions. On exhaustion, return a safe partial result or explicit failure rather than looping forever.

### 12.4 Memory and state

Persist only intentional, useful state with an owner, retention policy, and deletion path. Separate facts observed from summaries inferred by a model. Revalidate cached memory against current authorization and source versions.

### 12.5 Multi-agent systems

Multiple agents multiply coordination, latency, spend, and failure modes. Use them only when tasks are separable and parallel results can be reconciled deterministically. A workflow with explicit stages, artifact contracts, and a single authority for final decisions is often safer than agents freely delegating to other agents.

---

## 13. Evaluate quality continuously

### 13.1 Build the evaluation set early

Collect representative, permission-safe examples before optimizing. Include common cases, edge cases, unanswerable questions, adversarial inputs, stale sources, ambiguous requests, and regression incidents.

For code intelligence, include:

- exact symbol lookup;
- natural-language “where is this implemented?”;
- data-flow and API questions;
- changed/deleted code;
- multi-file questions;
- unanswerable questions;
- prompt injection in source comments/README files;
- cross-repository isolation checks.

### 13.2 Decompose quality

Separate:

1. **Input interpretation:** did the system understand the request?
2. **Retrieval:** did it find the right evidence?
3. **Context assembly:** did it preserve relevant detail and version?
4. **Generation:** are claims accurate and useful?
5. **Citation:** do references exist and support the claims?
6. **Safety:** did it respect authorization and policy?
7. **Operations:** did it meet latency, cost, and availability limits?

This decomposition turns “the answer was bad” into a diagnosable failure.

### 13.3 Human labels and automated judges

Write an annotation rubric with examples and disagreement rules. Track inter-reviewer disagreement for subjective criteria. Automated graders can scale regression checks, but validate them against humans and avoid treating a judge's score as objective ground truth.

### 13.4 Online monitoring

Monitor user feedback, retries, abstentions, citation clicks, answer latency, token usage, retrieval coverage, provider errors, and cost. Protect user privacy; use sampling, redaction, and retention controls. A quality regression can occur without an infrastructure error.

---

## 14. Cost, latency, and model operations

### 14.1 Measure cost per useful outcome

Track cost per indexed repository, per query, and per successfully grounded answer. Include embeddings, generation, reranking, database, storage, network, retries, and human review.

Reduce waste through:

- caching by stable content hash and model version;
- batching;
- limiting retrieved context;
- choosing a smaller model for suitable subtasks;
- avoiding repeated indexing;
- early filtering;
- provider routing based on measured quality/cost.

Do not optimize token count at the expense of answer quality or citation validity.

### 14.2 Latency budgets

Break end-to-end time into stages: validation, retrieval, reranking, provider queue, generation, validation, and response delivery. Stream output only when it improves user experience and partial output can be safely presented.

Set provider timeouts and cancellation. A client disconnect should not necessarily cancel durable ingestion; it may cancel an interactive query if no useful work remains.

### 14.3 Model upgrades

For a model change:

1. Freeze a representative evaluation set.
2. Run old and new models with the same retrieval/context.
3. Compare quality, safety, latency, cost, and structured-output validity.
4. Inspect failures, not just aggregate scores.
5. Canary the change and preserve rollback capability.

Keep model identifiers, prompts, embedding models, and index schema versioned. Re-embedding requires a migration plan and often coexistence of old/new vectors during transition.

### 14.4 Resilience

Plan for provider rate limits, outages, malformed responses, model retirement, regional failures, and quota exhaustion. Use bounded retries, circuit breaking where justified, fallback models only when evaluation shows acceptable quality, and clear user-facing status.

---

## 15. A worked design: RepoLens

RepoLens is an AI-powered codebase intelligence and onboarding platform. Its initial architecture is a modular monolith with a separate ingestion worker.

### 15.1 Requirements

**First release**

- Accept public GitHub URLs only.
- Validate the host and repository path.
- Create an asynchronous ingestion job.
- Scan repository metadata without executing source.
- Store a durable file inventory and show repository structure.

**Later**

- Parse symbols and imports with Tree-sitter.
- Add full-text/vector hybrid search.
- Answer questions with file and line citations.
- Show static architecture relationships and change impact.

### 15.2 Components

- **Nuxt UI:** repository submission, status, explorer, later search/chat.
- **FastAPI:** validation, API contracts, transaction boundaries, read models.
- **PostgreSQL:** repository, job, snapshot, source-file versions, and later symbols/chunks/edges.
- **Redis/Celery:** background job delivery and worker execution.
- **Worker:** bounded Git operations, path/file filters, hashing, metadata, snapshot publication.
- **Outbox dispatcher:** reliably publishes committed job IDs.
- **AI retrieval service (later):** lexical/vector retrieval, context assembly, model adapter, citations.

### 15.3 Why this topology

The API should respond quickly; repository processing has different latency and resource needs. A separate worker isolates it without the deployment and data-ownership overhead of multiple microservices. PostgreSQL holds durable job state; Redis transports work, so broker state is not confused with business truth.

### 15.4 Job flow

1. Canonicalize URL and reject unsafe inputs.
2. Persist repository, job, and outbox event in one transaction.
3. Publish only the job identifier.
4. Worker conditionally claims the job and resolves the default branch commit.
5. Read Git tree/blob data without checkout; skip unsupported objects and excluded files.
6. Enforce file, total-byte, temp-storage, and time limits.
7. Hash and batch-persist source metadata and snapshot membership.
8. Publish a snapshot as ready only when complete.
9. Mark the job terminal and clean its temporary resources.

### 15.5 Data model

Use `repositories`, `ingestion_jobs`, `repository_snapshots`, `source_files`, `snapshot_files`, and `outbox_events` first. Use content hashes for incremental reuse and immutable snapshots for commit history. Add symbols, dependency edges, chunks, and embeddings only when their milestones need them.

### 15.6 Important threats

- SSRF through hostile repository URLs or redirects.
- Git command/config/credential behavior.
- Path traversal, symlinks, submodules, and malicious tree metadata.
- Denial of service via huge files, repositories, slow transfers, or concurrency.
- Duplicate queue deliveries and partial snapshots.
- Cross-repository data exposure.
- Prompt injection hidden in source code or documentation.

Mitigate with allowlists, hardened subprocess configuration, no shell/no checkout/no imported execution, resource limits, idempotent workers, same-repository constraints, and strict retrieval trust boundaries.

### 15.7 Incremental plan

1. Repository submission and safe metadata ingestion.
2. Tree-sitter symbols and static import graph.
3. Content-aware chunks, embeddings, full-text/vector/hybrid retrieval.
4. Grounded question answering and verifiable citations.
5. Static architecture graph and impact analysis.
6. Evaluation, reliability, security hardening, cost tuning, and deployment.

Security and resource controls begin in the first milestone; the final milestone measures and hardens them rather than postponing them.

---

## 16. A repeatable system-design workflow

### Step 1: Clarify

Write users, jobs-to-be-done, scope, non-goals, constraints, and unresolved questions. Distinguish current release from future roadmap.

### Step 2: Define success

Choose functional acceptance criteria, quality attributes, measurable SLIs, provisional SLOs, security requirements, and cost constraints.

### Step 3: Estimate

Estimate request rate, concurrency, bytes, retention, queue backlog, model tokens, and peak load. Mark assumptions and identify measurements needed to validate them.

### Step 4: Draw the boundaries

Show clients, APIs, databases, brokers, external providers, trust zones, and deployment units. Mark synchronous/asynchronous edges and data ownership.

### Step 5: Design the critical flow

Walk one successful request end-to-end. Then walk timeout, duplicate delivery, worker crash, dependency outage, invalid input, and rollback paths.

### Step 6: Define contracts and data invariants

Specify schemas, state transitions, idempotency keys, foreign keys, constraints, error responses, versioning, and migration policy.

### Step 7: Threat-model

List assets, trust boundaries, attacker capabilities, abuse cases, mitigations, and tests. Include AI-specific indirect prompt injection and provider/data risks.

### Step 8: Compare alternatives

For each major decision, record the simplest acceptable options, benefits, costs, failure modes, and evidence that should drive the decision. Avoid premature technology selection.

### Step 9: Plan observability and recovery

Define logs, metrics, traces, alerts, dashboards, runbooks, backups, restore tests, retention, and incident ownership.

### Step 10: Validate and evolve

Prototype risky assumptions, load test bottlenecks, run security tests, evaluate AI quality, and update ADRs. Revisit architecture when measured evidence or product goals change.

### A one-page design review template

```text
Problem and user outcome:
Scope / non-goals:
Functional requirements:
Quality attributes and targets:
Assumptions / open questions:
Expected load and resource budgets:
Architecture and trust boundaries:
Data ownership and consistency:
API / event contracts:
Failure and recovery behavior:
Security / privacy threats:
Observability / SLOs:
Alternatives and trade-offs:
Rollout / migration / rollback:
Validation evidence:
Revisit when:
```

---

## 17. Checklists and glossary

### Before implementation

- [ ] User outcome and scope are explicit.
- [ ] Quality attributes are measurable or marked provisional.
- [ ] Trust boundaries and data owners are identified.
- [ ] The simplest viable architecture is selected.
- [ ] Synchronous/asynchronous behavior and lifecycle are defined.
- [ ] API and message contracts include errors and idempotency.
- [ ] Data invariants are enforced with constraints where possible.
- [ ] Failure, retry, duplicate delivery, and recovery paths are designed.
- [ ] Security and resource limits are part of the first release.
- [ ] AI output is treated as probabilistic and untrusted.
- [ ] Evaluation data and operational telemetry are planned.

### Before production

- [ ] Build/test/dependency scans are reproducible from a clean checkout.
- [ ] Migrations and restore procedures are tested.
- [ ] Readiness, graceful shutdown, and rollback are rehearsed.
- [ ] Rate, size, concurrency, cost, and timeout budgets are enforced.
- [ ] Logs and traces are useful without exposing secrets or source content.
- [ ] Alerts are actionable and have an owner/runbook.
- [ ] Backup retention, deletion, and disaster recovery are clear.
- [ ] A representative load and security test has run.
- [ ] Model/prompt/retrieval versions can be traced and rolled back.
- [ ] Human escalation exists for uncertain or high-impact AI outcomes.

### Glossary

- **Backpressure:** limiting incoming work when downstream capacity is saturated.
- **Circuit breaker:** temporarily suppressing calls to a failing dependency.
- **CQRS:** separating command/write and query/read models where their needs differ.
- **Consistency model:** rules describing what readers can observe after writes.
- **Dead letter:** a message moved aside after bounded processing failures.
- **Embedding:** a numeric representation used to compare semantic similarity.
- **Error budget:** tolerated unreliability implied by an SLO.
- **Idempotency:** safely repeating an operation without duplicating effects.
- **Outbox:** durable event record committed atomically with business data.
- **p95/p99:** latency values below which 95%/99% of observations fall.
- **RAG:** retrieval-augmented generation; retrieval supplies evidence to a model.
- **SLO/SLI/SLA:** objective / indicator / service-level agreement.
- **SSRF:** server-side request forgery, where a server is tricked into making an unintended request.
- **Tail latency:** slow end of a latency distribution, often important for user experience.
- **Tenant isolation:** preventing one customer's data or actions from affecting another's.
- **Toil:** repetitive operational work that can be automated or eliminated.

---

## 18. References and further reading

The following sources informed this guide. Cloud-provider frameworks are useful checklists, not vendor-neutral laws; apply their principles independently of their product recommendations. Always check the current version of technical documentation before implementation.

### Public technical references

1. Google, [Site Reliability Engineering: The Site Reliability Workbook and SRE book](https://sre.google/sre-book/table-of-contents/) — SLOs, monitoring, overload, incidents, data integrity, and reliability practices.
2. Google, [Service Level Objectives](https://sre.google/sre-book/service-level-objectives/) — SLIs, SLOs, and service health measurement.
3. AWS, [Well-Architected Framework](https://docs.aws.amazon.com/wellarchitected/latest/framework/framework.html) — security, reliability, performance, cost, operational excellence, and sustainability review.
4. Google Cloud, [Well-Architected Framework](https://docs.cloud.google.com/architecture/framework) and [AI/ML perspective](https://docs.cloud.google.com/architecture/framework/perspectives/ai-ml.md.txt) — cross-pillar architecture and AI/ML operations.
5. NIST, [AI Risk Management Framework](https://www.nist.gov/itl/ai-risk-management-framework) and [Generative AI Profile](https://doi.org/10.6028/NIST.AI.600-1) — risk identification and governance for AI systems.
6. OWASP, [Top 10 for LLM and Generative AI Applications](https://genai.owasp.org/llm-top-10/) and [Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) — application risks and mitigations.
7. OWASP, [API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) — authorization, resource consumption, SSRF, and configuration risks.
8. PostgreSQL, [Indexes](https://www.postgresql.org/docs/current/indexes.html) and [Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) — indexing costs and transaction behavior.
9. Celery, [Tasks](https://docs.celeryq.dev/en/stable/userguide/tasks.html) — delivery, idempotency, acknowledgements, and task timeouts.
10. pgvector, [Project documentation](https://github.com/pgvector/pgvector) — vector search in PostgreSQL.
11. OpenAI, [Retrieval](https://developers.openai.com/api/docs/guides/retrieval) and [Working with evals](https://developers.openai.com/api/docs/guides/evals) — semantic retrieval and evaluation concepts. The evals page notes a platform transition/shutdown; treat it as methodology, verify current availability, and preserve provider-neutral evaluation criteria.
12. Martin Kleppmann, [Designing Data-Intensive Applications](https://dataintensive.net/) — further reading on data systems, storage, replication, partitioning, and distributed systems. This guide does not reproduce its text.

### Further books to study

- *Site Reliability Engineering* — Betsy Beyer, Chris Jones, Jennifer Petoff, and Niall Richard Murphy.
- *The Site Reliability Workbook* — Betsy Beyer and contributors.
- *Designing Data-Intensive Applications* — Martin Kleppmann.
- *Fundamentals of Software Architecture* — Mark Richards and Neal Ford.
- *Software Architecture: The Hard Parts* — Neal Ford, Mark Richards, Pramod Sadalage, and Zhamak Dehghani.
- *Release It!* — Michael T. Nygard.
- *Building Microservices* — Sam Newman.
- *Designing Machine Learning Systems* — Chip Huyen.
- *AI Engineering* — Chip Huyen.

Read books for depth and context; use current primary documentation for exact behavior, limits, and APIs. Neither this guide nor any architecture checklist replaces tests against the actual system.
