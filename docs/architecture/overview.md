# System Architecture Overview

## 1. Architectural Strategy
The backend is structured as a **Modular Monolith** in Python using **FastAPI**, **Pydantic v2**, and the official **PyMongo Async API**.

### Why Modular Monolith?
- **Domain Cohesion:** High business cohesion around IELTS testing, scoring, and classroom monitoring within a single repository and deployment unit.
- **Zero Distributed Latency:** In-process communication between modules without serialization overhead or distributed transaction complexities.
- **Future Extraction Option:** By strictly maintaining bounded contexts and public interface contracts, any module can be separated into an independent service if organizational or scaling requirements demand it.

---

## 2. Layering Architecture (Pragmatic Clean Architecture)

```
┌────────────────────────────────────────────────────────┐
│               Presentation Layer                       │
│    (FastAPI Routers, Pydantic Request/Response Models) │
└──────────────────────────┬─────────────────────────────┘
                           │ Calls
                           ▼
┌────────────────────────────────────────────────────────┐
│               Application Layer                        │
│    (Use Cases, DTOs, Public Interfaces, Domain Events)│
└──────────────────────────┬─────────────────────────────┘
                           │ Coordinates
                           ▼
┌────────────────────────────────────────────────────────┐
│                  Domain Layer                          │
│     (Entities, Band Score Formulas, Pure Rules)        │
└────────────────────────────────────────────────────────┘
                           ▲
                           │ Implements Interfaces
┌──────────────────────────┴─────────────────────────────┐
│              Infrastructure Layer                      │
│   (PyMongo Async Repositories, Redis Adapters, HTTPX)  │
└────────────────────────────────────────────────────────┘
```

- **Domain:** Completely independent of any framework or database library. Contains pure business logic.
- **Application:** Encapsulates business use cases and defines repository interfaces.
- **Infrastructure:** Implements database persistence and external API integrations.
- **Presentation:** Thin FastAPI route handlers mapping HTTP to application use cases.
