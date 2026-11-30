# Architecture Rules

Apply these persistent rules to all backend modifications and code generation across the platform.

---

## 1. Modular Monolith Architecture
1. The backend application is a single deployable modular monolith.
2. Business capabilities are partitioned into distinct, decoupled domain modules:
   - `identity_access`: Authentication, user accounts, organizations, permissions.
   - `examination`: Listening, Reading, and Writing test delivery, session timers, and answer capture.
   - `ai_evaluation`: OpenRouter LLM writing assessment, criterion scoring, diagnostic reporting.
   - `classroom`: Cohorts, student rosters, homework assignments, teacher messaging.
   - `analytics`: Study activity tracking, heatmaps, band curves, subskill diagnostic aggregation.
   - `super_admin`: Content ingestion, multimodal OCR extraction, platform administration.
3. Microservices, distributed databases, or polyglot persistence must not be introduced without formal architectural review and approval.

---

## 2. Dependency Direction & Layering
Strict Clean Architecture layering must be maintained within each module:

$$\text{Presentation (API / Routers)} \longrightarrow \text{Application (Use Cases / DTOs)} \longrightarrow \text{Domain (Entities / Rules)}$$

$$\text{Infrastructure (Repositories / External Clients)} \longrightarrow \text{Application / Domain Interfaces}$$

### Layer Specifications:
- **Presentation Layer:**
  - Contains FastAPI routers, request models, and response status codes.
  - Zero business logic; orchestrates input parsing and delegates to application use cases.
- **Application Layer:**
  - Encapsulates discrete use cases, commands, and queries (e.g., `SubmitReadingAttemptUseCase`).
  - Defines repository interfaces and inter-module contracts.
  - Controls transaction boundaries and coordinates cross-domain events.
- **Domain Layer:**
  - Pure Python. Represents business entities, value objects, domain rules, and scoring logic.
  - **Strict Prohibition:** Domain code must never import `fastapi`, `pymongo`, `motor`, `redis`, `httpx`, or third-party SDKs.
- **Infrastructure Layer:**
  - Implements repository interfaces using the official PyMongo Async API.
  - Manages database sessions, Redis cache adapters, and external HTTP clients (OpenRouter, Resend).

---

## 3. Data Ownership & Cross-Module Boundaries
1. **Single Module Ownership:** Every MongoDB collection is owned by exactly one module.
2. **Controlled Writes:** Only the owning module's repositories may write to or modify its collections.
3. **No Direct Model Access:** Modules must not query another module's internal repositories or private collections directly.
4. **Permitted Cross-Module Communication:**
   - **Public Interfaces / Service Contracts:** Calling explicit service methods exported in the target module's public contract.
   - **Domain & Integration Events:** Publishing lightweight domain events consumed asynchronously via Celery or in-process event dispatchers.
5. **No Shared Utility Dumping Grounds:** Common business rules must not be hidden in generic `utils/` or `helpers/` folders. Utility directories may contain only pure, domain-agnostic technical helpers (e.g. date formatting, string normalization).

---

## 4. Verification & Review Protocol
Before creating a new module or moving code between modules:
- Verify that the module represents an independent, cohesive business capability.
- Check that all inbound and outbound dependencies respect the dependency direction.
- Confirm that no circular dependencies (`Module A -> Module B -> Module A`) are created.
- Ensure that architectural violations are identified and reported rather than silently tolerated.
