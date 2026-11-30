---
name: modular-monolith
description: Use when designing modules, changing module boundaries, introducing cross-module dependencies, reviewing architecture, or refactoring the IELTS platform's modular monolith.
---

# Modular Monolith Architecture

This skill defines the architectural principles, domain boundaries, dependency rules, and review protocols for the IELTS educational platform.

---

## 1. Core Principle
The application is **one deployable backend with independently organized business modules**.
- Avoid microservices overhead (distributed network failures, eventual consistency lag, independent deployment pipelines).
- Maintain rigorous module decoupling as if each module could later be extracted if necessary.

---

## 2. Dependency Direction
Strict Clean Architecture dependency flow must be preserved:

$$\text{Presentation Layer} \longrightarrow \text{Application Layer} \longrightarrow \text{Domain Layer}$$

$$\text{Infrastructure Layer} \longrightarrow \text{Application / Domain Interfaces}$$

### Invariants:
- The **Domain Layer** represents pure business rules and must **never** import:
  - FastAPI or HTTP libraries.
  - MongoDB, PyMongo, or Motor.
  - Redis or Celery.
  - External AI providers (OpenRouter) or HTTP clients (`httpx`).
- The **Application Layer** defines interfaces (ports) that the **Infrastructure Layer** implements (adapters).

---

## 3. Module Ownership
Every business module owns:
1. **Its Business Rules:** Domain logic, band score formulas, and lifecycle validations.
2. **Its Application Use Cases:** Orchestration of tasks, transactions, and state transitions.
3. **Its Database Collections:** Full, exclusive write authority over its specific MongoDB collections.
4. **Its Internal Repositories:** Private data-access logic and queries.
5. **Its Public Contracts:** Typed DTOs, interface specifications, and published integration events.

---

## 4. Cross-Module Communication

### ✅ Allowed:
- **Explicit Public Interfaces:** Calling exported service functions defined in the module's public contract.
- **Application-Level Contracts:** Passing typed DTOs across module boundaries.
- **Documented Events:** Emitting domain or integration events (e.g., `ExamSubmittedEvent`) consumed by downstream modules (e.g. Analytics, Classroom).

### ❌ Strictly Forbidden:
- **Direct Repository Imports:** Importing another module's internal repository or database client.
- **Direct Collection Writes:** Executing insert, update, or delete operations on collections owned by another module.
- **Circular Dependencies:** Module A calling Module B while Module B calls Module A.
- **Shared Business Logic in Generic Utils:** Placing domain algorithms into generic `utils/` or `helpers/` folders.

---

## 5. Before Changing a Module
Follow this 5-step checklist before modifying existing module code:
1. **Identify Responsibilities:** Does the functionality naturally belong to this bounded context?
2. **Identify Public Interfaces:** Which other modules invoke this module's public contract?
3. **Identify Inbound/Outbound Dependencies:** Will this change alter external contracts?
4. **Check for Coupling:** Does any other module inspect internal models or private schemas?
5. **Assess Migration Risks:** Does this change require a database migration or contract version bump?

---

## 6. Architecture Review Checklist
For every proposed change, evaluate:
- **Coupling:** Is cross-module communication minimal and strictly interface-based?
- **Cohesion:** Are related concepts kept together in the owning module?
- **Dependency Direction:** Does every dependency point inward toward domain logic?
- **Data Ownership:** Are database writes confined exclusively to the owning module?
- **Transaction Boundaries:** Are multi-document transactions localized within a single module?
- **Testability:** Can use cases be tested in complete isolation using mock repository interfaces?
- **Future Extraction:** Could this module be split into an independent service in the future without rewriting core domain logic?

> [!IMPORTANT]
> Do not introduce unnecessary abstractions or microservices. Maintain a clean, maintainable modular monolith.
