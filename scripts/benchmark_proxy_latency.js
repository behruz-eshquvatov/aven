/**
 * Benchmark Script: Reverse Proxy Latency & Connection Overhead
 * Compares Direct Upstream Latency vs. Reverse Proxied Latency
 */

const http = require("node:http");
const { performance } = require("node:perf_hooks");
const { createProxyServer } = require("../proxy/gateway");

async function main() {
  console.log("================================================================");
  console.log("  IELTS REVERSE PROXY LATENCY & OVERHEAD BENCHMARK (PHASE 7.2)  ");
  console.log("================================================================\n");

  // 1. Setup Mock Express & FastAPI Upstreams
  const expressServer = http.createServer((req, res) => {
    res.writeHead(200, { "Content-Type": "application/json" });
    res.end(JSON.stringify({ status: "ok", backend: "express" }));
  });

  const fastapiServer = http.createServer((req, res) => {
    res.writeHead(200, { "Content-Type": "application/json" });
    res.end(JSON.stringify({ status: "healthy", backend: "fastapi" }));
  });

  const expressPort = await new Promise((res) => {
    expressServer.listen(0, "127.0.0.1", () => res(expressServer.address().port));
  });

  const fastapiPort = await new Promise((res) => {
    fastapiServer.listen(0, "127.0.0.1", () => res(fastapiServer.address().port));
  });

  // 2. Setup Reverse Proxy
  const proxyServer = createProxyServer({
    expressUpstream: `http://127.0.0.1:${expressPort}`,
    fastapiUpstream: `http://127.0.0.1:${fastapiPort}`,
    pilotWritingTarget: "fastapi",
  });

  const proxyPort = await new Promise((res) => {
    proxyServer.listen(0, "127.0.0.1", () => res(proxyServer.address().port));
  });

  console.log(`Express upstream port: ${expressPort}`);
  console.log(`FastAPI upstream port: ${fastapiPort}`);
  console.log(`Proxy Gateway port:    ${proxyPort}\n`);

  function sendReq(port, path) {
    return new Promise((resolve, reject) => {
      const t0 = performance.now();
      const req = http.request(
        {
          hostname: "127.0.0.1",
          port,
          path,
          method: "GET",
          headers: { Connection: "keep-alive" },
        },
        (res) => {
          res.resume();
          res.on("end", () => {
            const duration = performance.now() - t0;
            resolve(duration);
          });
        }
      );
      req.on("error", reject);
      req.end();
    });
  }

  // Warm up
  for (let i = 0; i < 20; i++) {
    await sendReq(expressPort, "/api/v1/auth/me");
    await sendReq(fastapiPort, "/api/v1/writing-task1/items");
    await sendReq(proxyPort, "/api/v1/auth/me");
    await sendReq(proxyPort, "/api/v1/writing-task1/items");
  }

  const SAMPLES = 200;

  async function benchmark(name, port, path) {
    const latencies = [];
    for (let i = 0; i < SAMPLES; i++) {
      const d = await sendReq(port, path);
      latencies.push(d);
    }
    latencies.sort((a, b) => a - b);
    const min = latencies[0];
    const max = latencies[latencies.length - 1];
    const mean = latencies.reduce((a, b) => a + b, 0) / latencies.length;
    const p50 = latencies[Math.floor(latencies.length * 0.5)];
    const p95 = latencies[Math.floor(latencies.length * 0.95)];
    const p99 = latencies[Math.floor(latencies.length * 0.99)];

    return { name, min, max, mean, p50, p95, p99 };
  }

  console.log(`Executing ${SAMPLES} requests per scenario...\n`);

  const directExpress = await benchmark("Direct Express (/api/v1/auth/me)", expressPort, "/api/v1/auth/me");
  const proxiedExpress = await benchmark("Proxied Express (/api/v1/auth/me)", proxyPort, "/api/v1/auth/me");

  const directFastAPI = await benchmark("Direct FastAPI (/api/v1/writing-task1/items)", fastapiPort, "/api/v1/writing-task1/items");
  const proxiedFastAPI = await benchmark("Proxied FastAPI (/api/v1/writing-task1/items)", proxyPort, "/api/v1/writing-task1/items");

  function printRow(stat) {
    console.log(
      `${stat.name.padEnd(46)} | ` +
      `Min: ${stat.min.toFixed(2).padStart(6)}ms | ` +
      `Mean: ${stat.mean.toFixed(2).padStart(6)}ms | ` +
      `P50: ${stat.p50.toFixed(2).padStart(6)}ms | ` +
      `P95: ${stat.p95.toFixed(2).padStart(6)}ms | ` +
      `Max: ${stat.max.toFixed(2).padStart(6)}ms`
    );
  }

  printRow(directExpress);
  printRow(proxiedExpress);
  console.log(`  -> Proxy Overhead (Express): Mean +${(proxiedExpress.mean - directExpress.mean).toFixed(2)}ms (P95 +${(proxiedExpress.p95 - directExpress.p95).toFixed(2)}ms)\n`);

  printRow(directFastAPI);
  printRow(proxiedFastAPI);
  console.log(`  -> Proxy Overhead (FastAPI): Mean +${(proxiedFastAPI.mean - directFastAPI.mean).toFixed(2)}ms (P95 +${(proxiedFastAPI.p95 - directFastAPI.p95).toFixed(2)}ms)\n`);

  const memUsage = process.memoryUsage();
  console.log("Proxy Gateway Resource Footprint:");
  console.log(`  RSS:         ${(memUsage.rss / 1024 / 1024).toFixed(2)} MB`);
  console.log(`  Heap Used:   ${(memUsage.heapUsed / 1024 / 1024).toFixed(2)} MB`);
  console.log(`  Heap Total:  ${(memUsage.heapTotal / 1024 / 1024).toFixed(2)} MB`);
  console.log(`  External:    ${(memUsage.external / 1024 / 1024).toFixed(2)} MB\n`);

  // Teardown
  expressServer.close();
  fastapiServer.close();
  proxyServer.close();
}

main().catch(console.error);
