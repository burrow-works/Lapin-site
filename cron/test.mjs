// node cron/test.mjs: the cron strings match wrangler.toml and a dispatch is the request GitHub expects.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import worker, { WORKFLOWS, dispatch } from "./src/index.js";

const toml = readFileSync(new URL("./wrangler.toml", import.meta.url), "utf8");
for (const cron of Object.keys(WORKFLOWS)) assert.ok(toml.includes(`"${cron}"`), `wrangler.toml lacks ${cron}`);

const calls = [];
const fake = async (url, init) => { calls.push({ url, init }); return { status: 204, text: async () => "" }; };
assert.equal(await dispatch({ REPO: "burrow-works/lapin-site", GH_TOKEN: "t" }, "terrain-status.yml", fake), 204);
assert.equal(calls[0].url, "https://api.github.com/repos/burrow-works/lapin-site/actions/workflows/terrain-status.yml/dispatches");
assert.equal(calls[0].init.method, "POST");
assert.equal(calls[0].init.headers.Authorization, "Bearer t");
assert.deepEqual(JSON.parse(calls[0].init.body), { ref: "main" });
assert.equal(typeof worker.scheduled, "function");
console.log("ok");
