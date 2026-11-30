/**
 * Reverse Proxy Gateway for IELTS Educational Modular Monolith
 * Strangler-Fig Routing Architecture (Phase 7.2)
 *
 * Routes inbound API traffic between Express.js (default legacy backend)
 * and FastAPI (new target modular monolith backend).
 *
 * Zero external dependencies — runs on Node.js 18+ standard library.
 */

const http = require("node:http");
const crypto = require("node:crypto");
const { URL } = require("node:url");

const STUDENT_RESULTS_READS = new Set([
  "/api/v1/students/me/task-attempts",
  "/api/v1/students/me/task-attempts/recent-completed",
  "/api/v1/students/me/daily-tasks/recent-completed",
  "/api/v1/students/me/results",
  "/api/v1/students/me/results/history",
  "/api/v1/students/me/results/task-detail",
]);
const STUDENT_RESULT_GROUP_READ =
  /^\/api\/v1\/students\/me\/results\/[^/]+\/(?:writing-redirect|attempts(?:\/([^/]+))?)$/;

function isStudentResultsRead(pathname) {
  if (STUDENT_RESULTS_READS.has(pathname)) {
    return true;
  }
  // Match the raw path so an encoded slash stays inside the group ID.
  // FastAPI's attempt-ref path parameter accepts one decoded segment.
  const group = STUDENT_RESULT_GROUP_READ.exec(pathname);
  return Boolean(group && (!group[1] || !/%2f/i.test(group[1])));
}

// Default configuration with environment variable overrides
const DEFAULT_CONFIG = {
  port: parseInt(process.env.PROXY_PORT || process.env.PORT || "8080", 10),
  host: process.env.PROXY_HOST || "0.0.0.0",
  expressUpstream: (process.env.EXPRESS_UPSTREAM_URL || "http://127.0.0.1:5000").replace(/\/+$/, ""),
  fastapiUpstream: (process.env.FASTAPI_UPSTREAM_URL || "http://127.0.0.1:8000").replace(/\/+$/, ""),
  pilotWritingTarget: (process.env.PILOT_WRITING_TARGET || "fastapi").toLowerCase(), // "fastapi" | "express"
  pilotExaminationsTarget: (process.env.PILOT_EXAMINATIONS_TARGET || "fastapi").toLowerCase(), // "fastapi" | "express"
  studentResultsTarget: process.env.STUDENT_RESULTS_TARGET?.trim().toLowerCase() === "fastapi"
    ? "fastapi"
    : "express",
  fullFastapiCutover: String(process.env.FULL_FASTAPI_CUTOVER || "").trim().toLowerCase() === "true",
  timeoutMs: parseInt(process.env.PROXY_TIMEOUT_MS || "30000", 10),
  adminSecret: process.env.PROXY_ADMIN_SECRET || "proxy-admin-secret-dev",
};

/**
 * Constant-time comparison for authentication tokens.
 * Computes SHA-256 digests first to ensure equal length buffers before comparison.
 *
 * @param {string} provided
 * @param {string} expected
 * @returns {boolean}
 */
function timingSafeTokenCheck(provided, expected) {
  if (!provided || !expected || typeof provided !== "string" || typeof expected !== "string") {
    return false;
  }
  const hashA = crypto.createHash("sha256").update(provided).digest();
  const hashB = crypto.createHash("sha256").update(expected).digest();
  return crypto.timingSafeEqual(hashA, hashB);
}

/**
 * Creates and configures the reverse proxy server instance.
 * @param {Partial<typeof DEFAULT_CONFIG>} customConfig
 * @returns {http.Server}
 */
function createProxyServer(customConfig = {}) {
  const config = { ...DEFAULT_CONFIG, ...customConfig };

  const isProduction =
    String(process.env.NODE_ENV || "").toLowerCase() === "production" ||
    String(process.env.ENVIRONMENT || "").toLowerCase() === "production";

  // Fail-closed validation for production
  if (isProduction && (!config.adminSecret || config.adminSecret === "proxy-admin-secret-dev")) {
    throw new Error("SECURITY FAULT: PROXY_ADMIN_SECRET must be explicitly set to a non-default value in production.");
  }

  // Runtime routing state (allows instant zero-downtime rollback)
  const state = {
    pilotWritingTarget: config.pilotWritingTarget,
    pilotExaminationsTarget: config.pilotExaminationsTarget,
    studentResultsTarget: config.studentResultsTarget === "fastapi" ? "fastapi" : "express",
    fullFastapiCutover: Boolean(config.fullFastapiCutover),
    expressUpstream: config.expressUpstream,
    fastapiUpstream: config.fastapiUpstream,
    timeoutMs: config.timeoutMs,
  };

  function routingState() {
    return {
      pilotWritingTarget: state.pilotWritingTarget,
      pilotExaminationsTarget: state.pilotExaminationsTarget,
      studentResultsTarget: state.studentResultsTarget,
    };
  }

  function publicConfig() {
    return { ...routingState(), timeoutMs: state.timeoutMs };
  }

  /**
   * Determine target upstream URL and service name for a given request path and HTTP method.
   * Prefix-specific routes take precedence over fallback routes.
   *
   * In Phase 7.2.4:
   * - Method-aware routing: Only approved GET and HEAD requests to the Writing catalog
   *   and prompt reading endpoints are eligible for FastAPI during the pilot.
   * - All write methods (POST, PUT, PATCH, DELETE) on Writing catalog paths fall back to
   *   Express to ensure write safety and prevent unapproved mutations reaching FastAPI.
   * - Essay Submission & Analysis routes: Strictly remain on Express for all methods
   *   to preserve database persistence compatibility and rollback safety.
   * - Auth routes: Strictly Express authoritative.
   * - Examination lifecycle: FastAPI exclusive.
   * - Fallback: Legacy Express backend.
   *
   * @param {string} pathname
   * @param {string} [method="GET"]
   * @returns {{ upstreamUrl: string, serviceName: string, isPilot: boolean }}
   */
  function resolveUpstream(pathname, method = "GET") {
    const normalizedMethod = String(method || "GET").trim().toUpperCase();
    const isApprovedReadMethod = normalizedMethod === "GET" || normalizedMethod === "HEAD";

    let decodedPath = pathname;
    try {
      decodedPath = decodeURIComponent(pathname);
    } catch {
      // Malformed URI encoding - safe fallback to Express
      return { upstreamUrl: state.expressUpstream, serviceName: "express", isPilot: false };
    }

    // Path traversal prevention: safe fallback to Express
    if (/\.\.(\/|$)/.test(decodedPath)) {
      return { upstreamUrl: state.expressUpstream, serviceName: "express", isPilot: false };
    }

    const normalized = decodedPath.toLowerCase();

    if (state.fullFastapiCutover) {
      return { upstreamUrl: state.fastapiUpstream, serviceName: "fastapi", isPilot: false };
    }

    // 1. Authentication (Strictly Express authoritative in Phase 7.1/7.2)
    if (/^\/api\/v1\/auth(\/.*)?$/.test(normalized)) {
      return { upstreamUrl: state.expressUpstream, serviceName: "express", isPilot: false };
    }

    // 2. Submission and Analysis Routes (Strictly Express authoritative for all methods)
    const isWritingSubmissionOrAnalysis =
      /^\/api\/v1\/writing-task1\/analyses(\/.*)?$/.test(normalized) ||
      /^\/api\/v1\/writing-task2\/analyses(\/.*)?$/.test(normalized) ||
      /^\/api\/v1\/writing-task2-opinion\/analyses(\/.*)?$/.test(normalized) ||
      /^\/api\/v1\/writing-task2-opinion\/initialize(\/.*)?$/.test(normalized) ||
      /^\/api\/v1\/writing-task2-opinion\/draft(\/.*)?$/.test(normalized);

    if (isWritingSubmissionOrAnalysis) {
      return { upstreamUrl: state.expressUpstream, serviceName: "express", isPilot: false };
    }

    // 3. Writing Catalog & Prompt Reading Routes (Scoped Pilot for Strangler-Fig Migration)
    const isWritingCatalogRoute =
      /^\/api\/v1\/writing-task1\/(items|visuals)(\/.*)?$/.test(normalized) ||
      /^\/api\/v1\/writing-task2\/(items|structure)(\/.*)?$/.test(normalized) ||
      (/^\/api\/v1\/writing-task2-opinion(\/)?([^\/]+)?$/.test(normalized) &&
        !/^\/api\/v1\/writing-task2-opinion\/(analyses|initialize|draft)(\/.*)?$/.test(normalized)) ||
      /^\/api\/v1\/writing\/(evaluate|criteria)(\/.*)?$/.test(normalized);

    if (isWritingCatalogRoute) {
      // HTTP Method Guard: Only approved read methods (GET/HEAD) can route to FastAPI pilot
      if (!isApprovedReadMethod) {
        return { upstreamUrl: state.expressUpstream, serviceName: "express", isPilot: false };
      }

      if (state.pilotWritingTarget === "fastapi") {
        return { upstreamUrl: state.fastapiUpstream, serviceName: "fastapi", isPilot: true };
      }
      return { upstreamUrl: state.expressUpstream, serviceName: "express", isPilot: true };
    }

    // 4. Examination Routes: Strict Method-Aware Allowlist & Persistence Protection
    // Examination write operations (POST, PUT, PATCH, DELETE) are strictly prohibited from
    // reaching FastAPI without verified persistence compatibility. They fall back to Express.
    const isExaminationWriteRoute =
      !isApprovedReadMethod && /^\/api\/v1\/examinations(\/.*)?$/.test(normalized);

    if (isExaminationWriteRoute) {
      return { upstreamUrl: state.expressUpstream, serviceName: "express", isPilot: false };
    }

    // Method-aware allowlist for approved read-only examination endpoints
    const isApprovedExaminationRoute =
      isApprovedReadMethod && (
        /^\/api\/v1\/examinations\/audio\/[^\/]+\/?$/.test(normalized) ||
        /^\/api\/v1\/examinations\/attempts\/active\/?$/.test(normalized) ||
        /^\/api\/v1\/examinations\/attempts\/(?!start(?:\/|$))[^\/]+\/?$/.test(normalized) ||
        /^\/api\/v1\/examinations\/attempts\/[^\/]+\/result\/?$/.test(normalized) ||
        /^\/api\/v1\/examinations\/students\/me\/history\/?$/.test(normalized) ||
        /^\/api\/v1\/examinations\/teacher\/classes\/[^\/]+\/students\/[^\/]+\/attempts\/?$/.test(normalized) ||
        /^\/api\/v1\/examinations\/teacher\/attempts\/[^\/]+\/?$/.test(normalized) ||
        /^\/api\/v1\/examinations\/teacher\/classes\/[^\/]+\/assignments\/[^\/]+\/results\/?$/.test(normalized)
      );

    if (isApprovedExaminationRoute) {
      // Rollback Guard: Participates in the pilot rollback mechanism.
      // If rollback is active (pilotWritingTarget === "express" or pilotExaminationsTarget === "express"),
      // examination routes safely fall back to Express.
      const isExaminationsPilotActive =
        state.pilotWritingTarget === "fastapi" &&
        (state.pilotExaminationsTarget || "fastapi") === "fastapi";

      if (isExaminationsPilotActive) {
        return { upstreamUrl: state.fastapiUpstream, serviceName: "fastapi", isPilot: true };
      }
      return { upstreamUrl: state.expressUpstream, serviceName: "express", isPilot: true };
    }

    // Any unapproved or unknown /api/v1/examinations* paths fall back to Express
    if (/^\/api\/v1\/examinations(\/.*)?$/.test(normalized)) {
      return { upstreamUrl: state.expressUpstream, serviceName: "express", isPilot: false };
    }

    // 5. System Info (FastAPI exclusive for GET)
    if (isApprovedReadMethod && /^\/api\/v1\/system\/info\/?$/.test(normalized)) {
      return { upstreamUrl: state.fastapiUpstream, serviceName: "fastapi", isPilot: false };
    }

    // The Stage 1 FastAPI routes register GET only. Preserve Express handling for other methods.
    if (normalizedMethod === "GET" && isStudentResultsRead(pathname)) {
      if (state.studentResultsTarget === "fastapi") {
        return { upstreamUrl: state.fastapiUpstream, serviceName: "fastapi", isPilot: true };
      }
      return { upstreamUrl: state.expressUpstream, serviceName: "express", isPilot: true };
    }

    // 6. Default Fallback: All remaining routes and non-approved methods go to legacy Express backend
    return { upstreamUrl: state.expressUpstream, serviceName: "express", isPilot: false };
  }

  /**
   * Ping an upstream health endpoint.
   * @param {string} baseUrl
   * @returns {Promise<{ reachable: boolean, statusCode: number | null, latencyMs: number, error: string | null }>}
   */
  function pingUpstream(baseUrl) {
    return new Promise((resolve) => {
      const startTime = Date.now();
      const targetUrl = new URL("/api/v1/system/health", baseUrl);

      const req = http.request(
        targetUrl,
        {
          method: "GET",
          timeout: 4000,
          headers: { "User-Agent": "IELTS-Reverse-Proxy-HealthCheck/1.0" },
        },
        (res) => {
          const latencyMs = Date.now() - startTime;
          res.resume(); // Discard body
          resolve({
            reachable: res.statusCode >= 200 && res.statusCode < 500,
            statusCode: res.statusCode || null,
            latencyMs,
            error: null,
          });
        }
      );

      req.on("error", (err) => {
        resolve({
          reachable: false,
          statusCode: null,
          latencyMs: Date.now() - startTime,
          error: err.code || err.message,
        });
      });

      req.on("timeout", () => {
        req.destroy();
        resolve({
          reachable: false,
          statusCode: null,
          latencyMs: Date.now() - startTime,
          error: "TIMEOUT",
        });
      });

      req.end();
    });
  }

  /**
   * Main HTTP request dispatcher
   */
  const server = http.createServer(async (req, res) => {
    const startTime = Date.now();
    const reqUrl = new URL(req.url || "/", `http://${req.headers.host || "localhost"}`);
    const pathname = reqUrl.pathname;

    // Correlation ID: preserve incoming x-request-id or generate a new UUIDv4
    const requestId =
      req.headers["x-request-id"] ||
      req.headers["x-correlation-id"] ||
      crypto.randomUUID();

    // Attach correlation ID to proxy response
    res.setHeader("X-Request-ID", requestId);

    // -------------------------------------------------------------------------
    // 1. Health Check Endpoint (/health)
    // -------------------------------------------------------------------------
    if (pathname === "/health") {
      const [expressHealth, fastapiHealth] = await Promise.all([
        pingUpstream(state.expressUpstream),
        pingUpstream(state.fastapiUpstream),
      ]);

      const usesFastApi =
        state.pilotWritingTarget === "fastapi" || state.studentResultsTarget === "fastapi";
      const isHealthy = expressHealth.reachable && (!usesFastApi || fastapiHealth.reachable);
      res.writeHead(isHealthy ? 200 : 503, { "Content-Type": "application/json" });
      res.end(
        JSON.stringify({
          status: isHealthy ? "healthy" : "degraded",
          proxy: "running",
          timestamp: new Date().toISOString(),
          routing: routingState(),
          upstreams: {
            express: {
              url: state.expressUpstream,
              reachable: expressHealth.reachable,
              statusCode: expressHealth.statusCode,
              latencyMs: expressHealth.latencyMs,
              error: expressHealth.error,
            },
            fastapi: {
              url: state.fastapiUpstream,
              reachable: fastapiHealth.reachable,
              statusCode: fastapiHealth.statusCode,
              latencyMs: fastapiHealth.latencyMs,
              error: fastapiHealth.error,
            },
          },
        })
      );
      return;
    }

    // -------------------------------------------------------------------------
    // 2. Dynamic Routing / Admin Control (/proxy/config)
    // -------------------------------------------------------------------------
    if (pathname === "/proxy/config") {
      const authHeader = req.headers["authorization"] || "";
      const token = authHeader.replace(/^Bearer\s+/i, "");

      if (!timingSafeTokenCheck(token, config.adminSecret)) {
        res.writeHead(403, { "Content-Type": "application/json" });
        res.end(JSON.stringify({ error: "Forbidden: Invalid proxy admin secret" }));
        return;
      }

      if (req.method === "GET") {
        // Return sanitized runtime configuration (do not leak internal upstream URLs)
        res.writeHead(200, { "Content-Type": "application/json" });
        res.end(
          JSON.stringify({
            state: publicConfig(),
          })
        );
        return;
      }

      if (req.method === "POST") {
        let bodyData = "";
        req.on("data", (chunk) => {
          bodyData += chunk;
        });
        req.on("end", () => {
          try {
            const updates = JSON.parse(bodyData || "{}");

            const nextConfig = {};
            for (const key of ["pilotWritingTarget", "pilotExaminationsTarget", "studentResultsTarget"]) {
              if (updates[key] === undefined) {
                continue;
              }
              if (!["fastapi", "express"].includes(updates[key])) {
                res.writeHead(400, { "Content-Type": "application/json" });
                res.end(JSON.stringify({ error: `Invalid ${key}. Allowed: 'fastapi' | 'express'` }));
                return;
              }
              nextConfig[key] = updates[key];
            }

            if (updates.timeoutMs !== undefined) {
              const timeoutVal = parseInt(updates.timeoutMs, 10);
              if (Number.isInteger(timeoutVal) && timeoutVal >= 1000 && timeoutVal <= 60000) {
                nextConfig.timeoutMs = timeoutVal;
              } else {
                res.writeHead(400, { "Content-Type": "application/json" });
                res.end(JSON.stringify({ error: "Invalid timeoutMs. Must be integer between 1000 and 60000 ms." }));
                return;
              }
            }

            Object.assign(state, nextConfig);
            res.writeHead(200, { "Content-Type": "application/json" });
            res.end(
              JSON.stringify({
                message: "Proxy configuration updated",
                state: publicConfig(),
              })
            );
          } catch {
            res.writeHead(400, { "Content-Type": "application/json" });
            res.end(JSON.stringify({ error: "Invalid JSON body" }));
          }
        });
        return;
      }

      res.writeHead(405, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ error: "Method Not Allowed" }));
      return;
    }

    // -------------------------------------------------------------------------
    // 3. Upstream Proxy Dispatcher
    // -------------------------------------------------------------------------
    const { upstreamUrl, serviceName } = resolveUpstream(pathname, req.method);
    const targetUrl = new URL(req.url, upstreamUrl);

    // Build upstream headers preserving client headers
    const upstreamHeaders = { ...req.headers };

    // Inject/preserve standard forwarding headers
    const clientIp = req.socket.remoteAddress || "127.0.0.1";
    const existingXff = req.headers["x-forwarded-for"];
    upstreamHeaders["x-forwarded-for"] = existingXff ? `${existingXff}, ${clientIp}` : clientIp;
    upstreamHeaders["x-real-ip"] = clientIp;
    upstreamHeaders["x-forwarded-proto"] = req.headers["x-forwarded-proto"] || "http";
    upstreamHeaders["x-forwarded-host"] = req.headers.host || "localhost";
    upstreamHeaders["x-request-id"] = requestId;
    upstreamHeaders["x-routed-by"] = "ielts-reverse-proxy";

    // Set Host header for upstream
    upstreamHeaders["host"] = targetUrl.host;

    // Proxy request options
    const proxyOptions = {
      protocol: targetUrl.protocol,
      hostname: targetUrl.hostname,
      port: targetUrl.port || (targetUrl.protocol === "https:" ? 443 : 80),
      path: targetUrl.pathname + targetUrl.search,
      method: req.method,
      headers: upstreamHeaders,
      timeout: state.timeoutMs,
    };

    let proxyResStarted = false;

    const proxyReq = http.request(proxyOptions, (proxyRes) => {
      proxyResStarted = true;

      // Echo back response headers, preserving cookies and content types
      const responseHeaders = { ...proxyRes.headers };
      responseHeaders["x-request-id"] = requestId;
      responseHeaders["x-upstream-service"] = serviceName;

      res.writeHead(proxyRes.statusCode || 500, responseHeaders);

      // Stream response body back to client
      proxyRes.pipe(res);
    });

    // Handle client socket abort
    req.on("aborted", () => {
      proxyReq.destroy();
    });

    // Upstream request timeout
    proxyReq.on("timeout", () => {
      proxyReq.destroy();
      if (!proxyResStarted && !res.headersSent) {
        res.writeHead(504, { "Content-Type": "application/json" });
        res.end(
          JSON.stringify({
            error: {
              code: "GATEWAY_TIMEOUT",
              message: `Upstream service '${serviceName}' timed out after ${state.timeoutMs}ms.`,
              requestId,
              service: serviceName,
              path: pathname,
            },
          })
        );
      }
    });

    // Upstream connection errors (e.g. ECONNREFUSED)
    proxyReq.on("error", (err) => {
      if (!proxyResStarted && !res.headersSent) {
        const statusCode = err.code === "ECONNREFUSED" || err.code === "ENOTFOUND" ? 502 : 500;
        res.writeHead(statusCode, { "Content-Type": "application/json" });
        res.end(
          JSON.stringify({
            error: {
              code: statusCode === 502 ? "BAD_GATEWAY" : "PROXY_ERROR",
              message: `Upstream service '${serviceName}' unavailable: ${err.code || err.message}`,
              requestId,
              service: serviceName,
              path: pathname,
            },
          })
        );
      }
    });

    // Stream client request body to upstream
    req.pipe(proxyReq);
  });

  // ---------------------------------------------------------------------------
  // 4. WebSocket Upgrade Handler
  // ---------------------------------------------------------------------------
  server.on("upgrade", (req, socket, head) => {
    const useFastapiWs = state.fullFastapiCutover;
    const upstreamUrl = new URL(useFastapiWs ? state.fastapiUpstream : state.expressUpstream);

    const proxySocket = http.request({
      protocol: upstreamUrl.protocol,
      hostname: upstreamUrl.hostname,
      port: upstreamUrl.port || (useFastapiWs ? 8000 : 5000),
      path: req.url,
      method: "GET",
      headers: {
        ...req.headers,
        host: upstreamUrl.host,
        connection: "Upgrade",
        upgrade: req.headers.upgrade || "websocket",
      },
    });

    proxySocket.on("upgrade", (upstreamRes, upstreamWsSocket, upstreamHead) => {
      socket.write(
        `HTTP/1.1 101 Switching Protocols\r\n` +
          Object.entries(upstreamRes.headers)
            .map(([k, v]) => `${k}: ${v}\r\n`)
            .join("") +
          `\r\n`
      );

      if (upstreamHead && upstreamHead.length > 0) {
        socket.write(upstreamHead);
      }

      upstreamWsSocket.pipe(socket);
      socket.pipe(upstreamWsSocket);
    });

    proxySocket.on("error", (err) => {
      socket.destroy(err);
    });

    proxySocket.end();
  });

  // Attach state and updater methods to server instance
  server.state = state;
  server.resolveUpstream = resolveUpstream;

  return server;
}

// Start standalone process if executed directly
if (require.main === module) {
  const port = DEFAULT_CONFIG.port;
  const host = DEFAULT_CONFIG.host;
  const server = createProxyServer();

  server.listen(port, host, () => {
    console.log(`[IELTS Reverse Proxy] Running on http://${host}:${port}`);
    console.log(`  -> Express upstream: ${server.state.expressUpstream}`);
    console.log(`  -> FastAPI upstream: ${server.state.fastapiUpstream}`);
    console.log(`  -> Pilot writing target: ${server.state.pilotWritingTarget}`);
    console.log(`  -> Health check: http://${host}:${port}/health`);
  });
}

module.exports = {
  createProxyServer,
  DEFAULT_CONFIG,
  timingSafeTokenCheck,
};
