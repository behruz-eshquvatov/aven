/**
 * localScoringService.js
 * Talks to Aven's own essay-scoring model (python-service, FastAPI) and applies Aven's safety rules to its scores.
 *
 * SCORING_MODE (server/.env):
 *   ai      (default)  only OpenRouter scores the essay. The local model is not called.
 *   shadow             both run; students see the OpenRouter scores; the local model's scores are only SAVED in MongoDB
 *                      (field localModel) so you can compare them with the AI scores.
 *   model              both run; students see the LOCAL MODEL's scores; OpenRouter still writes the feedback texts.
 *                      If the local model fails, the OpenRouter scores are used.
 */
const SCORING_MODES = new Set(["ai", "shadow", "model"]);

function getScoringMode() {
  const mode = String(process.env.SCORING_MODE || "ai").trim().toLowerCase();
  return SCORING_MODES.has(mode) ? mode : "ai";
}

function getBaseUrl() {
  return String(process.env.PYTHON_SERVICE_URL || "http://localhost:8000").replace(/\/+$/, "");
}

function getTimeoutMs() {
  const parsed = Number.parseInt(String(process.env.LOCAL_MODEL_TIMEOUT_MS || "60000"), 10);
  return Number.isFinite(parsed) && parsed >= 1000 ? parsed : 60000;
}

const CRITERIA_KEYS = ["taskResponse", "coherenceCohesion", "lexicalResource", "grammaticalRangeAccuracy"];

function isBand(value) {
  return typeof value === "number" && Number.isFinite(value) && value >= 0 && value <= 9;
}

/** Calls POST /score of the python-service. Throws an Error when the service is down, slow or answers badly. */
async function scoreWithLocalModel({ question, essayText }) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), getTimeoutMs());
  const startedAt = Date.now();

  try {
    const response = await fetch(`${getBaseUrl()}/score`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, essay: essayText }),
      signal: controller.signal,
    });

    if (!response.ok) {
      const text = await response.text().catch(() => "");
      throw new Error(`Scoring service answered ${response.status}: ${text.slice(0, 200)}`);
    }

    const data = await response.json();
    const scores = data?.criteriaScores || {};
    if (!isBand(data?.overallBand) || !CRITERIA_KEYS.every((key) => isBand(scores[key]))) {
      throw new Error("Scoring service returned scores in an unexpected format.");
    }

    return {
      modelVersion: String(data.modelVersion || ""),
      overallBand: data.overallBand,
      criteriaScores: Object.fromEntries(CRITERIA_KEYS.map((key) => [key, scores[key]])),
      rawScores: data.rawScores && typeof data.rawScores === "object" ? data.rawScores : {},
      features: data.features && typeof data.features === "object" ? data.features : {},
      latencyMs: Number.isFinite(Number(data.latencyMs)) ? Number(data.latencyMs) : Date.now() - startedAt,
    };
  } catch (error) {
    if (error?.name === "AbortError") {
      throw new Error(`Scoring service did not answer within ${getTimeoutMs()} ms.`);
    }
    throw error;
  } finally {
    clearTimeout(timer);
  }
}

/** Never throws: returns the result with status "completed", or status "failed" and the reason. */
async function runLocalModel({ question, essayText }) {
  try {
    const result = await scoreWithLocalModel({ question, essayText });
    return { status: "completed", error: "", ...result };
  } catch (error) {
    return {
      status: "failed",
      error: String(error?.message || "Local model failed.").slice(0, 240),
      modelVersion: "",
      overallBand: null,
      criteriaScores: {},
      rawScores: {},
      features: {},
      latencyMs: 0,
    };
  }
}

/**
 * Aven already detects essays that do not answer the question (detectTask2TopicMismatch). The model cannot see that,
 * so the same caps are applied to the model's scores: Task Response 4.0/4.5 and overall 5.0/5.5 at most.
 */
function capScoresForTopicMismatch(local, mismatchInfo) {
  const criteriaScores = { ...local.criteriaScores };
  let overallBand = local.overallBand;

  if (mismatchInfo?.isMismatch) {
    const severe = mismatchInfo.severity === "severe";
    criteriaScores.taskResponse = Math.min(criteriaScores.taskResponse, severe ? 4.0 : 4.5);
    overallBand = Math.min(overallBand, severe ? 5.0 : 5.5);
  }

  return { overallBand, criteriaScores };
}

module.exports = {
  getScoringMode,
  scoreWithLocalModel,
  runLocalModel,
  capScoresForTopicMismatch,
};
