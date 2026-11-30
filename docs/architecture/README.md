# Architecture Documentation

Welcome to the architectural specification repository for the IELTS Preparation and Performance Analysis Platform.

## Table of Documents
1. **[System Architecture Overview](./overview.md):** Modular monolith structure, Clean Architecture layering, and infrastructure integrations.
2. **[Module Boundaries & Data Ownership](./module-boundaries.md):** Bounded contexts, collection ownership, and inter-module contracts.
3. **[Examination Lifecycle & Integrity](./examination-lifecycle.md):** Examination state machine, timing authority, submission idempotency, and anti-cheating mechanisms.
4. **[Complete Project Documentation](../../PROJECT_DOCUMENTATION.md):** Comprehensive system guide with route catalogs, frontend pages, and roadmap.

---

## High-Level Topology

```mermaid
flowchart TB
    subgraph Client ["Client Layer"]
        SPA["React 19 + Vite Frontend"]
        Mobile["Smartphone (Phone Lock Screen)"]
    end

    subgraph Server ["Modular Monolith Backend"]
        FastAPIApp["FastAPI Application"]
        WSGateway["WebSocket Server (/ws/exam-phone-lock)"]
        
        subgraph Modules ["Bounded Contexts"]
            Auth["Identity & Access"]
            Exam["Examination (L / R / W)"]
            Eval["AI Evaluation (OpenRouter)"]
            Class["Classroom & Homework"]
            Analytics["Analytics & Heatmaps"]
        end
    end

    subgraph Data ["Persistence & Cache"]
        Mongo[("MongoDB (Official PyMongo Async)")]
        RedisClient[("Redis Cache")]
    end

    SPA <-->|REST API| FastAPIApp
    SPA <-->|WebSocket| WSGateway
    Mobile <-->|WebSocket: Phone Lock| WSGateway
    FastAPIApp --> Modules
    Modules --> Mongo
    Modules --> RedisClient
```
