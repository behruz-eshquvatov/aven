---
name: mongodb-modeling
description: Use when designing MongoDB collections, document structures, indexes, queries, aggregation pipelines, atomic updates, transactions, or persistence implementations for the IELTS platform.
---

# MongoDB Data Modeling & Optimization

This skill provides advanced rules and patterns for document modeling, indexing, aggregation pipelines, and atomic persistence using the official PyMongo Async API.

---

## 1. Database Technology
- **Driver:** Use the official asynchronous PyMongo API (`pymongo.asynchronous.AsyncMongoClient`).
- **Prohibition:** **Do not introduce Motor.**
- Maintain separate development, test, and production database namespaces.

---

## 2. Modeling Principles

- **Model Around Access Patterns:** Schema design in MongoDB is dictated by how the application queries and writes data, not by normalized entity tables.
- **Embedding vs. Referencing:**
  - **Embed When:**
    - Data is queried and updated atomically (e.g., questions and answer keys within a Reading Passage).
    - Arrays have bounded maximum size (e.g., 40 answers per IELTS exam attempt).
    - Relationship is 1-to-few and subdocuments do not exist independently.
  - **Reference When:**
    - Documents grow without bound (e.g., historical student exam attempts, audit logs).
    - Related documents are queried independently in multiple bounded contexts (e.g., User, Organization, Class).
- **Avoid Unbounded Arrays:**
  - Never allow an array inside a document to grow infinitely (e.g., appending an activity item for every single user click).
  - Use separate collections for time-series activity, or roll up daily activity into fixed-size daily/monthly documents.
- **Collection Ownership:** Every collection must have an owning module. Cross-module writes are strictly forbidden.

---

## 3. Indexing Strategy & The ESR Rule

For every query and aggregation pipeline, evaluate the **ESR (Equality, Sort, Range)** rule:
1. **Equality (E):** Fields queried with exact values must be placed first in compound indexes.
2. **Sort (S):** Fields used for ordering must be placed second to avoid expensive in-memory sorts.
3. **Range (R):** Fields filtered with comparison operators (`$gt`, `$lt`, `$in`) must be placed last.

### Index Best Practices:
- **Compound Index Example:**
  ```python
  # Optimized for: db.student_attempts.find({"student_id": "...", "status": "completed"}).sort("created_at", -1)
  await collection.create_index([
      ("student_id", 1),
      ("status", 1),
      ("created_at", -1),
  ])
  ```
- **Tenant Isolation Indexing:** Always prefix multi-tenant queries with `organization_id` when tenant scoping is required.
- **Index Selectivity:** Avoid indexing fields with very low cardinality (e.g., boolean flags) as single-key indexes; combine them in compound indexes.
- **Maintenance Cost:** Do not add redundant or overlapping indexes. Audit unused indexes using MongoDB's `$indexStats`.

---

## 4. Consistency & Atomic Operations
- **Single-Document Atomicity:** Take advantage of atomic operators (`$set`, `$inc`, `$push`, `$pull`, `$addToSet`) to modify document state in a single operation without requiring locks.
- **Optimistic Concurrency Control:** When updating exam sessions, include a version or timestamp condition to prevent race conditions:
  ```python
  result = await collection.update_one(
      {"_id": session_id, "version": current_version, "status": "IN_PROGRESS"},
      {"$set": {"answers": updated_answers, "version": current_version + 1}}
  )
  if result.modified_count == 0:
      raise ConcurrentModificationException("Session was updated concurrently.")
  ```
- **Multi-Document Transactions:**
  - Use transactions only when atomicity across multiple collections is strictly required (e.g., user registration across identity and profile collections).
  - Remember: MongoDB transactions require a replica-set deployment and incur higher latency.

---

## 5. Security & Isolation in Persistence
- Always validate that client-provided IDs are sanitized `ObjectId` instances or validated strings.
- Never pass unvalidated client dictionaries directly into MongoDB query filters (`{"$where": ...}` is strictly forbidden).
- Enforce tenant context in all read and write queries.
- Do not store plaintext secrets or unencrypted credentials in MongoDB documents.

---

## 6. Migration & Domain Decoupling
- Keep persistence-specific details (e.g., BSON types, `_id`, MongoDB operators) out of domain logic.
- Domain models must use standard Python types (`str`, `int`, `datetime`, `UUID`).
- Do not assume MongoDB schemas can be mechanically translated into relational tables; design document schemas according to genuine document-oriented strengths.
