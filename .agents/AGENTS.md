# IELTS Platform — Agent Instructions

## Project Identity

This is a multi-tenant IELTS educational SaaS platform designed for serious, goal-oriented IELTS preparation and evidence-based performance analysis.

The backend architecture is a modular monolith built with:
- **Python** (3.11+)
- **FastAPI**
- **Pydantic v2**
- **MongoDB**
- **PyMongo Async API** (official `pymongo.asynchronous`)
- **Redis**
- **Celery**

The frontend and backend are separate application layers.

---

## Architectural Principles

1. **Modular Monolith:** Maintain a single deployable modular monolith codebase. Do not introduce microservices or distributed systems without explicit authorization.
2. **Pragmatic Clean Architecture:** Separate concerns cleanly into Presentation, Application, Domain, and Infrastructure layers.
3. **Selective Domain-Driven Design:** Apply DDD bounded contexts where business complexity is high (Examination, Scoring, Analytics); do not over-engineer simple CRUD domains.
4. **Framework Independence:** Keep domain and business logic pure Python. Domain models and services must not import FastAPI, PyMongo, Redis, or HTTP clients.
5. **Explicit Module Boundaries:** Every module must encapsulate its models, use cases, and repositories.
6. **No Circular Dependencies:** Dependencies must flow strictly from outer layers to inner layers (Presentation -> Application -> Domain).
7. **Public Interfaces & Events:** Modules must communicate across boundaries only via public interface contracts or documented domain/integration events.
8. **Data Ownership:** Each module owns its specific MongoDB collections and is the sole authority for writing to them.
9. **No Cross-Module Repository Access:** Never import or execute queries on another module's private repository or collection.
10. **Justified Abstractions:** Do not introduce generic wrappers, abstract base classes, or design patterns without concrete, demonstrable requirements.

---

## Backend Rules

- **Asynchronous I/O:** Use asynchronous I/O (`async`/`await`) for all database queries, cache lookups, and external network calls.
- **PyMongo Async Driver:** Use the official asynchronous PyMongo API (`pymongo.asynchronous.AsyncMongoClient`). **Do not introduce Motor.**
- **Pydantic v2 Validation:** Use Pydantic v2 schemas for request validation, data serialization, and inter-service DTOs. Enforce strict type validation and explicit response schemas.
- **Thin Presentation Layer:** FastAPI route handlers must remain thin controllers (validate input, call an application use case, return output). Zero business workflows inside routes.
- **Application Use Cases:** Encapsulate business workflows into dedicated application use cases / command handlers.
- **Infrastructure Isolation:** Encapsulate all database queries, Redis caching, and external API requests inside the infrastructure layer.
- **Client Lifecycle Reuse:** Initialize and reuse singletons for `AsyncMongoClient`, `Redis`, and `httpx.AsyncClient` through FastAPI's lifespan management.
- **Explicit Dependency Injection:** Wire dependencies explicitly using FastAPI's `Depends()`. Avoid hidden global state or unmanaged singletons.

---

## Database Rules

- **Primary Database:** MongoDB is the authoritative database for the platform.
- **Collection Ownership:** Every collection must belong to exactly one owning module.
- **Query-Driven Indexing:** Indexes must be designed to match actual query and sort access patterns using the ESR (Equality, Sort, Range) rule.
- **Strict Tenant Isolation:** Every query on organization-scoped data must enforce the tenant context (`organization_id`).
- **Resource Ownership Validation:** Verify user permissions and object ownership at the database query level before returning or modifying resources.
- **No Large Binary Storage:** Never store audio files, large images, or raw examination media directly inside MongoDB documents. Store metadata and URLs referencing object storage.
- **Explicit Transaction Boundaries:** Document multi-document ACID transaction requirements explicitly. Ensure transactions are used only where strict atomicity across collections is critical.
- **No Relational Semantics Assumption:** Never assume MongoDB enforces foreign keys, cascades, or relational constraints. Handle referential integrity at the application layer.

---

## Security Rules

- **Zero-Trust Client Inputs:** Never trust client-supplied IDs (e.g. `organization_id`, `student_id`, `role`) without server-side validation against authenticated credentials.
- **Backend Authorization:** Never rely exclusively on frontend UI gates or role labels. Enforce object-level authorization on every API call.
- **Secure Password Hashing:** Hash passwords using Argon2id or bcrypt (work factor >= 12).
- **Hardened Token Lifecycles:** 
  - Access tokens must be short-lived signed JWTs.
  - Refresh tokens must use rotation with hashed tokens stored in the database and delivered in secure, `HttpOnly`, `SameSite=Strict` cookies.
  - Implement immediate session revocation upon detecting token reuse.
- **Zero Secret Exposure:** Never commit secrets, API keys, or connection strings in code or documentation. Never log sensitive fields (passwords, tokens, PII).
- **Input Sanitization:** Treat all external input as untrusted. Sanitize and validate text to prevent injection and XSS.

---

## Examination Rules

- **Authoritative Server Time:** Server clock is the absolute source of truth for exam timers, start times, expiration times, and submission timestamps. Client clocks are strictly untrusted.
- **Submission Idempotency:** Examination submissions must be strictly idempotent. Repeated submission requests from network retries or double-clicks must return the existing graded outcome without corrupting state.
- **Reliable Answer Persistence:** Answer updates during active sessions must be persisted atomically to prevent data loss.
- **Concurrency Protection:** Concurrent answer updates or simultaneous session modifications must not corrupt the attempt state. Use optimistic locking or atomic updates.
- **Exam Session Recovery:** If a student disconnects or refreshes, the exam session must resume with the exact remaining server-calculated time. Recovery must never reset timers.
- **Content Version Immutability:** An active examination attempt must lock to the exact version of the test/questions created at test start. Content edits to tests must not alter active in-flight attempts.
- **Auditable Integrity Logs:** Track examination security telemetry (tab switches, focus loss, phone-lock breach notifications, and anomalous submission speeds) for teacher risk audits.

---

## Development Rules

### Before changing code:
1. **Inspect Existing Implementation:** Read existing files, routes, schemas, and services thoroughly.
2. **Understand Module Boundaries:** Identify which bounded context owns the affected functionality.
3. **Map Dependencies:** Check all inbound and outbound dependencies to avoid breaking contracts.
4. **Review Existing Tests:** Inspect the current test suite for the affected module.
5. **Evaluate Impact:** Clarify and explain any breaking schema or contract changes before proceeding.

### After changing code:
1. **Execute Relevant Tests:** Run unit and integration tests.
2. **Verify Module Boundaries:** Ensure no unauthorized cross-module imports or private repository access were introduced.
3. **Verify Error Handling:** Test negative paths, malformed payloads, and edge cases.
4. **Audit Authorization & Tenant Isolation:** Confirm resource-level ownership and tenant filters are intact.
5. **Update Architectural Docs:** Document any changes to public interfaces or contracts.

---

## Agent Behavior

- **Do not invent existing functionality:** Do not assume a library, endpoint, or feature exists without inspecting the codebase.
- **Do not silently remove existing behavior:** Preserve established features, translation contexts, and validations.
- **Do not rewrite unrelated files:** Confine modifications strictly to the task scope.
- **Do not make large architectural changes without approval:** Consult before introducing structural paradigms.
- **Explain assumptions and unresolved questions:** Clearly state trade-offs, potential risks, and technical decisions.
- **Prefer simple, maintainable implementations:** Favor clean, readable code over clever or needlessly complex patterns.
- **Never claim tests passed unless they were actually executed:** Always execute tests via tools and report genuine results.
