# IELTS Writing AI Evaluation — Integration Contract & Service Specification

> **Version:** 1.0.0-draft  
> **Status:** Active Reference Contract  
> **Target Audience:** AI/ML Research & Model Development Engineer, Backend Architecture Team  
> **Owning Module:** `app.modules.writing`  

---

## 1. Executive Summary & Architecture Context

This document is the standalone contract between the **FastAPI Modular Monolith Backend** and the **Future IELTS Writing AI Evaluation Inference Service**.

The AI research and model development is proceeding independently from the backend infrastructure. To ensure complete decoupling:
1. **The Backend does not depend on model internals:** Model architecture (fine-tuned LLM, classifier, embedding pipeline, diffusion, etc.), weights, training framework (PyTorch, vLLM, Ollama, Hugging Face), and hosting environment (AWS EC2, RunPod, Modal, local GPU, Triton) are internal details of the AI service.
2. **The Backend owns business rules, data persistence, and authority:**
   - User authentication, authorization, role enforcement (student, teacher, admin).
   - Multi-tenant data isolation (`organization_id`).
   - Immutable essay submission snapshots (student cannot alter submitted text).
   - Evaluation job lifecycle (`pending`, `processing`, `completed`, `failed`, `cancelled`).
   - Authoritative IELTS Band Score calculation and rounding (adhering to official Cambridge rules).
   - Teacher overrides and reviews (preserving the original AI evaluation alongside human review).
3. **The Evaluator owns linguistic scoring & feedback:**
   - Evaluating the essay across the four official IELTS criteria.
   - Generating descriptive justifications, identified strengths, weaknesses, and sentence-level corrections.

Until the AI model is ready, the backend operates with a **deterministic mock evaluator** satisfying this exact interface. When the model is trained and deployed, connecting it will require implementing a single adapter conforming to this contract.

---

## 2. Supported IELTS Writing Task Types

The evaluation system must distinguish and support:

| Task Type Key | Examination Section | Word Count Target | Required First Criterion | Description |
| :--- | :--- | :--- | :--- | :--- |
| `writing_task1` | Academic Writing Task 1 | $\ge 150$ words (~20 min) | **Task Achievement (TA)** | Describing visual data: bar charts, line graphs, tables, pie charts, process diagrams, maps. |
| `writing_task1_gt` | General Training Task 1 | $\ge 150$ words (~20 min) | **Task Achievement (TA)** | Formal, semi-formal, or informal letter addressing specified prompt bullets. |
| `writing_task2` | Task 2 (Academic & GT) | $\ge 250$ words (~40 min) | **Task Response (TR)** | Discursive essay: Opinion (Agree/Disagree), Discussion (Discuss both views), Advantages/Disadvantages, Problem/Solution, Direct Questions. |

---

## 3. Communication Protocol & Integration Topology

### 3.1 Submission & Processing Flow

```
+-----------------------------------------------------------------------------------+
|                            IELTS Backend (FastAPI)                                |
|                                                                                   |
|  [ Student Submits Essay ]                                                        |
|          |                                                                        |
|          v                                                                        |
|  [ SubmitWritingEssayUseCase ]                                                    |
|          |-- Concurrency-Safe Attempt Counter & Collision Retry                   |
|          |-- Atomic Cleanup of Orphaned Submissions on Duplicate Key Race         |
|          |-- Creates WritingSubmission (Immutable Snapshot)                       |
|          +-- Creates EvaluationJob (idempotency_key, status=PENDING)              |
|          |                                                                        |
|          +--> [ WritingEvaluationWorkerService / Dispatcher ]                    |
|                     |-- Atomically Claims Job (monotonically incremented lease_token)
|                     |-- Concurrently Runs AsyncIO Lease Heartbeat Loop            |
|                     |-- Executes IAIEvaluationProvider.evaluate() with Timeout    |
|                     |-- Completes Job First with Fencing (update_with_fencing)    |
|                     +-- Persists WritingEvaluationResult Projection               |
|                                                                                   |
|  [ ReconcileOrphanedSubmissionsUseCase ]                                          |
|          |-- Aggregates unlinked submissions (>300s old without jobs)             |
|          +-- Conservatively creates and dispatches replacement PENDING jobs       |
+-----------------------------------------------------------------------------------+
```
|          v                                                                        |
|  [ Save Immutable Submission ]                                                    |
|          |                                                                        |
|          v                                                                        |
|  [ Create Evaluation Job (PENDING) ]                                              |
|          |                                                                        |
|          v                                                                        |
|  [ Dispatcher / Job Queue ]                                                       |
+----------|------------------------------------------------------------------------+
           |
           | HTTP POST /inference/evaluate-essay (JSON)
           | Timeout: 45s (Configurable)
           v
+-----------------------------------------------------------------------------------+
|               AI Evaluation Inference Service (Target Service)                    |
|                                                                                   |
|   1. Ingest Prompt + Visual + Student Essay                                       |
|   2. Preprocess & Tokenize                                                        |
|   3. Run Inference Pipeline / Prompt Chains                                       |
|   4. Extract 4-Criteria Scores & Justifications                                   |
|   5. Generate Diagnostic Spans & Sentence Corrections                             |
|   6. Return Strict JSON Response conforming to Section 5                          |
+----------|------------------------------------------------------------------------+
           |
           | Response (HTTP 200 with Valid JSON)
           v
+-----------------------------------------------------------------------------------+
|                            IELTS Backend (FastAPI)                                |
|                                                                                   |
|  1. Validate Response Schema (Pydantic v2 Invariant Guards)                       |
|  2. Calculate Authoritative Overall Band (Domain Scoring Engine)                  |
|  3. Persist Evaluation Result (`writing_evaluation_results`)                      |
|  4. Mark Evaluation Job (COMPLETED)                                               |
|  5. Publish Completion Event for Student / Teacher / Analytics                    |
+-----------------------------------------------------------------------------------+
```

### 3.1 Network Expectations
- **Endpoint**: The AI service should expose an HTTP POST endpoint (e.g. `/v1/evaluate` or `/inference/evaluate-essay`).
- **Idempotency**: Every evaluation request carries an `evaluation_job_id` and `submission_id`. If the AI service receives an identical `evaluation_job_id` multiple times (e.g. on network retries), it should return the cached or identical result.
- **Latency Budget**: Inference should ideally complete within 5 to 25 seconds. The backend HTTP client enforces a default timeout of 45 seconds before flagging a job for retry.

---

## 4. Input Contract: Backend $\longrightarrow$ AI Evaluator

The backend dispatches a standardized JSON payload to the evaluator.

### 4.1 Schema Definition (JSON)

```json
{
  "evaluation_job_id": "job_01hxyz1234567890",
  "submission_id": "sub_01hxyz0987654321",
  "task_type": "writing_task1",
  "exam_module": "academic",
  "essay_text": "The line graph illustrates the percentage of households with Internet access in three European countries between 2000 and 2020...",
  "word_count": 178,
  "question": {
    "prompt_text": "The graph below shows the percentage of households with Internet access in three European countries from 2000 to 2020. Summarise the information by selecting and reporting the main features, and make comparisons where relevant.",
    "task_instruction": "Write at least 150 words.",
    "task_category": "line_chart",
    "key_features": [
      "Initial figures in 2000 were below 20%",
      "Country A had the highest adoption rate by 2020"
    ]
  },
  "visual_context": {
    "image_id": "img_6523abcde",
    "mime_type": "image/png",
    "image_url": "https://cdn.platform.org/media/task1/img_6523abcde.png",
    "image_data_url": null
  },
  "rubric_version": "2026.1",
  "configuration": {
    "evaluation_language": "en",
    "detailed_corrections_requested": true,
    "max_suggestions": 5
  }
}
```

### 4.2 Field Descriptions

| Field | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `evaluation_job_id` | `string` | **Yes** | Unique identifier of this evaluation attempt. |
| `submission_id` | `string` | **Yes** | Immutable ID of the student's essay submission. |
| `task_type` | `enum` | **Yes** | One of: `writing_task1`, `writing_task1_gt`, `writing_task2`. |
| `exam_module` | `enum` | **Yes** | `academic` or `general_training`. |
| `essay_text` | `string` | **Yes** | Raw text of student essay. |
| `word_count` | `integer` | **Yes** | Server-calculated authoritative word count. |
| `question.prompt_text`| `string` | **Yes** | The prompt / topic question provided to the student. |
| `question.task_instruction` | `string` | No | Additional instruction text (e.g. "Give reasons for your answer..."). |
| `question.task_category` | `string` | No | E.g., `line_chart`, `bar_chart`, `opinion`, `discussion`. |
| `question.key_features` | `list[string]` | No | Optional key points/features expected in an optimal response. |
| `visual_context` | `object` | No | Required for Task 1 when a visual chart/diagram exists. |
| `visual_context.image_url` | `string` | No | Publicly accessible URL or CDN link to the visual chart. |
| `visual_context.image_data_url` | `string` | No | Base64-encoded data URL if the AI model requires direct multimodal image input without external fetching. |
| `rubric_version` | `string` | **Yes** | The scoring rubric version (default `"2026.1"`). |
| `configuration` | `object` | No | Extensible parameters (e.g., enable detailed sentence rewrites). |

---

## 5. Output Contract: AI Evaluator $\longrightarrow$ Backend

The AI service must return HTTP 200 with a structured JSON response matching this schema.

### 5.1 Response Payload Specification

```json
{
  "evaluation_job_id": "job_01hxyz1234567890",
  "model": {
    "name": "ielts-eval-deberta-v3",
    "version": "1.2.0",
    "provider": "custom_inference_service",
    "inference_timestamp": "2026-11-17T15:30:00Z",
    "latency_ms": 4200
  },
  "criteria_scores": {
    "task_achievement": 6.5,
    "task_response": null,
    "coherence_cohesion": 7.0,
    "lexical_resource": 6.5,
    "grammatical_range_accuracy": 6.0
  },
  "criteria_feedback": {
    "task_achievement": "The report selects and presents the main trends accurately. However, the overview is brief and key comparisons in the final period are partially omitted.",
    "task_response": null,
    "coherence_cohesion": "Information and ideas are logically sequenced with clear progression throughout. Cohesive devices are used effectively though with minor mechanical repetition.",
    "lexical_resource": "A sufficient range of vocabulary is used to convey trends (e.g. 'surged dramatically', 'plateaued'). A few minor word choice inaccuracies exist.",
    "grammatical_range_accuracy": "A mix of simple and complex sentence forms is present. Frequent error-free sentences, but punctuation errors in compound sentences occur."
  },
  "summary": "This is a solid Band 6.5 report that addresses all key features of the graph with logical paragraphing and clear descriptive language.",
  "strengths": [
    "Clear introductory paraphrase of the prompt",
    "Accurate descriptive vocabulary for trend analysis",
    "Well-divided paragraphs matching chronological periods"
  ],
  "weaknesses": [
    "Overview lacks a high-level summary of the highest vs lowest overall trends",
    "A few punctuation errors in coordinating clauses",
    "Overuse of 'Moreover' to open sentences"
  ],
  "suggestions": [
    "Ensure the overview clearly highlights the main trend without reciting individual numbers.",
    "Vary cohesive devices instead of starting successive paragraphs with the same transitional adverbs.",
    "Check subject-verb agreement when referencing percentages versus quantities."
  ],
  "detections": [
    {
      "category": "grammar",
      "label": "Subject-Verb Agreement",
      "line": "Paragraph 2, Line 3",
      "issue": "Plural subject paired with singular verb",
      "wrong_text": "The percentage of users was increased",
      "corrected_text": "The percentage of users increased",
      "why_it_hurts_band": "Awkward passive phrasing damages Grammatical Range & Accuracy.",
      "fix": "Use the active intransitive form 'increased'."
    },
    {
      "category": "lexical",
      "label": "Word Choice / Collocation",
      "line": "Paragraph 3, Line 1",
      "issue": "Imprecise collocation for data trends",
      "wrong_text": "made a rapid climb",
      "corrected_text": "experienced a sharp increase",
      "why_it_hurts_band": "Natural academic collocations are necessary for Band 7+ Lexical Resource.",
      "fix": "Replace with standard IELTS data phrase."
    }
  ],
  "diagnosis": {
    "task_issues": [
      "Overview is placed at the end rather than prominently after introduction"
    ],
    "coherence_issues": [
      "Paragraph 3 transition is somewhat abrupt"
    ],
    "lexical_issues": [
      "Repetition of the word 'percentage' 6 times"
    ],
    "grammar_issues": [
      "Inconsistent past vs present tense when describing historical figures"
    ]
  },
  "flags": {
    "is_off_topic": false,
    "is_memorized_or_template": false,
    "is_underlength": false,
    "confidence_score": 0.94
  },
  "raw_provider_payload": {}
}
```

### 5.2 Strict Invariant Rules

1. **Criterion Band Scores:**
   - Every criterion score must be a number in $[0.0, 9.0]$.
   - Scores must be in increments of **0.5** (e.g. 5.0, 5.5, 6.0, 6.5, 7.0, 7.5, 8.0, 8.5, 9.0).
   - For `writing_task1` and `writing_task1_gt`, `task_achievement` is **required**; `task_response` must be `null` or omitted.
   - For `writing_task2`, `task_response` is **required**; `task_achievement` must be `null` or omitted.
   - `coherence_cohesion`, `lexical_resource`, and `grammatical_range_accuracy` are **always required**.
2. **Backend Authoritative Band Computation:**
   - Even if the AI service suggests an overall band, the **backend recalculates and validates the authoritative estimated overall band** using official Cambridge IELTS rounding rules:
     $$\text{Task Band} = \text{IELTS\_Round}\left(\frac{\text{Criterion}_1 + \text{Criterion}_2 + \text{Criterion}_3 + \text{Criterion}_4}{4}\right)$$
   - The backend validates that model criterion scores fall within valid bounds. Any payload violating these invariants will be rejected with an `InvalidEvaluationResponseError` and scheduled for retry.

---

## 6. Official Cambridge IELTS Rounding Rules

The backend strictly enforces the official IELTS rounding specification for estimated band scores:

Let $A = \frac{\sum_{i=1}^4 C_i}{4}$ be the arithmetic average of the four criterion scores.

The fractional part $F = A - \lfloor A \rfloor$:
- $F < 0.25 \longrightarrow$ Round down to $\lfloor A \rfloor.0$
- $0.25 \le F < 0.75 \longrightarrow$ Round to $\lfloor A \rfloor.5$
- $F \ge 0.75 \longrightarrow$ Round up to $\lfloor A \rfloor + 1.0$

### Verification Table

| Raw Criteria $[C_1, C_2, C_3, C_4]$ | Sum | Raw Average $A$ | Fractional $F$ | Official IELTS Band |
| :--- | :--- | :--- | :--- | :--- |
| $[6.0, 6.0, 6.0, 6.5]$ | 24.5 | 6.125 | 0.125 | **6.0** |
| $[6.0, 6.0, 6.5, 6.5]$ | 25.0 | 6.250 | 0.250 | **6.5** |
| $[6.0, 6.5, 6.5, 6.5]$ | 25.5 | 6.375 | 0.375 | **6.5** |
| $[6.5, 6.5, 6.5, 6.5]$ | 26.0 | 6.500 | 0.500 | **6.5** |
| $[6.5, 6.5, 6.5, 7.0]$ | 26.5 | 6.625 | 0.625 | **6.5** |
| $[6.5, 6.5, 7.0, 7.0]$ | 27.0 | 6.750 | 0.750 | **7.0** |
| $[6.5, 7.0, 7.0, 7.0]$ | 27.5 | 6.875 | 0.875 | **7.0** |

When combining full Writing Task 1 and Task 2:
$$\text{Writing Band} = \text{IELTS\_Round}\left( (\text{Task 1 Band} \times \frac{1}{3}) + (\text{Task 2 Band} \times \frac{2}{3}) \right)$$

---

## 7. Error Handling, Retries & Fallbacks

The AI inference service must return appropriate HTTP status codes:

| HTTP Status | Meaning | Backend Behavior |
| :--- | :--- | :--- |
| **200 OK** | Evaluation completed successfully. | Validates schema, persists results, marks job `completed`. |
| **400 Bad Request** | Invalid input payload or corrupt essay encoding. | Marks job `failed` (permanent; will not retry without payload change). |
| **422 Unprocessable** | Essay contains unsupported characters or cannot be parsed. | Marks job `failed` with diagnostic reason. |
| **429 Too Many Requests** | Rate limit or GPU capacity reached. | Retries with exponential backoff ($2^n \times \text{jitter}$). |
| **500 / 502 / 503 / 504** | Inference crash or temporary service unavailability. | Retries up to 3 times before setting job to `failed`. |

The backend **never crashes** if the AI service fails. It updates the evaluation job record to `status: "failed"` and stores the safe error message so the student or teacher can trigger a retry once the service recovers.

---

## 8. Specific Questions for the AI Developer

To finalize the production adapter configuration once the model is trained, the AI developer is requested to answer the following:

1. **Inference Hosting & Protocol:**
   - How will the model be served in production? (e.g. FastAPI service container on GPU cloud, vLLM endpoint, Triton Inference Server, serverless worker, or API gateway)?
   - What will the base URL and authentication header format be (`Bearer <token>` or custom header)?
2. **Visual Ingestion for Task 1:**
   - Does the model accept multimodal visual inputs (reading charts directly from image bytes/URL), or does it rely on OCR / tabular metadata / textual chart summaries extracted beforehand?
   - If image input is required, what maximum image resolution and format (`image/png`, `image/jpeg`, base64) is expected?
3. **Inference Latency & Throughput:**
   - What is the expected inference latency per essay (e.g., 5 seconds, 15 seconds, 30 seconds)?
   - What is the maximum batch size or concurrent inference concurrency the model instance can handle?
4. **Diagnostic Capabilities:**
   - Can the model produce sentence-level span detections (exact error highlighting with `wrong_text` and `corrected_text`), or does it initially provide high-level criterion paragraphs only?
   - Are confidence scores or token log-probabilities available to detect hallucinations?
5. **Model Versioning:**
   - What naming convention will be used for model versions (e.g., `ielts-writing-v1.0.0-20261117`) so the backend can track evaluation provenance over time?
