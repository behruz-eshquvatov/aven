const assert = require("assert");
const W = require("./models/writingTask2AnalysisModel");
const base = { question: "Q?", essayText: "Some essay text here." };
let d = new W(base);
assert.equal(d.validateSync(), undefined); assert.equal(d.localModel, undefined); assert.equal(d.scoreSource, "ai");
console.log("  ok. a document without model scores is valid (old documents keep working); scoreSource defaults to 'ai'");
d = new W({ ...base, scoreSource: "model",
  aiScores: { overallBand: 5.5, criteriaScores: { taskResponse: 5.5 } },
  localModel: { status: "completed", modelVersion: "v1", overallBand: 7, criteriaScores: { taskResponse: 7, coherenceCohesion: 7, lexicalResource: 6.5, grammaticalRangeAccuracy: 7 },
                rawScores: { taskResponse: 6.91 }, features: { essay_word_count: 280, mtld: 80.92 }, latencyMs: 900 } });
assert.equal(d.validateSync(), undefined); const o = d.toObject();
assert.equal(o.localModel.criteriaScores.lexicalResource, 6.5); assert.equal(o.localModel.features.mtld, 80.92); assert.equal(o.aiScores.overallBand, 5.5);
console.log("  ok. a document with localModel, features and aiScores validates and keeps its values");
d = new W({ ...base, localModel: { status: "completed", overallBand: 11 } });
assert.ok(d.validateSync(), "band 11 must be rejected"); console.log("  ok. a band above 9 is rejected");
d = new W({ ...base, localModel: { status: "failed", error: "service down" } });
assert.equal(d.validateSync(), undefined); console.log("  ok. a failed model result (no scores) is valid");
