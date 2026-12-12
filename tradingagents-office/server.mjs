// FARFOLD 리서치 룸 (TradingAgents를 쓰는 비공식 화면) — local server (127.0.0.1 only, no dependencies).
//   node server.mjs                 → http://127.0.0.1:3340  (replays/*.jsonl 재생)
//   POST /ask {"question", "model"} → TradingAgents를 실행하고 이벤트를 /live 로 흘려보내며 replays/ 에 저장
// TradingAgents는 ./TradingAgents (install 스크립트가 받은 소스) 또는 PATH의 tradingagents. 키는 .env 로만 받고 출력하지 않는다.
import { spawn } from "node:child_process";
import { createReadStream, createWriteStream, existsSync, readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import { extname, join, normalize, sep } from "node:path";

const ROOT = import.meta.dirname;
const PORT = Number(process.env.PORT || 3340);
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".jsonl": "text/plain; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png" };
const clients = new Set();
let running = null;
try { process.loadEnvFile(join(ROOT, ".env")); } catch { /* .env 없이도 재생은 된다 */ }

const bun = join(ROOT, "TradingAgents", "node_modules", "bun", "bin", "bun.exe"); // npm의 bun은 macOS · Linux에서도 이 이름이다
const TA = existsSync(bun) ? [bun, join(ROOT, "TradingAgents", "src", "cli", "main.tsx")] : ["tradingagents"];
const DEFAULT_MODEL = JSON.parse(readFileSync(join(ROOT, "ta-home", "config.json"), "utf8")).model.replace(/^openrouter\//, "");

// OpenRouter 공개 목록에서 무료이면서 도구를 쓸 수 있는 모델만 (키 없이 조회)
let models = null;
async function freeModels() {
  if (!models) {
    const { data } = await (await fetch("https://openrouter.ai/api/v1/models")).json();
    models = data.filter((m) => m.id.endsWith(":free") && !m.id.startsWith("~") && m.supported_parameters?.includes("tools")).map((m) => ({ id: m.id, name: m.name }));
  }
  return { models, default: DEFAULT_MODEL };
}

const send = (res, code, body, type = "application/json") => { res.writeHead(code, { "Content-Type": type }); res.end(typeof body === "string" ? body : JSON.stringify(body)); };

function serveFile(res, dir, rel) {
  const file = normalize(join(ROOT, dir, decodeURIComponent(rel)));
  if (!file.startsWith(join(ROOT, dir) + sep) || !existsSync(file)) return send(res, 404, { error: "not found" });
  res.writeHead(200, { "Content-Type": TYPES[extname(file)] || "application/octet-stream", "Cache-Control": "no-store" });
  createReadStream(file).pipe(res);
}

// Yahoo 일봉 종가 1년 — 큰 화면 차트용. 받은 것은 12시간 동안 다시 쓰고, 인터넷이 없으면 예전 것을 쓴다. 시세 파일은 저장소에 넣지 않는다.
async function prices(symbol) {
  if (!/^[A-Z.^-]{1,10}$/.test(symbol)) throw new Error("bad symbol");
  const file = join(ROOT, "replays", `prices-${symbol}.json`);
  const old = existsSync(file) && JSON.parse(readFileSync(file, "utf8"));
  if (old && Date.now() - statSync(file).mtimeMs < 12 * 3600e3) return old;
  const r = await fetch(`https://query1.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(symbol)}?range=1y&interval=1d`, { headers: { "User-Agent": "Mozilla/5.0" } }).catch((e) => { if (!old) throw e; });
  if (!r?.ok && old) return old;
  const q = (await r.json()).chart.result[0];
  const out = { symbol, source: "Yahoo Finance", dates: q.timestamp.map((t) => new Date(t * 1000).toISOString().slice(0, 10)), closes: q.indicators.quote[0].close.map((c) => (c == null ? null : +c.toFixed(2))) };
  writeFileSync(file, JSON.stringify(out));
  return out;
}

function ask(question, model) {
  const name = `${(question.match(/\b[A-Z]{1,5}\b/) || ["meeting"])[0]}-${new Date().toISOString().slice(0, 16).replace(/[:T-]/g, "")}.jsonl`;
  const out = createWriteStream(join(ROOT, "replays", name));
  const [cmd, ...pre] = TA;
  const env = { ...process.env, TRADINGAGENTS_HOME: process.env.TRADINGAGENTS_HOME || join(ROOT, "ta-home"), TRADINGAGENTS_NO_UPDATE_CHECK: "1" };
  const child = spawn(cmd, [...pre, "--model", `openrouter/${model}`, "-p", question, "--json"], { env }); // shell 없이: 질문 글자가 명령으로 해석되지 않게
  let buf = "", err = "";
  child.stdout.on("data", (d) => {
    out.write(d);
    buf += d;
    const lines = buf.split("\n");
    buf = lines.pop();
    for (const l of lines) if (l.trim()) for (const c of clients) c.write(`data: ${l}\n\n`);
  });
  child.stderr.on("data", (d) => { err = (err + d).slice(-600); }); // 답 없이 끝났을 때만 이유로 보여 준다
  let ended = false;
  const end = (code, why = "") => {
    if (ended) return; // "error" 뒤에 "close"가 또 온다
    ended = true; running = null; out.end();
    for (const c of clients) c.write(`event: end\ndata: ${JSON.stringify({ code, replay: name, why: code ? why || err.trim() : "" })}\n\n`);
  };
  child.on("error", () => end(-1, "TradingAgents를 찾지 못했어요. README의 설치 단계를 먼저 실행해 주세요."));
  child.on("close", (code) => end(code));
  running = child;
  return name;
}

createServer(async (req, res) => {
  const url = new URL(req.url, "http://x");
  try {
    // 이 컴퓨터의 이 화면에서 온 요청만: 다른 웹사이트가 회의를 열어 호출 한도를 쓰지 못하게
    if (!["127.0.0.1", "localhost"].includes((req.headers.host || "").split(":")[0])) return send(res, 403, { error: "local only" });
    if (req.method === "POST" && req.headers.origin !== `http://${req.headers.host}`) return send(res, 403, { error: "local only" });
    if (url.pathname === "/models") return send(res, 200, await freeModels());
    if (url.pathname === "/live") {
      res.writeHead(200, { "Content-Type": "text/event-stream", "Cache-Control": "no-store", Connection: "keep-alive" });
      res.write(": hi\n\n");
      clients.add(res);
      return req.on("close", () => clients.delete(res));
    }
    if (url.pathname === "/replays") return send(res, 200, readdirSync(join(ROOT, "replays")).filter((f) => f.endsWith(".jsonl")).sort().reverse());
    if (url.pathname.startsWith("/replays/")) return serveFile(res, "replays", url.pathname.slice(9));
    if (url.pathname === "/prices") return send(res, 200, await prices(url.searchParams.get("symbol") || ""));
    if (url.pathname === "/ask" && req.method === "POST") {
      if (running) return send(res, 409, { error: "회의가 이미 진행 중이에요" });
      let body = "";
      for await (const c of req) if ((body += c).length > 10000) return send(res, 413, { error: "질문이 너무 길어요" });
      const b = JSON.parse(body || "{}"), q = String(b.question || "").trim().slice(0, 600), model = String(b.model || DEFAULT_MODEL);
      if (!q) return send(res, 400, { error: "질문을 적어 주세요" });
      if (!/^[\w.-]+\/[\w.:-]+$/.test(model)) return send(res, 400, { error: "모델 이름이 올바르지 않아요" });
      if (!process.env.OPENROUTER_API_KEY) return send(res, 400, { error: ".env 파일에 OPENROUTER_API_KEY를 넣고 서버를 다시 켜 주세요" });
      return send(res, 200, { replay: ask(q, model) });
    }
    return serveFile(res, "web", url.pathname === "/" ? "index.html" : url.pathname.slice(1));
  } catch (e) {
    return send(res, 500, { error: String(e.message || e) });
  }
}).listen(PORT, "127.0.0.1", () => console.log(`회의실: http://127.0.0.1:${PORT}`));
