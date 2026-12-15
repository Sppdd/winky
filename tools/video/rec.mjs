// Headless Chrome recorder for the demo video. Control it over HTTP on 127.0.0.1:8795:
//   POST /eval (body: JS)   GET /start?dir=D   GET /stop   GET /shot?path=P   GET /quit
// Frames are JPEGs with their wall-clock times in D/frames.txt, so the director's audio lines up.
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync, appendFileSync, mkdtempSync } from "node:fs";
import { createServer } from "node:http";
import { tmpdir } from "node:os";
import { join } from "node:path";

const W = 1920, H = 1080, PORT = 9333;
const url = process.argv[2];
const chrome = spawn("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", [
  "--headless=new", `--remote-debugging-port=${PORT}`, `--user-data-dir=${mkdtempSync(join(tmpdir(), "rec-"))}`,
  `--window-size=${W},${H}`, "--hide-scrollbars", "--no-first-run", "--mute-audio", "about:blank"], { stdio: "ignore" });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let target;
for (let i = 0; i < 50 && !target; i++) {
  await sleep(200);
  try { target = (await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json()).find((t) => t.type === "page"); } catch {}
}
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener("open", r));
let id = 0; const waiting = new Map();
ws.addEventListener("message", (e) => { const m = JSON.parse(e.data); if (m.id && waiting.has(m.id)) { waiting.get(m.id)(m); waiting.delete(m.id); } });
const cdp = (method, params = {}) => new Promise((r) => { const i = ++id; waiting.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
await cdp("Emulation.setDeviceMetricsOverride", { width: W, height: H, deviceScaleFactor: 1, mobile: false });
await cdp("Page.enable");
await cdp("Page.navigate", { url });
await sleep(2500);

let rec = null;
async function loop(dir) {
  let n = 0;
  while (rec === dir) {
    const t = Date.now() / 1000;
    const r = await cdp("Page.captureScreenshot", { format: "jpeg", quality: 88 });
    if (!r.result) continue;
    const f = `f${String(n++).padStart(5, "0")}.jpg`;
    writeFileSync(join(dir, f), Buffer.from(r.result.data, "base64"));
    appendFileSync(join(dir, "frames.txt"), `${f} ${t.toFixed(3)}\n`);
    const left = 66 - (Date.now() / 1000 - t) * 1000;  // ~15 fps
    if (left > 0) await sleep(left);
  }
}
createServer(async (req, res) => {
  const u = new URL(req.url, "http://x");
  let body = ""; for await (const c of req) body += c;
  let out = "ok";
  if (u.pathname === "/eval") { const r = await cdp("Runtime.evaluate", { expression: body, awaitPromise: true, returnByValue: true }); out = JSON.stringify(r.result?.result?.value ?? r.result?.exceptionDetails?.text ?? null); }
  else if (u.pathname === "/start") { const d = u.searchParams.get("dir"); mkdirSync(d, { recursive: true }); writeFileSync(join(d, "frames.txt"), ""); rec = d; loop(d); }
  else if (u.pathname === "/stop") { rec = null; await sleep(300); }
  else if (u.pathname === "/shot") { const r = await cdp("Page.captureScreenshot", { format: u.searchParams.get("path").endsWith(".png") ? "png" : "jpeg", quality: 92 }); writeFileSync(u.searchParams.get("path"), Buffer.from(r.result.data, "base64")); }
  else if (u.pathname === "/size") { await cdp("Emulation.setDeviceMetricsOverride", { width: +u.searchParams.get("w"), height: +u.searchParams.get("h"), deviceScaleFactor: +(u.searchParams.get("s") || 1), mobile: false }); }
  else if (u.pathname === "/nav") { await cdp("Page.navigate", { url: u.searchParams.get("url") }); await sleep(2500); }
  else if (u.pathname === "/quit") { res.end("bye"); chrome.kill(); process.exit(0); }
  res.end(out);
}).listen(8795, "127.0.0.1", () => console.log("rec ready"));
