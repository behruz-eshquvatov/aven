// Tests the Aven server integration WITHOUT MongoDB or OpenRouter: the database model and the AI call are replaced by
// stand-ins, everything else (controller, localScoringService, Aven's topic-mismatch rule, the real HTTP call) is real.
const http = require("http");
const Module = require("module");
const assert = require("assert");
const path = require("path");

const mock = { mode: "ok", delayMs: 0, calls: 0, lastBody: null };
const server = http.createServer((req, res) => {
  let body = "";
  req.on("data", (c) => (body += c));
  req.on("end", () => {
    mock.calls += 1;
    mock.lastBody = body ? JSON.parse(body) : null;
    const reply = () => {
      if (mock.mode === "bad_format") { res.writeHead(200, { "Content-Type": "application/json" }); return res.end(JSON.stringify({ overallBand: 6 })); }
      if (mock.mode === "http_500") { res.writeHead(500); return res.end("boom"); }
      res.writeHead(200, { "Content-Type": "application/json" });
      res.end(JSON.stringify({
        modelVersion: "test-v1", overallBand: 7.0,
        criteriaScores: { taskResponse: 7.0, coherenceCohesion: 7.0, lexicalResource: 6.5, grammaticalRangeAccuracy: 7.0 },
        rawScores: { taskResponse: 6.9 }, features: { essay_word_count: 280 }, latencyMs: 900,
      }));
    };
    mock.delayMs ? setTimeout(reply, mock.delayMs) : reply();
  });
});

// ---- stand-ins for the database model and the OpenRouter call
let aiShouldFail = false;
let lastDoc = null;
const fakeAiResult = () => ({
  model: "openai/gpt-4.1-mini",
  normalized: {
    overallBand: 5.5,
    criteriaScores: { taskResponse: 5.5, coherenceCohesion: 5.5, lexicalResource: 5.5, grammaticalRangeAccuracy: 5.5 },
    criteriaFeedback: { taskResponse: "tr" }, summary: "s", strengths: ["a"], weaknesses: ["b"], suggestions: ["c"],
    diagnosis: {}, detections: [], rawAiPayload: {},
  },
});
const svcDir = path.join(__dirname, "services");
const realAi = require(path.join(svcDir, "writingAiEvaluationService.js"));
const originalLoad = Module._load;
Module._load = function (request, parent, isMain) {
  if (request.endsWith("models/writingTask2AnalysisModel")) {
    return { create: async (data) => { const doc = { _id: "id1", ...data }; doc.save = async () => doc; lastDoc = doc; return doc; } };
  }
  if (request.endsWith("services/additionalTaskProgressService")) return { assertAdditionalTaskUnlocked: async () => {} };
  if (request.endsWith("services/writingAiEvaluationService")) {
    return {
      ...realAi,
      evaluateWritingEssay: async () => { if (aiShouldFail) { const e = new Error("OpenRouter down"); e.httpStatus = 502; throw e; } return fakeAiResult(); },
    };
  }
  return originalLoad.apply(this, arguments);
};
const controller = require("./controllers/writingTask2AnalysisController.js");

async function submit(essay, question) {
  const req = { body: { question, essayText: essay, setId: "t1" }, auth: { userId: "u1", email: "a@b.c" } };
  let out = {};
  const res = { status(c) { out.status = c; return this; }, json(b) { out.body = b; return this; } };
  await controller.createWritingTask2Analysis(req, res);
  return out;
}

const QUESTION = "Some people think that technology makes our lives easier and more comfortable. To what extent do you agree or disagree with this opinion about modern technology?";
const ON_TOPIC = "Technology has made modern life easier and more comfortable in many ways, and I agree with this opinion. ".repeat(6);
const OFF_TOPIC = "Yesterday I walked to the market and bought bread, cheese and apples from my favourite grandmother because she always smiles. ".repeat(6);

(async () => {
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  process.env.PYTHON_SERVICE_URL = `http://127.0.0.1:${server.address().port}`;
  let n = 0; const ok = (m) => console.log(`  ok ${++n}. ${m}`);

  // A. default mode "ai": the model is never called
  delete process.env.SCORING_MODE; mock.calls = 0;
  let r = await submit(ON_TOPIC, QUESTION);
  assert.equal(r.status, 201); assert.equal(mock.calls, 0); assert.equal(r.body.analysis.scoreSource, "ai"); assert.equal(r.body.analysis.localModel, null); assert.equal(r.body.analysis.overallBand, 5.5);
  ok("mode ai (default): local model NOT called, AI scores shown, nothing else changes");

  // B. shadow
  process.env.SCORING_MODE = "shadow"; mock.calls = 0; mock.mode = "ok";
  r = await submit(ON_TOPIC, QUESTION);
  assert.equal(mock.calls, 1); assert.equal(mock.lastBody.question, QUESTION); assert.equal(typeof mock.lastBody.essay, "string");
  assert.equal(r.body.analysis.scoreSource, "ai"); assert.equal(r.body.analysis.overallBand, 5.5);
  assert.equal(r.body.analysis.localModel.status, "completed"); assert.equal(r.body.analysis.localModel.overallBand, 7.0);
  ok("mode shadow: student sees AI scores (5.5); model scores (7.0) are saved in localModel");

  // C. model, on topic
  process.env.SCORING_MODE = "model";
  r = await submit(ON_TOPIC, QUESTION);
  assert.equal(r.body.analysis.scoreSource, "model"); assert.equal(r.body.analysis.overallBand, 7.0); assert.equal(r.body.analysis.criteriaScores.lexicalResource, 6.5);
  ok("mode model: student sees the model's scores (7.0); OpenRouter feedback is kept");

  // D. model, off topic -> Aven's caps
  r = await submit(OFF_TOPIC, QUESTION);
  assert.equal(r.body.analysis.scoreSource, "model"); assert.ok(r.body.analysis.criteriaScores.taskResponse <= 4.5, "task cap"); assert.ok(r.body.analysis.overallBand <= 5.5, "overall cap");
  ok(`mode model + off-topic essay: Aven's mismatch caps applied (TR ${r.body.analysis.criteriaScores.taskResponse}, overall ${r.body.analysis.overallBand})`);

  // E. model service down -> fall back to AI
  const realUrl = process.env.PYTHON_SERVICE_URL; process.env.PYTHON_SERVICE_URL = "http://127.0.0.1:1";
  r = await submit(ON_TOPIC, QUESTION);
  assert.equal(r.status, 201); assert.equal(r.body.analysis.scoreSource, "ai"); assert.equal(r.body.analysis.overallBand, 5.5); assert.equal(r.body.analysis.localModel.status, "failed");
  ok("model service DOWN: AI scores used, failure saved, student still gets a result");
  process.env.PYTHON_SERVICE_URL = realUrl;

  // F. bad answers
  for (const m of ["bad_format", "http_500"]) {
    mock.mode = m; r = await submit(ON_TOPIC, QUESTION);
    assert.equal(r.body.analysis.scoreSource, "ai"); assert.equal(r.body.analysis.localModel.status, "failed");
  }
  ok("service returns wrong format / HTTP 500: handled, AI scores used");

  // G. timeout
  mock.mode = "ok"; mock.delayMs = 1500; process.env.LOCAL_MODEL_TIMEOUT_MS = "1000";
  const t0 = Date.now(); r = await submit(ON_TOPIC, QUESTION);
  assert.equal(r.body.analysis.localModel.status, "failed"); assert.match(lastDoc.localModel.error, /did not answer within/);
  assert.ok(Date.now() - t0 < 1400, "the request must not wait for the slow model longer than the timeout");
  ok("slow model: gives up after the 1 s timeout, essay still scored by AI, reason saved in MongoDB");
  mock.delayMs = 0; delete process.env.LOCAL_MODEL_TIMEOUT_MS;

  // H. AI fails but the model worked: result is "failed" like before, model result not lost
  aiShouldFail = true; r = await submit(ON_TOPIC, QUESTION);
  assert.equal(r.status, 502); assert.equal(r.body.analysis.status, "failed"); assert.equal(r.body.analysis.localModel.status, "completed");
  ok("OpenRouter fails: analysis stays 'failed' (old behaviour) but the model's scores are saved");
  aiShouldFail = false;

  // I. unknown mode value is treated as "ai"
  process.env.SCORING_MODE = "banana"; mock.calls = 0; r = await submit(ON_TOPIC, QUESTION);
  assert.equal(mock.calls, 0); ok("unknown SCORING_MODE value falls back to 'ai'");

  server.close(); console.log(`\nALL ${n} CONTROLLER TESTS PASSED`);
})().catch((e) => { console.error("FAILED:", e); process.exit(1); });
