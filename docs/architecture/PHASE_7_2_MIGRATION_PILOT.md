# Phase 7.2 — Migration Pilot Route Selection: Writing Catalog & Content Module
**Project:** IELTS Educational Modular Monolith  
**Architecture:** Legacy Express.js + New FastAPI Modular Monolith + Shared MongoDB  
**Milestone:** Phase 7.2.2 (Reverse Proxy Routing, API Contract & Persistence Remediation)  
**Date:** 2026-11-18  

---

## 1. Executive Summary & Selection Justification

Under the Strangler-Fig migration pattern, the initial migration pilot must satisfy four strict architectural criteria:
1. **High Implementation Maturity:** The target FastAPI module must have undergone exhaustive testing, reliability hardening, and formal independent audit closure.
2. **Clear Bounded Context:** The module must have minimal cross-domain coupling and well-defined public boundaries.
3. **No Direct Auth Ownership:** The module must consume existing authenticated credentials (`Authorization: Bearer <token>`) rather than issuing or rotating authentication tokens.
4. **Complete Contract Parity:** The module's endpoints must be a 100% drop-in replacement for the corresponding frontend routes.
5. **Persistence & Rollback Safety:** Migrating routes must not introduce collection divergence or risk data loss upon rollback.

### Scoped Pilot Selection: **Writing Content & Catalog Read-Only Routes**
To guarantee zero risk of data loss upon rollback (remediating FINDING-7.2.1-03), the Phase 7.2 pilot is **strictly scoped to Writing Content & Catalog Read-Only Routes**:
- `/api/v1/writing-task1/items*`
- `/api/v1/writing-task1/visuals*`
- `/api/v1/writing-task2/items*`
- `/api/v1/writing-task2/structure*`
- `/api/v1/writing-task2-opinion/` and `/api/v1/writing-task2-opinion/:id` (catalog & prompt reading)

### Persistence Boundary Decision:
State-changing submission and analysis lookups (`/analyses`, `/analyses/:id`) remain on Express because:
- Express stores submissions in `writing_task1_analyses` and `writing_task2_analyses`.
- FastAPI stores submissions in `writing_submissions` and `writing_evaluation_results`.
- Dual writes were strictly forbidden by the architectural rules.
- Scoping the pilot to catalog and prompt reading routes allows real production traffic on FastAPI without risking data loss or broken analysis history if a rollback occurs.

---

## 2. Pilot Endpoints & Contract Parity Specification

| Endpoint Path | Method | Auth / Role | Target Upstream | Target FastAPI Handler | Parity Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `/api/v1/writing-task1/items` | `GET` | Public / Optional | **FastAPI** | `list_writing_task1_items` | Full envelope: `items`, `count`, `pagination`, `filters`, `total` |
| `/api/v1/writing-task1/items/{item_id}` | `GET` | Public / Optional | **FastAPI** | `get_writing_task1_item` | Returns `{"item": ...}` |
| `/api/v1/writing-task1/visuals/{image_id}` | `GET` | Public | **FastAPI** | `stream_writing_task1_visual` | Streams PNG/JPEG image with `Cache-Control` |
| `/api/v1/writing-task2/items` | `GET` | Public / Optional | **FastAPI** | `list_writing_task2_items` | Full envelope: `items`, `count`, `pagination`, `filters`, `total` |
| `/api/v1/writing-task2/items/{item_id}` | `GET` | Public / Optional | **FastAPI** | `get_writing_task2_item` | Returns `{"item": ...}` |
| `/api/v1/writing-task2/structure` | `GET` | Public | **FastAPI** | `get_writing_task2_opinion_structure` | Structural guide text |
| `/api/v1/writing-task2-opinion/` | `GET` | Public | **FastAPI** | `list_writing_task2_opinions` | Full envelope: `prompts`, `items`, `count`, `pagination`, `total` |
| `/api/v1/writing-task2-opinion/{essay_id}` | `GET` | Public | **FastAPI** | `get_writing_task2_opinion_by_id` | Dual-keyed envelope: `{"prompt": ..., "item": ...}` |
| `/api/v1/writing-task1/analyses*` | `POST`/`GET` | Bearer | **Express** | Legacy Express Controller | Preserves existing collections & full rollback safety |
| `/api/v1/writing-task2/analyses*` | `POST`/`GET` | Bearer | **Express** | Legacy Express Controller | Preserves existing collections & full rollback safety |
| `/api/v1/writing-task2-opinion/analyses*` | `POST`/`GET` | Bearer | **Express** | Legacy Express Controller | Preserves existing collections & full rollback safety |

---

## 3. Data & Schema Compatibility

### 3.1 MongoDB Collections Owned & Shared
- `writing_task1_items`, `writing_task2_items`, `writing_task2_opinions`: Shared read-only collections containing prompt items and metadata.
- `writing_task1_visuals`: GridFS / chunked binary visual charts and graphs for Task 1.
- `writing_task1_analyses`, `writing_task2_analyses`: Owned exclusively by Express during Phase 7.2.

---

## 4. Phase 7.2.4 Hardening & Boundary Enforcement

1. **Method Guarding on Catalog Routes:**
   - Gateway `resolveUpstream` accepts `(pathname, method)`.
   - Only `GET` and `HEAD` methods route to FastAPI.
   - Any write method (`POST`, `PUT`, `PATCH`, `DELETE`) on catalog routes falls back to Express, guaranteeing no unauthorized writes reach FastAPI during the pilot.
2. **Negative-Path Error Envelopes:**
   - Both Express and FastAPI endpoints return `{ "detail": "...", "message": "..." }` on error responses.
   - `client/src/lib/apiClient.js` parses `body?.message`, preventing `"Request failed."` generic error fallbacks.
   - Malformed MongoDB ObjectIds return `400 Bad Request` with identical message semantics (`Writing Task X item id '<id>' is invalid.`).

