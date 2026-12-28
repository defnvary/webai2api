#!/usr/bin/env node
// Real Linux sidecar, loopback only, empty plugin data, never open a login page.
import assert from "node:assert/strict";
import { mkdtempSync, rmSync } from "node:fs";
import { createServer } from "node:net";
import { tmpdir } from "node:os";
import path from "node:path";
import { setTimeout as delay } from "node:timers/promises";
import { ensureSidecar } from "../src/sidecar.mjs";

assert.equal(process.platform, "linux");
const bin = process.argv[2] && path.resolve(process.argv[2]);
assert.ok(bin || process.env.WEBAI2API_PYTHON, "pass a built sidecar or set WEBAI2API_PYTHON");
const listener = createServer();
await new Promise((resolve, reject) => listener.once("error", reject).listen(0, "127.0.0.1", resolve));
const { port } = listener.address();
await new Promise((resolve, reject) => listener.close((err) => err ? reject(err) : resolve()));
const directory = mkdtempSync(path.join(tmpdir(), "webai2api-linux-"));
Object.assign(process.env, {
  HOME: directory, XDG_CONFIG_HOME: directory, XDG_DATA_HOME: directory, XDG_CACHE_HOME: directory,
  WAPI_CATALOG_RULES_ENABLED: "0", WAPI_AUTO_DISCOVER: "0",
});
for (const key of ["DISPLAY", "WAYLAND_DISPLAY", "WEBAI2API_BIN"]) delete process.env[key];
const launch = { directory, options: { bin, port, download: false } };
let request, instance;
try {
  const { baseUrl, token } = await ensureSidecar(launch);
  request = (route, init = {}, auth = true) => fetch(baseUrl + route, {
    redirect: "error", signal: AbortSignal.timeout(3000), ...init,
    headers: { ...init.headers, ...(auth ? { authorization: `Bearer ${token}` } : {}) },
  });
  const health = await (await request("/health")).json();
  instance = health.instance_id;
  assert.equal(health.ready, true);
  assert.equal(health.protocol_version, 1);
  assert.equal((await request("/admin")).status, 404);
  assert.equal((await request("/internal/accounts", {}, false)).status, 401);
  assert.deepEqual((await (await request("/internal/accounts")).json()).accounts, []);
  const meta = await (await request("/internal/meta")).json();
  assert.equal(meta.platform, "linux-x64");
  assert.equal(meta.capabilities.qwen_relay.supported, false);
  assert.equal(meta.capabilities.yuanbao_relay.supported, false);
  const models = await request("/v1/models?refresh=1");
  assert.equal(models.status, 200);
  assert.ok(Array.isArray((await models.json()).data));
  for (const [platform, reason] of [["chatglm", /graphical Linux session/], ["yuanbao", /Windows WebView2 relay/]]) {
    const response = await request("/internal/login/start", {
      method: "POST", body: JSON.stringify({ platform }), headers: { "content-type": "application/json" },
    });
    assert.equal(response.status, 503);
    assert.match((await response.json()).error, reason);
  }
  assert.deepEqual((await (await request("/internal/accounts")).json()).accounts, []);
  // A second call reuses the verified local instance rather than spawning again.
  assert.equal((await ensureSidecar(launch)).baseUrl, baseUrl);
} finally {
  try {
    if (instance) {
      const shutdown = await request("/internal/shutdown", {
        method: "POST", headers: { "x-webai2api-instance": instance },
      });
      assert.equal(shutdown.status, 200);
      let stopped = false;
      for (let i = 0; i < 50 && !stopped; i++) {
        await delay(100);
        stopped = await request("/health").then(() => false, () => true);
      }
      assert.ok(stopped, "sidecar did not stop");
    }
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
}
console.log("Linux Magpie sidecar smoke passed (loopback only)");
