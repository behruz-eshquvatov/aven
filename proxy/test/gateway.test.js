/**
 * Automated Verification Suite for IELTS Reverse Proxy Gateway
 * Strangler-Fig Routing Architecture (Phase 7.2.4 Method-Aware Hardening)
 */

const { test, describe, before, after } = require("node:test");
const assert = require("node:assert");
const http = require("node:http");
const { createProxyServer } = require("../gateway");

describe("Reverse Proxy Gateway Verification Suite", () => {
  let mockExpressServer;
  let mockFastApiServer;
  let proxyServer;

  let expressPort;
  let fastApiPort;
  let proxyPort;

  const capturedRequests = {
    express: [],
    fastapi: [],
  };

  before(async () => {
    // 1. Start Mock Express Server
    mockExpressServer = http.createServer((req, res) => {
      let body = "";
      req.on("data", (chunk) => {
        body += chunk;
      });
      req.on("end", () => {
        capturedRequests.express.push({
          method: req.method,
          url: req.url,
          headers: req.headers,
          body,
        });

        // Custom endpoint behaviors
        if (req.url === "/api/v1/auth/login") {
          res.writeHead(200, {
            "Content-Type": "application/json",
            "Set-Cookie": "refreshToken=mock-refresh-token-123; HttpOnly; SameSite=Strict; Path=/api/v1/auth",
          });
          res.end(JSON.stringify({ accessToken: "mock-access-token-abc", user: { id: "u1" } }));
          return;
        }

        if (req.url === "/api/v1/system/health") {
          res.writeHead(200, { "Content-Type": "application/json" });
          res.end(JSON.stringify({ status: "ok", backend: "express" }));
          return;
        }

        if (req.url === "/api/v1/writing-task1/analyses" && req.method === "POST") {
          res.writeHead(201, { "Content-Type": "application/json" });
          res.end(
            JSON.stringify({
              analysis: { id: "express-a1", status: "completed", overallBand: 7.5 },
              backend: "express",
            })
          );
          return;
        }

        res.writeHead(200, { "Content-Type": "application/json" });
        res.end(JSON.stringify({ backend: "express", url: req.url, method: req.method }));
      });
    });

    await new Promise((resolve) => {
      mockExpressServer.listen(0, "127.0.0.1", () => {
        expressPort = mockExpressServer.address().port;
        resolve();
      });
    });

    // 2. Start Mock FastAPI Server
    mockFastApiServer = http.createServer((req, res) => {
      let body = "";
      req.on("data", (chunk) => {
        body += chunk;
      });
      req.on("end", () => {
        capturedRequests.fastapi.push({
          method: req.method,
          url: req.url,
          headers: req.headers,
          body,
        });

        if (req.url === "/api/v1/system/health") {
          res.writeHead(200, { "Content-Type": "application/json" });
          res.end(JSON.stringify({ status: "healthy", backend: "fastapi" }));
          return;
        }

        if (req.url.startsWith("/api/v1/writing-task1/items")) {
          res.writeHead(200, {
            "Content-Type": "application/json",
            "Cache-Control": "public, max-age=300",
          });
          res.end(JSON.stringify({ items: [{ id: "t1-item-1", title: "Bar Chart" }], total: 1 }));
          return;
        }

        if (req.url.startsWith("/api/v1/writing-task2/structure")) {
          res.writeHead(200, {
            "Content-Type": "application/json",
          });
          res.end(JSON.stringify({ structure: { title: "Band 9 Structure" }, backend: "fastapi" }));
          return;
        }

        if (req.url.startsWith("/api/v1/writing-task2-opinion/essay-123")) {
          res.writeHead(200, {
            "Content-Type": "application/json",
          });
          res.end(JSON.stringify({ prompt: { id: "essay-123" }, item: { id: "essay-123" } }));
          return;
        }

        res.writeHead(200, { "Content-Type": "application/json" });
        res.end(JSON.stringify({ backend: "fastapi", url: req.url, method: req.method }));
      });
    });

    await new Promise((resolve) => {
      mockFastApiServer.listen(0, "127.0.0.1", () => {
        fastApiPort = mockFastApiServer.address().port;
        resolve();
      });
    });

    // 3. Start Proxy Gateway
    proxyServer = createProxyServer({
      expressUpstream: `http://127.0.0.1:${expressPort}`,
      fastapiUpstream: `http://127.0.0.1:${fastApiPort}`,
      pilotWritingTarget: "fastapi",
      timeoutMs: 1500,
      adminSecret: "test-secret-key",
    });

    await new Promise((resolve) => {
      proxyServer.listen(0, "127.0.0.1", () => {
        proxyPort = proxyServer.address().port;
        resolve();
      });
    });
  });

  after(async () => {
    await new Promise((resolve) => proxyServer.close(resolve));
    await new Promise((resolve) => mockExpressServer.close(resolve));
    await new Promise((resolve) => mockFastApiServer.close(resolve));
  });

  /**
   * Helper function to execute HTTP requests to the proxy
   */
  function makeProxyRequest({ path, method = "GET", headers = {}, body = null }) {
    return new Promise((resolve, reject) => {
      const req = http.request(
        {
          hostname: "127.0.0.1",
          port: proxyPort,
          path,
          method,
          headers,
        },
        (res) => {
          let data = "";
          res.on("data", (chunk) => {
            data += chunk;
          });
          res.on("end", () => {
            let json = null;
            try {
              json = JSON.parse(data);
            } catch {
              json = data;
            }
            resolve({
              statusCode: res.statusCode,
              headers: res.headers,
              body: json,
              rawBody: data,
            });
          });
        }
      );

      req.on("error", reject);

      if (body) {
        req.write(typeof body === "string" ? body : JSON.stringify(body));
      }
      req.end();
    });
  }

  // ---------------------------------------------------------------------------
  // Core Functional & Security Tests
  // ---------------------------------------------------------------------------

  test("1. Health Aggregation: /health returns combined proxy and upstream status", async () => {
    const res = await makeProxyRequest({ path: "/health" });
    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.body.status, "healthy");
    assert.strictEqual(res.body.proxy, "running");
    assert.strictEqual(res.body.upstreams.express.reachable, true);
    assert.strictEqual(res.body.upstreams.fastapi.reachable, true);
    assert.ok(res.headers["x-request-id"]);
  });

  test("2. Routing to Express: /api/v1/auth/login routes to Express and preserves Set-Cookie", async () => {
    const res = await makeProxyRequest({
      path: "/api/v1/auth/login",
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: { email: "student@test.com", password: "Password123!" },
    });

    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.headers["x-upstream-service"], "express");
    assert.ok(res.headers["set-cookie"]);
    assert.match(res.headers["set-cookie"][0], /refreshToken=mock-refresh-token-123/);
    assert.strictEqual(res.body.accessToken, "mock-access-token-abc");
  });

  test("3. Routing to Express: unmigrated /api/v1/students routes to Express by default", async () => {
    const res = await makeProxyRequest({ path: "/api/v1/students" });
    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.headers["x-upstream-service"], "express");
    assert.strictEqual(res.body.backend, "express");
  });

  test("4. Pilot Route to FastAPI: /api/v1/writing-task1/items routes to FastAPI with query params", async () => {
    const res = await makeProxyRequest({
      path: "/api/v1/writing-task1/items?page=1&limit=20&status=published",
    });

    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.headers["x-upstream-service"], "fastapi");
    assert.strictEqual(res.body.total, 1);
    assert.strictEqual(res.body.items[0].id, "t1-item-1");

    const lastFastApiReq = capturedRequests.fastapi[capturedRequests.fastapi.length - 1];
    assert.strictEqual(
      lastFastApiReq.url,
      "/api/v1/writing-task1/items?page=1&limit=20&status=published"
    );
  });

  test("5. Persistence Safety: Writing Task 1 submission /analyses routes to Express", async () => {
    const payload = {
      essay: "Sample IELTS Task 1 analysis essay text...",
      taskItemId: "t1-item-1",
    };

    const res = await makeProxyRequest({
      path: "/api/v1/writing-task1/analyses",
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: "Bearer mock-access-token-abc",
        "X-Custom-Client-Header": "IeltsClient/2.0",
      },
      body: payload,
    });

    assert.strictEqual(res.statusCode, 201);
    assert.strictEqual(res.headers["x-upstream-service"], "express");
    assert.strictEqual(res.body.backend, "express");
    assert.strictEqual(res.body.analysis.overallBand, 7.5);
  });

  test("6. Pilot Route: Writing Task 2 Opinion prompt GET routes to FastAPI", async () => {
    const res = await makeProxyRequest({
      path: "/api/v1/writing-task2-opinion/essay-123",
    });

    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.headers["x-upstream-service"], "fastapi");
    assert.strictEqual(res.body.prompt.id, "essay-123");
    assert.strictEqual(res.body.item.id, "essay-123");
  });

  test("7. Correlation ID: incoming X-Request-ID is preserved and echoed", async () => {
    const customReqId = "custom-corr-id-12345-abcdef";
    const res = await makeProxyRequest({
      path: "/api/v1/writing-task2/items",
      headers: { "X-Request-ID": customReqId },
    });

    assert.strictEqual(res.headers["x-request-id"], customReqId);
    const lastFastApiReq = capturedRequests.fastapi[capturedRequests.fastapi.length - 1];
    assert.strictEqual(lastFastApiReq.headers["x-request-id"], customReqId);
  });

  test("8. Dynamic Rollback: instant switch of pilot to Express via /proxy/config", async () => {
    let res = await makeProxyRequest({ path: "/api/v1/writing-task1/items" });
    assert.strictEqual(res.headers["x-upstream-service"], "fastapi");

    const configRes = await makeProxyRequest({
      path: "/proxy/config",
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: "Bearer test-secret-key",
      },
      body: { pilotWritingTarget: "express" },
    });
    assert.strictEqual(configRes.statusCode, 200);
    assert.strictEqual(configRes.body.state.pilotWritingTarget, "express");

    res = await makeProxyRequest({ path: "/api/v1/writing-task1/items" });
    assert.strictEqual(res.headers["x-upstream-service"], "express");
    assert.strictEqual(res.body.backend, "express");

    await makeProxyRequest({
      path: "/proxy/config",
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: "Bearer test-secret-key",
      },
      body: { pilotWritingTarget: "fastapi" },
    });

    res = await makeProxyRequest({ path: "/api/v1/writing-task1/items" });
    assert.strictEqual(res.headers["x-upstream-service"], "fastapi");
  });

  test("9. Security: Unauthorized GET to /proxy/config is rejected", async () => {
    const res = await makeProxyRequest({ path: "/proxy/config" });
    assert.strictEqual(res.statusCode, 403);
  });

  test("10. Security: Authorized GET to /proxy/config returns sanitized state without leaking URLs", async () => {
    const res = await makeProxyRequest({
      path: "/proxy/config",
      headers: { Authorization: "Bearer test-secret-key" },
    });
    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.body.state.pilotWritingTarget, "fastapi");
    assert.strictEqual(res.body.state.expressUpstream, undefined);
    assert.strictEqual(res.body.state.fastapiUpstream, undefined);
  });

  test("11. Security: POST /proxy/config validates timeoutMs range (1000 - 60000 ms)", async () => {
    const lowRes = await makeProxyRequest({
      path: "/proxy/config",
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: "Bearer test-secret-key" },
      body: { timeoutMs: 500 },
    });
    assert.strictEqual(lowRes.statusCode, 400);

    const validRes = await makeProxyRequest({
      path: "/proxy/config",
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: "Bearer test-secret-key" },
      body: { timeoutMs: 5000 },
    });
    assert.strictEqual(validRes.statusCode, 200);
    assert.strictEqual(validRes.body.state.timeoutMs, 5000);
  });

  test("12. Security: Production fail-closed when PROXY_ADMIN_SECRET is default", () => {
    const prevEnv = process.env.NODE_ENV;
    process.env.NODE_ENV = "production";
    try {
      assert.throws(
        () => {
          createProxyServer({ adminSecret: "proxy-admin-secret-dev" });
        },
        /SECURITY FAULT/
      );
    } finally {
      process.env.NODE_ENV = prevEnv;
    }
  });

  test("13. Error Handling: 502 Bad Gateway when upstream is unavailable", async () => {
    proxyServer.state.fastapiUpstream = "http://127.0.0.1:59999";

    const res = await makeProxyRequest({ path: "/api/v1/writing-task1/items" });
    assert.strictEqual(res.statusCode, 502);
    assert.strictEqual(res.body.error.code, "BAD_GATEWAY");
    assert.strictEqual(res.body.error.service, "fastapi");
    assert.ok(res.body.error.requestId);

    proxyServer.state.fastapiUpstream = `http://127.0.0.1:${fastApiPort}`;
  });

  // ---------------------------------------------------------------------------
  // Phase 7.2.4 Method-Aware Routing & Boundary Hardening Tests
  // ---------------------------------------------------------------------------

  test("14. Method-Aware: Approved structure GET routes to FastAPI", async () => {
    const res = await makeProxyRequest({
      path: "/api/v1/writing-task2/structure",
      method: "GET",
    });
    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.headers["x-upstream-service"], "fastapi");
    assert.strictEqual(res.body.backend, "fastapi");
  });

  test("15. Method-Aware: Catalog POST falls back to Express (write safety)", async () => {
    const res = await makeProxyRequest({
      path: "/api/v1/writing-task1/items",
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: { title: "Unapproved Write Attempt" },
    });
    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.headers["x-upstream-service"], "express");
    assert.strictEqual(res.body.backend, "express");
    assert.strictEqual(res.body.method, "POST");
  });

  test("16. Method-Aware: Catalog PUT falls back to Express (write safety)", async () => {
    const res = await makeProxyRequest({
      path: "/api/v1/writing-task1/items/item-123",
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: { title: "Updated Title" },
    });
    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.headers["x-upstream-service"], "express");
    assert.strictEqual(res.body.backend, "express");
    assert.strictEqual(res.body.method, "PUT");
  });

  test("17. Method-Aware: Catalog PATCH falls back to Express (write safety)", async () => {
    const res = await makeProxyRequest({
      path: "/api/v1/writing-task2/items/item-456",
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: { status: "draft" },
    });
    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.headers["x-upstream-service"], "express");
    assert.strictEqual(res.body.backend, "express");
    assert.strictEqual(res.body.method, "PATCH");
  });

  test("18. Method-Aware: Catalog DELETE falls back to Express (write safety)", async () => {
    const res = await makeProxyRequest({
      path: "/api/v1/writing-task2-opinion/essay-123",
      method: "DELETE",
    });
    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.headers["x-upstream-service"], "express");
    assert.strictEqual(res.body.backend, "express");
    assert.strictEqual(res.body.method, "DELETE");
  });

  test("19. Persistence Safety: Task 2 submission POST routes to Express", async () => {
    const res = await makeProxyRequest({
      path: "/api/v1/writing-task2/analyses",
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: { essay: "Task 2 essay..." },
    });
    assert.strictEqual(res.headers["x-upstream-service"], "express");
    assert.strictEqual(res.body.backend, "express");
  });

  test("20. Persistence Safety: Task 1 analysis retrieval GET routes to Express", async () => {
    const res = await makeProxyRequest({
      path: "/api/v1/writing-task1/analyses/analysis-789",
      method: "GET",
    });
    assert.strictEqual(res.headers["x-upstream-service"], "express");
    assert.strictEqual(res.body.backend, "express");
  });

  test("21. Persistence Safety: Task 2 analysis retrieval GET routes to Express", async () => {
    const res = await makeProxyRequest({
      path: "/api/v1/writing-task2/analyses/analysis-999",
      method: "GET",
    });
    assert.strictEqual(res.headers["x-upstream-service"], "express");
    assert.strictEqual(res.body.backend, "express");
  });

  test("22. Route Isolation: Unrecognized Writing route /writing-task3/items routes to Express", async () => {
    const res = await makeProxyRequest({
      path: "/api/v1/writing-task3/items",
      method: "GET",
    });
    assert.strictEqual(res.headers["x-upstream-service"], "express");
    assert.strictEqual(res.body.backend, "express");
  });

  test("23. Route Isolation: Similar-looking path /writing-center routes to Express", async () => {
    const res = await makeProxyRequest({
      path: "/api/v1/writing-center",
      method: "GET",
    });
    assert.strictEqual(res.headers["x-upstream-service"], "express");
    assert.strictEqual(res.body.backend, "express");
  });

  test("24. Trailing Slash: Trailing slash on catalog route /writing-task1/items/ routes to FastAPI", async () => {
    const res = await makeProxyRequest({
      path: "/api/v1/writing-task1/items/",
      method: "GET",
    });
    assert.strictEqual(res.headers["x-upstream-service"], "fastapi");
  });

  test("25. Path Traversal Safety: /writing-task1/items/..%2fadmin safely routes to Express", async () => {
    const res = await makeProxyRequest({
      path: "/api/v1/writing-task1/items/..%2fadmin",
      method: "GET",
    });
    assert.strictEqual(res.headers["x-upstream-service"], "express");
    assert.strictEqual(res.body.backend, "express");
  });

  test("26. Malformed Encoding Safety: Invalid percent encoding safely falls back to Express", async () => {
    const res = await makeProxyRequest({
      path: "/api/v1/%999/items",
      method: "GET",
    });
    assert.strictEqual(res.headers["x-upstream-service"], "express");
    assert.strictEqual(res.body.backend, "express");
  });

  test("27. Examination Safety: Unapproved write POST /examinations/sessions falls back to Express", async () => {
    const res = await makeProxyRequest({
      path: "/api/v1/examinations/sessions",
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: { candidateId: "c1" },
    });
    assert.strictEqual(res.headers["x-upstream-service"], "express");
    assert.strictEqual(res.body.backend, "express");
  });

  test("27b. Examination Allowlist: Approved GET /examinations/audio/:id routes to FastAPI", async () => {
    const res = await makeProxyRequest({
      path: "/api/v1/examinations/audio/audio-sample-123",
      method: "GET",
    });
    assert.strictEqual(res.headers["x-upstream-service"], "fastapi");
    assert.strictEqual(res.body.backend, "fastapi");
  });

  test("27c. Examination Allowlist: Approved GET /examinations/attempts/active routes to FastAPI", async () => {
    const res = await makeProxyRequest({
      path: "/api/v1/examinations/attempts/active?testId=test-123",
      method: "GET",
    });
    assert.strictEqual(res.headers["x-upstream-service"], "fastapi");
    assert.strictEqual(res.body.backend, "fastapi");
  });

  test("27d. Examination Allowlist: Approved GET /examinations/attempts/:id/result routes to FastAPI", async () => {
    const res = await makeProxyRequest({
      path: "/api/v1/examinations/attempts/att-456/result",
      method: "GET",
    });
    assert.strictEqual(res.headers["x-upstream-service"], "fastapi");
    assert.strictEqual(res.body.backend, "fastapi");
  });

  test("27e. Examination Method Guard: Unapproved write POST on approved audio path falls back to Express", async () => {
    const res = await makeProxyRequest({
      path: "/api/v1/examinations/audio/audio-sample-123",
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: { audioData: "unapproved" },
    });
    assert.strictEqual(res.headers["x-upstream-service"], "express");
    assert.strictEqual(res.body.backend, "express");
  });

  test("27f. Examination Persistence Protection: POST /examinations/attempts/start strictly falls back to Express", async () => {
    const res = await makeProxyRequest({
      path: "/api/v1/examinations/attempts/start",
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: { testId: "test-789", section: "listening" },
    });
    assert.strictEqual(res.headers["x-upstream-service"], "express");
    assert.strictEqual(res.body.backend, "express");
  });

  test("27g. Examination Persistence Protection: PUT /examinations/attempts/:id/answers strictly falls back to Express", async () => {
    const res = await makeProxyRequest({
      path: "/api/v1/examinations/attempts/att-123/answers",
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: { answers: { q1: "A" } },
    });
    assert.strictEqual(res.headers["x-upstream-service"], "express");
    assert.strictEqual(res.body.backend, "express");
  });

  test("27h. Examination Persistence Protection: POST /examinations/attempts/:id/submit strictly falls back to Express", async () => {
    const res = await makeProxyRequest({
      path: "/api/v1/examinations/attempts/att-123/submit",
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: { submitReason: "time_expired" },
    });
    assert.strictEqual(res.headers["x-upstream-service"], "express");
    assert.strictEqual(res.body.backend, "express");
  });

  test("27i. Examination Route Isolation: Unknown subpath GET /examinations/unknown/path falls back to Express", async () => {
    const res = await makeProxyRequest({
      path: "/api/v1/examinations/unknown/path",
      method: "GET",
    });
    assert.strictEqual(res.headers["x-upstream-service"], "express");
    assert.strictEqual(res.body.backend, "express");
  });

  test("27j. Examination Route Isolation: Unrelated path /examinations-fake falls back to Express", async () => {
    const res = await makeProxyRequest({
      path: "/api/v1/examinations-fake/test",
      method: "GET",
    });
    assert.strictEqual(res.headers["x-upstream-service"], "express");
    assert.strictEqual(res.body.backend, "express");
  });

  test("27k. Examination Rollback Guard: Dynamic rollback disables examination routes to FastAPI", async () => {
    // 1. Confirm approved route goes to FastAPI initially
    let res = await makeProxyRequest({
      path: "/api/v1/examinations/audio/aud-rollback-test",
      method: "GET",
    });
    assert.strictEqual(res.headers["x-upstream-service"], "fastapi");

    // 2. Trigger rollback via /proxy/config using pilotExaminationsTarget
    const configRes = await makeProxyRequest({
      path: "/proxy/config",
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: "Bearer test-secret-key",
      },
      body: { pilotExaminationsTarget: "express" },
    });
    assert.strictEqual(configRes.statusCode, 200);
    assert.strictEqual(configRes.body.state.pilotExaminationsTarget, "express");

    // 3. Confirm approved route now falls back to Express
    res = await makeProxyRequest({
      path: "/api/v1/examinations/audio/aud-rollback-test",
      method: "GET",
    });
    assert.strictEqual(res.headers["x-upstream-service"], "express");
    assert.strictEqual(res.body.backend, "express");

    // 4. Restore pilot
    await makeProxyRequest({
      path: "/proxy/config",
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: "Bearer test-secret-key",
      },
      body: { pilotExaminationsTarget: "fastapi" },
    });

    res = await makeProxyRequest({
      path: "/api/v1/examinations/audio/aud-rollback-test",
      method: "GET",
    });
    assert.strictEqual(res.headers["x-upstream-service"], "fastapi");
  });

  test("27l. Examination General Rollback Guard: Setting pilotWritingTarget to express disables examination routes", async () => {
    // 1. Confirm approved route goes to FastAPI
    let res = await makeProxyRequest({
      path: "/api/v1/examinations/audio/aud-gen-rollback",
      method: "GET",
    });
    assert.strictEqual(res.headers["x-upstream-service"], "fastapi");

    // 2. Trigger general rollback via pilotWritingTarget
    await makeProxyRequest({
      path: "/proxy/config",
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: "Bearer test-secret-key",
      },
      body: { pilotWritingTarget: "express" },
    });

    // 3. Confirm approved route falls back to Express
    res = await makeProxyRequest({
      path: "/api/v1/examinations/audio/aud-gen-rollback",
      method: "GET",
    });
    assert.strictEqual(res.headers["x-upstream-service"], "express");
    assert.strictEqual(res.body.backend, "express");

    // 4. Restore pilot
    await makeProxyRequest({
      path: "/proxy/config",
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: "Bearer test-secret-key",
      },
      body: { pilotWritingTarget: "fastapi" },
    });

    res = await makeProxyRequest({
      path: "/api/v1/examinations/audio/aud-gen-rollback",
      method: "GET",
    });
    assert.strictEqual(res.headers["x-upstream-service"], "fastapi");
  });

  test("28. System Info: GET /system/info routes to FastAPI; POST falls back to Express", async () => {
    const getRes = await makeProxyRequest({
      path: "/api/v1/system/info",
      method: "GET",
    });
    assert.strictEqual(getRes.headers["x-upstream-service"], "fastapi");

    const postRes = await makeProxyRequest({
      path: "/api/v1/system/info",
      method: "POST",
    });
    assert.strictEqual(postRes.headers["x-upstream-service"], "express");
  });

  // ---------------------------------------------------------------------------
  // Phase 7.2.6-T Gateway Production Secret Guard & ENVIRONMENT Alignment Tests
  // ---------------------------------------------------------------------------

  test("29. Security: Production fail-closed when PROXY_ADMIN_SECRET is missing under NODE_ENV=production", () => {
    const prevEnv = process.env.NODE_ENV;
    process.env.NODE_ENV = "production";
    try {
      assert.throws(
        () => {
          createProxyServer({ adminSecret: "" });
        },
        /SECURITY FAULT/
      );
    } finally {
      process.env.NODE_ENV = prevEnv;
    }
  });

  test("30. Security: Production fail-closed when signaled via ENVIRONMENT=production with default secret", () => {
    const prevEnv = process.env.ENVIRONMENT;
    process.env.ENVIRONMENT = "production";
    try {
      assert.throws(
        () => {
          createProxyServer({ adminSecret: "proxy-admin-secret-dev" });
        },
        /SECURITY FAULT/
      );
    } finally {
      process.env.ENVIRONMENT = prevEnv;
    }
  });

  test("31. Security: Production fail-closed when signaled via ENVIRONMENT=production with missing secret", () => {
    const prevEnv = process.env.ENVIRONMENT;
    process.env.ENVIRONMENT = "production";
    try {
      assert.throws(
        () => {
          createProxyServer({ adminSecret: "" });
        },
        /SECURITY FAULT/
      );
    } finally {
      process.env.ENVIRONMENT = prevEnv;
    }
  });

  test("32. Security: Production startup succeeds with valid non-default secret under ENVIRONMENT=production", () => {
    const prevEnv = process.env.ENVIRONMENT;
    process.env.ENVIRONMENT = "production";
    try {
      const srv = createProxyServer({ adminSecret: "custom-production-secret-12345" });
      assert.ok(srv);
      assert.strictEqual(srv.state.pilotWritingTarget, "fastapi");
    } finally {
      process.env.ENVIRONMENT = prevEnv;
    }
  });

  test("33. Security: Development permits default secret", () => {
    const prevNodeEnv = process.env.NODE_ENV;
    const prevEnv = process.env.ENVIRONMENT;
    process.env.NODE_ENV = "development";
    process.env.ENVIRONMENT = "development";
    try {
      const srv = createProxyServer({ adminSecret: "proxy-admin-secret-dev" });
      assert.ok(srv);
    } finally {
      process.env.NODE_ENV = prevNodeEnv;
      process.env.ENVIRONMENT = prevEnv;
    }
  });

  test("student results cutover is off by default and invalid startup values stay on Express", () => {
    const server = createProxyServer({ studentResultsTarget: "invalid", adminSecret: "test-secret-key" });
    assert.strictEqual(server.state.studentResultsTarget, "express");
    assert.strictEqual(server.resolveUpstream("/api/v1/students/me/results").serviceName, "express");
  });

  test("student results cutover switches the nine GET routes and rolls back independently", async () => {
    const prefix = "/api/v1/students/me";
    const group = encodeURIComponent("listening_question_task::listening_part::book/test::part:2");
    const reads = [
      `${prefix}/task-attempts?limit=2`,
      `${prefix}/task-attempts/recent-completed`,
      `${prefix}/daily-tasks/recent-completed`,
      `${prefix}/results`,
      `${prefix}/results/history`,
      `${prefix}/results/task-detail`,
      `${prefix}/results/${group}/attempts?sort=asc`,
      `${prefix}/results/${group}/attempts/attempt-1`,
      `${prefix}/results/${group}/writing-redirect?attemptRef=attempt-1`,
    ];
    const checksOutsideCutover = [
      { path: reads[0], method: "HEAD" },
      { path: reads[3], method: "PATCH" },
      { path: `${prefix}/daily-tasks/attempts`, method: "POST" },
      { path: `${prefix}/results/${group}/unknown` },
      { path: `${prefix}/results/${group}/attempts/encoded%2Fref` },
      { path: `${prefix}/results/${group}/attempts/attempt-1/extra` },
      { path: `${prefix}/results/` },
      { path: "/api/v1/students/another/results" },
      { path: "/api/v1/auth/me" },
    ];
    const configHeaders = {
      Authorization: "Bearer test-secret-key",
      "Content-Type": "application/json",
    };
    const updateConfig = (body, headers = configHeaders) =>
      makeProxyRequest({ path: "/proxy/config", method: "POST", headers, body });
    const initial = await makeProxyRequest({ path: reads[0] });
    assert.strictEqual(initial.headers["x-upstream-service"], "express");
    assert.strictEqual((await updateConfig({ studentResultsTarget: "fastapi" }, {})).statusCode, 403);
    assert.strictEqual((await updateConfig({ studentResultsTarget: "invalid" })).statusCode, 400);
    assert.strictEqual(
      (await updateConfig({ studentResultsTarget: "fastapi", timeoutMs: 3 })).statusCode,
      400,
    );
    assert.strictEqual((await makeProxyRequest({ path: reads[0] })).headers["x-upstream-service"], "express");

    try {
      const enabled = await updateConfig({ studentResultsTarget: "fastapi", pilotWritingTarget: "express" });
      assert.strictEqual(enabled.statusCode, 200);
      assert.strictEqual(enabled.body.state.studentResultsTarget, "fastapi");
      for (const path of reads) {
        const response = await makeProxyRequest({ path, headers: { Authorization: "Bearer student-fixture" } });
        assert.strictEqual(response.headers["x-upstream-service"], "fastapi", path);
        assert.strictEqual(response.body.url, path);
        assert.strictEqual(capturedRequests.fastapi.at(-1).headers.authorization, "Bearer student-fixture");
      }
      for (const request of checksOutsideCutover) {
        const response = await makeProxyRequest(request);
        assert.strictEqual(response.headers["x-upstream-service"], "express", request.path);
      }
      const health = await makeProxyRequest({ path: "/health" });
      assert.strictEqual(health.body.routing.studentResultsTarget, "fastapi");
      const rolledBack = await updateConfig({ studentResultsTarget: "express" });
      assert.strictEqual(rolledBack.body.state.studentResultsTarget, "express");
      assert.strictEqual(rolledBack.body.state.pilotWritingTarget, "express");
      for (const path of reads) {
        assert.strictEqual((await makeProxyRequest({ path })).headers["x-upstream-service"], "express", path);
      }
    } finally {
      await updateConfig({ studentResultsTarget: "express", pilotWritingTarget: "fastapi" });
    }
  });
});
