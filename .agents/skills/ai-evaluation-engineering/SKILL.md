---
name: ai-evaluation-engineering
description: Use when designing, implementing, prompting, testing, or refactoring AI-driven evaluation engines, LLM integrations (OpenRouter, OpenAI), prompt chains, scoring calibration, multimodal OCR ingestion, or automated diagnostic feedback for IELTS Writing and Speaking.
---

# AI Evaluation Engineering

This skill provides comprehensive architectural patterns, prompting methodologies, schema enforcement, resilience mechanisms, and scoring calibration rules for integrating Large Language Models (LLMs) and multimodal AI services into the IELTS educational platform.

---

## 1. Domain Responsibilities & Scope
The AI Evaluation subsystem owns:
- **Writing Assessment:** Automated 4-criteria IELTS scoring for Task 1 (Academic visual reports) and Task 2 (Discursive essays).
- **Criterion Band Calibration:** Converting linguistic features into reliable 0.0–9.0 band scores aligned with official IELTS public band descriptors.
- **Diagnostic Feedback Generation:** Producing paragraph-by-paragraph strengths, weaknesses, grammar rewrites, and lexical enhancement suggestions.
- **Multimodal OCR Ingestion:** Parsing textbook scans and prompt images for the SuperAdmin CMS.
- **Speaking Assessment (Planned):** Audio transcript analysis, fluency, pronunciation metrics, and lexical range grading.

*Boundary Rule:* The AI Evaluation module never writes directly to exam session collections. It consumes task payloads, performs evaluation, and returns typed DTOs via public contracts (`IWritingEvaluationContract`).

---

## 2. LLM Provider Integration Architecture

```
Client Submission
       │
       ▼
[ Application Layer: Use Case ]
       │
       ├───► [ Input Sanitization & Preprocessing ] (Word count, Stop words, Token sizing)
       │
       ▼
[ AI Gateway Adapter: OpenRouter / OpenAI ]
       │
       ├───► [ Structured Output Enforcement (JSON Schema / Tool Calling) ]
       ├───► [ Retry Strategy & Circuit Breaker (Exponential Backoff) ]
       │
       ▼
[ Response Validation & Band Post-Processing ] (Invariant validation, rounding)
       │
       ▼
Persistence & Diagnostic Storage (`writing_analyses` collection)
```

### Integration Guidelines:
- **Provider Gateway:** Route requests through OpenRouter (`https://openrouter.ai/api/v1/chat/completions`) to allow hot-swapping models (`openai/gpt-4.1-mini`, `anthropic/claude-3.5-sonnet`, `meta-llama/llama-3.3-70b-instruct`) without changing business code.
- **Async Execution:** All HTTP calls to external AI providers must use `httpx.AsyncClient` with explicit timeouts:
  - Connect timeout: `10.0s`
  - Read/Response timeout: `45.0s`
- **Temperature & Determinism:**
  - Set `temperature=0.1` to `0.2` for objective scoring and band evaluation to maximize grading consistency.
  - Set `temperature=0.4` only for creative rewrite suggestions or alternate lexical phrasings.

---

## 3. Structured Output & Schema Enforcement

Never rely on unstructured text output or fragile regex parsing. Enforce strict JSON schema outputs using provider-native JSON mode or structured outputs.

### Expected Output Schema:
```json
{
  "criteria": {
    "task_achievement_or_response": {
      "band": 6.5,
      "justification": "Clear position presented, but key points lack full extension."
    },
    "coherence_and_cohesion": {
      "band": 7.0,
      "justification": "Logically organized with clear overall progression; good use of cohesive devices."
    },
    "lexical_resource": {
      "band": 6.0,
      "justification": "Adequate range of vocabulary with some awareness of style and collocation; minor inaccuracies."
    },
    "grammatical_range_and_accuracy": {
      "band": 6.0,
      "justification": "Mix of simple and complex sentence forms with frequent error-free sentences."
    }
  },
  "overall_band": 6.5,
  "summary": "The essay demonstrates a competent response with clear structure...",
  "strengths": [
    "Clear overview presented in the second paragraph",
    "Effective paragraph transitions"
  ],
  "weaknesses": [
    "Underdeveloped arguments in body paragraph 2",
    "Repetitive use of 'moreover' and 'in addition'"
  ],
  "sentence_improvements": [
    {
      "original": "People thinks that technology is bad.",
      "revised": "Many individuals argue that technological advancements carry adverse effects.",
      "explanation": "Corrected subject-verb agreement and elevated lexical register."
    }
  ],
  "anti_cheat_signals": {
    "off_topic_detected": false,
    "memorized_template_detected": false,
    "ai_generated_likelihood": "low"
  }
}
```

---

## 4. Prompt Engineering & Scoring Calibration

1. **System Prompt Priming:**
   - Anchor the system prompt with official IELTS British Council / IDP public band descriptors.
   - Instruct the model to grade strictly and avoid grade inflation.
2. **Task-Specific Calibration:**
   - **Task 1 (Academic):** Focus on presence of an overview, accurate trend reporting, data citation, and lack of subjective opinion. Penalize heavily if no overview is present (maximum Band 5 for Task Achievement).
   - **Task 2:** Focus on clear thesis statement, balanced discussion (for discuss both views), and logical idea progression. Penalize word counts strictly below 250 words.
3. **Word Count Validation:**
   - Calculate word counts deterministically on the backend *before* sending to LLMs.
   - Task 1 (< 150 words): Apply proportional penalty to Task Achievement.
   - Task 2 (< 250 words): Apply proportional penalty to Task Response.

---

## 5. Resilience, Fault Tolerance & Cost Optimization

- **Pre-Flight Input Checks:**
  - Reject empty, gibberish, or excessively short inputs (< 20 words) immediately without invoking the LLM.
- **Circuit Breaker & Retries:**
  - Implement 3 retries with exponential jitter (1s, 2s, 4s) for HTTP 429 (Rate Limit) and 5xx errors.
  - If external AI fails after retries, transition attempt status to `EVALUATION_QUEUED` and schedule background processing via Celery rather than failing the student's exam submission.
- **Token Usage & Cost Optimization:**
  - Strip redundant markdown headers and whitespace from prompts.
  - Set explicit `max_tokens` (e.g. 2,500 tokens is sufficient for detailed IELTS evaluation).
  - Cache identical prompt evaluations (hash of prompt + essay) in Redis with a 24-hour TTL to prevent redundant billing during testing.

---

## 6. Review Checklist
Before shipping AI evaluation features:
- [ ] Are external provider calls asynchronous with non-blocking timeouts?
- [ ] Is structured output validated using strict Pydantic v2 schemas?
- [ ] Is temperature low enough (<= 0.2) to ensure scoring reproducibility?
- [ ] Are official IELTS band criteria (TA/TR, CC, LR, GRA) explicitly evaluated?
- [ ] Is overall writing band calculated using the official weighted formula: $\text{Band} = \frac{1}{3}T1 + \frac{2}{3}T2$?
- [ ] Are API keys and secrets stored exclusively in environment variables?
- [ ] Are fallback mechanisms in place if the LLM provider experiences downtime?
