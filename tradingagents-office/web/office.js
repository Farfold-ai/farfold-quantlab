// FARFOLD 리서치 룸 — TradingAgents 이벤트(--json)를 픽셀 회의실로 보여 준다.
// 같은 handle()이 재생(replays/*.jsonl)과 실시간(/live SSE)을 모두 처리한다.
"use strict";

// ---- 출연진: TradingAgents의 메인 에이전트 + 전문 에이전트 4명 ----
const CAST = {
  main:   { name: "팀장 폴디", role: "메인 에이전트", color: "#F2F7FA", seat: [196, 452], desk: null },
  equity: { name: "기업 폴디", role: "Equity",       color: "#8FB8E8", seat: [384, 520], desk: [170, 770] },
  quant:  { name: "퀀트 폴디", role: "Quant",        color: "#62C8C0", seat: [504, 520], desk: [400, 770] },
  risk:   { name: "위험 폴디", role: "Risk",         color: "#F07C73", seat: [624, 520], desk: [630, 770] },
  macro:  { name: "거시 폴디", role: "Macro",        color: "#5D85B1", seat: [744, 520], desk: [860, 770] },
};
const PODIUM = [1000, 440];   // 큰 화면 오른쪽, 발표 자리
const TOOL_KO = { price_history: "주가 기록", quote: "시세", returns_risk: "수익·위험 계산", correlation: "상관 계산", beta: "베타 계산",
  indicators: "지표 계산", calc: "계산", evidence: "자료 다시 보기", prediction_markets: "예측시장 확률", run_agent: "업무 배정",
  update_plan: "계획", recall_memory: "지난 기록", statements: "재무제표", news: "뉴스", technicals: "기술 지표" };
const ERR_KO = { rate_limited: "모델 사용 한도", auth: "키 확인 필요", context: "자료가 너무 김", provider: "모델 서버 오류", cancelled: "중단", failed: "실패" };

const $ = (s) => document.querySelector(s);
const cv = $("#cv"), g = cv.getContext("2d");
g.imageSmoothingEnabled = false;

// ---- 화면 맞춤 ----
function fit() { const s = Math.min(innerWidth / 1600, innerHeight / 900); $("#stage").style.transform = `translate(${(innerWidth - 1600 * s) / 2}px,${(innerHeight - 900 * s) / 2}px) scale(${s})`; }
addEventListener("resize", fit); fit();

// ---- 폴디 (FARFOLD 마스코트 격자, foldy_sprites.py와 같은 모양) ----
const ROWS = { 0: [3, 12], 1: [2, 13], 2: [2, 13], 3: [2, 13], 4: [2, 13], 5: [0, 15], 6: [0, 15], 7: [0, 15], 8: [2, 13], 9: [2, 13] };
const BODY = []; for (const y in ROWS) for (let x = ROWS[y][0]; x < ROWS[y][1]; x++) BODY.push([x, +y]);
const FEET_A = [2, 3, 8, 9], FEET_B = [5, 6, 11, 12];
const IVORY = "#FFF6E8", SHADE = "#F9D3A5", FOLD = "#FF8A3D", FOLD_D = "#C4561E", NAVY = "#1A1F3C";
const cellColor = (x, y) => (x - y === 9 && y <= 3 ? FOLD_D : x - y > 9 ? FOLD : y >= 9 || (y === 7 && (x < 2 || x > 12)) ? SHADE : IVORY);
const PROPS = { // 손에 든 물건 — 역할 표시
  main: [[14, 5, "#F2F7FA"], [15, 5, "#F2F7FA"], [16, 5, "#F2F7FA"], [14, 6, "#F2F7FA"], [15, 6, NAVY], [16, 6, "#F2F7FA"], [14, 7, "#F2F7FA"], [15, 7, NAVY], [16, 7, "#F2F7FA"], [14, 8, "#F2F7FA"], [15, 8, "#F2F7FA"], [16, 8, "#F2F7FA"]],
  equity: [[14, 6, "#8FB8E8"], [15, 4, "#8FB8E8"], [15, 5, "#8FB8E8"], [15, 6, "#8FB8E8"], [16, 5, "#8FB8E8"], [16, 6, "#8FB8E8"], [14, 7, "#8FB8E8"], [15, 7, "#8FB8E8"], [16, 7, "#8FB8E8"], [14, 8, "#8FB8E8"], [15, 8, "#8FB8E8"], [16, 8, "#8FB8E8"]],
  quant: [[14, 7, "#62C8C0"], [14, 8, "#62C8C0"], [15, 5, "#62C8C0"], [15, 6, "#62C8C0"], [15, 7, "#62C8C0"], [15, 8, "#62C8C0"], [16, 3, "#62C8C0"], [16, 4, "#62C8C0"], [16, 5, "#62C8C0"], [16, 6, "#62C8C0"], [16, 7, "#62C8C0"], [16, 8, "#62C8C0"]],
  risk: [[14, 5, "#F07C73"], [15, 5, "#F07C73"], [16, 5, "#F07C73"], [14, 6, "#F07C73"], [15, 6, "#F2F7FA"], [16, 6, "#F07C73"], [14, 7, "#F07C73"], [15, 7, "#F07C73"], [16, 7, "#F07C73"], [15, 8, "#F07C73"]],
  macro: [[15, 4, "#5D85B1"], [14, 5, "#5D85B1"], [15, 5, "#8FB8E8"], [16, 5, "#5D85B1"], [13, 6, "#5D85B1"], [14, 6, "#8FB8E8"], [15, 6, "#5D85B1"], [16, 6, "#8FB8E8"], [17, 6, "#5D85B1"], [14, 7, "#5D85B1"], [15, 7, "#8FB8E8"], [16, 7, "#5D85B1"], [15, 8, "#5D85B1"]],
};
const U = 5; // 격자 한 칸 = 5px

function drawFoldy(f, t) {
  const walking = f.walking;
  const phase = walking ? Math.floor(t / 140) % 4 : -1;
  const lift = phase === 0 ? FEET_A : phase === 2 ? FEET_B : [];
  const bob = walking && phase % 2 === 1 ? -U / 2 : f.working ? Math.round(Math.sin(t / 160 + f.x) * 1) : 0;
  const ox = Math.round(f.x - 7.5 * U), top = Math.round(f.y - 12 * U + bob);
  const pts = BODY.slice();
  for (const y of [10, 11]) for (const x of [...FEET_A, ...FEET_B]) if (!(lift.includes(x) && y === 11)) pts.push([x, y]);
  const key = (x, y) => x + "," + y, set = new Set(pts.map(([x, y]) => key(x, y)));
  const flip = f.face < 0, X = (x) => (flip ? 14 - x : x);
  g.fillStyle = "rgba(0,0,0,.28)"; g.beginPath(); g.ellipse(f.x, f.y + 1, 38, 7, 0, 0, Math.PI * 2); g.fill();
  g.fillStyle = NAVY;
  for (const [x, y] of pts) for (const [dx, dy] of [[-1, 0], [1, 0], [0, -1], [0, 1], [-1, -1], [1, 1], [-1, 1], [1, -1]]) if (!set.has(key(x + dx, y + dy))) g.fillRect(ox + X(x + dx) * U, top + (y + dy) * U, U, U);
  for (const [x, y] of pts) { g.fillStyle = cellColor(x, y); g.fillRect(ox + X(x) * U, top + y * U, U, U); }
  g.fillStyle = NAVY; const look = f.look || 0;
  for (const [x, y] of [[5, 4], [5, 5], [9, 4], [9, 5]]) g.fillRect(ox + X(x + look) * U, top + y * U, U, U);
  if (f.talking && Math.floor(t / 120) % 2) { g.fillRect(ox + X(7) * U, top + 7 * U, U, U); }
  for (const [x, y, c] of PROPS[f.id] || []) { g.fillStyle = NAVY; g.fillRect(ox + X(x) * U - 2, top + y * U - 2, U + 4, U + 4); }
  for (const [x, y, c] of PROPS[f.id] || []) { g.fillStyle = c; g.fillRect(ox + X(x) * U, top + y * U, U, U); }
  // 이름표
  g.font = "600 13px Pretendard, 'Malgun Gothic', sans-serif"; g.textAlign = "center";
  const w = g.measureText(f.name).width + 16;
  g.fillStyle = "rgba(4,17,30,.82)"; roundRect(f.x - w / 2, f.y + 10, w, 20, 4); g.fill();
  g.fillStyle = CAST[f.id]?.color || "#B7C5D6"; g.fillRect(f.x - w / 2 + 6, f.y + 17, 5, 5);
  g.fillStyle = "#F2F7FA"; g.fillText(f.name, f.x + 4, f.y + 25);
}
function roundRect(x, y, w, h, r) { g.beginPath(); g.roundRect(x, y, w, h, r); }

// ---- 방 (v2 2026-12-12: 밤의 원목 스튜디오 — 호두나무 벽·바닥, 따뜻한 펜던트 빛, 코랄 포인트) ----
let deskGlow = {};
const WOOD = ["#2B1E19", "#261A16", "#2F221C", "#231814"], CORAL = "#FF8A3D", AMBER = "#FFC58A";
function drawRoom(t) {
  const wall = g.createLinearGradient(0, 0, 0, 390); wall.addColorStop(0, "#120D12"); wall.addColorStop(1, "#1D1519");
  g.fillStyle = wall; g.fillRect(0, 0, 1080, 390);
  for (let x = 0; x < 1080; x += 30) { g.fillStyle = (x / 30) % 2 ? "#1A1316" : "#17111A"; g.fillRect(x, 0, 30, 384); g.fillStyle = "#0E0A0D"; g.fillRect(x, 0, 2, 384); } // 세로 원목 루버
  g.fillStyle = "#3A2A22"; g.fillRect(0, 380, 1080, 4); g.fillStyle = "#0B0809"; g.fillRect(0, 384, 1080, 8);   // 걸레받이
  for (let r = 0, y = 392; y < 900; r++, y += 34) {                                                          // 호두나무 마루
    const off = (r % 3) * 70;
    for (let x = -off * 2, k = 0; x < 1080; x += 420, k++) { g.fillStyle = WOOD[(r + k) % 4]; g.fillRect(x, y, 420, 34); g.fillStyle = "#1A120F"; g.fillRect(x, y, 1, 34); }
    g.fillStyle = "#1A120F"; g.fillRect(0, y, 1080, 1); g.fillStyle = "rgba(255,200,150,.035)"; g.fillRect(0, y + 2, 1080, 2);
  }
  // 큰 화면: 얇은 베젤 + 아래 코랄 띠 + 벽에 번지는 빛
  const glow = g.createRadialGradient(540, 190, 80, 540, 190, 560); glow.addColorStop(0, "rgba(255,138,61,.16)"); glow.addColorStop(1, "rgba(255,138,61,0)");
  g.fillStyle = glow; g.fillRect(0, 0, 1080, 560);
  g.fillStyle = "#050405"; roundRect(138, 28, 804, 324, 12); g.fill();
  g.fillStyle = "#0E0F14"; g.fillRect(148, 38, 784, 304);
  g.fillStyle = CORAL; g.fillRect(400, 352, 280, 3);
  g.fillStyle = "#2A1F1B"; g.fillRect(250, 360, 580, 22); g.fillStyle = "#3A2A22"; g.fillRect(250, 360, 580, 3);        // 화면 아래 낮은 장
  for (const sx of [290, 760]) { g.fillStyle = "#120D0C"; g.fillRect(sx - 16, 364, 32, 14); g.fillStyle = Math.floor(t / 700 + sx) % 2 ? AMBER : "#7A4A2A"; g.fillRect(sx + 10, 368, 3, 3); } // 스피커
  drawDecor(t);
  for (const id of ["equity", "quant", "risk", "macro"]) {                                                     // 연구 책상 4개
    const [dx, dy] = CAST[id].desk, on = deskGlow[id] && t - deskGlow[id] < 900, busy = CAST[id].working;
    g.fillStyle = "#1B1416"; g.fillRect(dx - 30, dy + 4, 40, 36); g.fillStyle = "#2A2024"; g.fillRect(dx - 28, dy + 6, 36, 8);  // 의자
    g.fillStyle = "#0F0B0C"; g.fillRect(dx - 26, dy + 40, 6, 30); g.fillRect(dx + 2, dy + 40, 6, 30);
    g.fillStyle = "rgba(0,0,0,.35)"; g.fillRect(dx - 76, dy + 78, 156, 8);                                                  // 바닥 그림자
    g.fillStyle = "#6A4430"; g.fillRect(dx - 72, dy + 20, 144, 14); g.fillStyle = "#8A5A3E"; g.fillRect(dx - 72, dy + 20, 144, 3); // 원목 상판
    g.fillStyle = "#4A2F22"; g.fillRect(dx - 72, dy + 34, 144, 4);
    g.fillStyle = "#1A1214"; g.fillRect(dx - 66, dy + 38, 6, 40); g.fillRect(dx + 60, dy + 38, 6, 40);
    if (busy || on) { const c = g.createRadialGradient(dx + 45, dy - 6, 4, dx + 45, dy - 6, 90); c.addColorStop(0, "rgba(255,170,100,.28)"); c.addColorStop(1, "rgba(255,170,100,0)"); g.fillStyle = c; g.fillRect(dx - 50, dy - 100, 190, 190); }
    g.fillStyle = "#050405"; g.fillRect(dx + 16, dy - 28, 58, 42); g.fillStyle = on ? AMBER : busy ? "#2A1810" : "#151114"; g.fillRect(dx + 20, dy - 24, 50, 34); // 모니터
    if (busy && !on) { for (let i = 0; i < 4; i++) { const w = 10 + ((i * 13 + Math.floor(t / 180)) % 5) * 6; g.fillStyle = i % 2 ? AMBER : CORAL; g.fillRect(dx + 24, dy - 20 + ((i * 8 + Math.floor(t / 90)) % 28), w, 2); } }
    g.fillStyle = "#050405"; g.fillRect(dx + 42, dy + 14, 6, 6);
    g.fillStyle = "#2A2024"; g.fillRect(dx + 14, dy + 15, 40, 5);                                                            // 키보드
    g.fillStyle = "#121012"; g.fillRect(dx - 52, dy - 12, 3, 32); g.fillRect(dx - 52, dy - 14, 18, 3); g.fillStyle = busy ? AMBER : "#5A4030"; g.fillRect(dx - 38, dy - 12, 10, 5); // 스탠드
    g.fillStyle = "#EFE6DA"; g.fillRect(dx - 64, dy + 12, 20, 8); g.fillStyle = CORAL; g.fillRect(dx - 24, dy + 10, 8, 10);              // 노트 · 머그
    g.fillStyle = CAST[id].color; g.fillRect(dx + 64, dy - 26, 8, 8);                                                        // 역할 색 메모
  }
}
// 소품: 펜던트 조명 · 창밖 야경 · 시계 · 선반 · 큰 화분 · 러그
function drawDecor(t) {
  for (const wx of [20, 964]) {                                                     // 창: 밤 도시와 달
    g.fillStyle = "#0B0A14"; g.fillRect(wx, 84, 96, 160);
    const sky = g.createLinearGradient(0, 84, 0, 244); sky.addColorStop(0, "#151326"); sky.addColorStop(1, "#2A1A22"); g.fillStyle = sky; g.fillRect(wx + 4, 88, 88, 152);
    if (wx < 100) { g.fillStyle = "#F4E6CF"; g.beginPath(); g.arc(wx + 66, 112, 9, 0, Math.PI * 2); g.fill(); }
    [[0, 70], [16, 96], [32, 60], [48, 110], [64, 80], [78, 100]].forEach(([bx, h]) => { g.fillStyle = "#0A080E"; g.fillRect(wx + 4 + bx, 240 - h + 40, 16, h - 40);
      for (let j = 0; j < 4; j++) if ((bx + j * 7) % 3) { g.fillStyle = (Math.floor(t / 1500) + bx + j) % 7 ? "#7A5230" : AMBER; g.fillRect(wx + 8 + bx, 240 - h + 48 + j * 12, 4, 4); } });
    g.fillStyle = "#3A2A22"; g.fillRect(wx, 84, 96, 4); g.fillRect(wx, 240, 96, 6); g.fillRect(wx + 46, 84, 4, 160);
  }
  for (const sx of [14, 958]) {                                                     // 창 아래 선반과 책
    g.fillStyle = "#4A2F22"; g.fillRect(sx, 268, 108, 6);
    ["#EFE6DA", CORAL, "#8A5A3E", "#2A2024", AMBER, "#5A4030"].forEach((c, i) => { g.fillStyle = c; g.fillRect(sx + 8 + i * 15, 240 + (i % 3) * 5, 11, 28 - (i % 3) * 5); });
  }
  g.fillStyle = "#0B0809"; g.beginPath(); g.arc(1011, 46, 20, 0, Math.PI * 2); g.fill();       // 벽시계
  g.strokeStyle = AMBER; g.lineWidth = 2; g.beginPath(); g.arc(1011, 46, 17, 0, Math.PI * 2); g.stroke();
  const a = t / 4000; g.strokeStyle = "#EFE6DA"; g.beginPath(); g.moveTo(1011, 46); g.lineTo(1011 + Math.sin(a) * 13, 46 - Math.cos(a) * 13); g.moveTo(1011, 46); g.lineTo(1011 + Math.sin(a / 12) * 8, 46 - Math.cos(a / 12) * 8); g.stroke();
  g.fillStyle = "#2A2024"; roundRect(300, 500, 530, 140, 18); g.fill();                         // 러그 + 코랄 테두리
  g.strokeStyle = "rgba(255,138,61,.55)"; g.lineWidth = 3; roundRect(312, 510, 506, 120, 12); g.stroke();
  for (const [px, s] of [[62, 1], [1018, 1], [520, .7]]) {                                     // 큰 화분(테라코타)
    const py = px === 520 ? 840 : 690;
    g.fillStyle = "#2E5A40"; for (let i = 0; i < 6; i++) { g.save(); g.translate(px, py - 30 * s); g.rotate((i - 2.5) * 0.38); g.fillRect(-6 * s, -70 * s, 12 * s, 70 * s); g.restore(); }
    g.fillStyle = "#3E7A55"; for (let i = 0; i < 4; i++) { g.save(); g.translate(px, py - 30 * s); g.rotate((i - 1.5) * 0.5); g.fillRect(-4 * s, -56 * s, 8 * s, 56 * s); g.restore(); }
    g.fillStyle = "#A2553A"; g.fillRect(px - 22 * s, py - 30 * s, 44 * s, 40 * s); g.fillStyle = "#C46A48"; g.fillRect(px - 24 * s, py - 32 * s, 48 * s, 6 * s);
  }
  g.fillStyle = "#1B1416"; g.fillRect(890, 600, 70, 60); g.fillStyle = "#2A2024"; g.fillRect(890, 600, 70, 5);   // 커피 바
  g.fillStyle = "#0B0809"; g.fillRect(904, 572, 30, 28); g.fillStyle = CORAL; g.fillRect(926, 578, 4, 4); g.fillStyle = "#EFE6DA"; g.fillRect(912, 590, 10, 10);
  if (Math.floor(t / 900) % 3 === 0) { g.fillStyle = "rgba(255,230,210,.35)"; g.fillRect(916, 580 - (t / 90) % 10, 2, 8); }
}
function drawLights(t) {                                                                         // 바닥에 떨어진 따뜻한 빛 + 가장자리 어둡게
  for (const [lx, ly] of [[565, 580], [190, 800], [420, 800], [650, 800], [880, 800]]) {
    const c = g.createRadialGradient(lx, ly, 10, lx, ly, ly < 700 ? 300 : 150); c.addColorStop(0, "rgba(255,197,138,.10)"); c.addColorStop(1, "rgba(255,197,138,0)");
    g.fillStyle = c; g.fillRect(lx - 320, ly - 320, 640, 640);
  }
  const v = g.createRadialGradient(540, 470, 380, 540, 470, 820); v.addColorStop(0, "rgba(0,0,0,0)"); v.addColorStop(1, "rgba(0,0,0,.45)");
  g.fillStyle = v; g.fillRect(0, 0, 1080, 900);
}
function drawTable() {                                                                           // 호두나무 회의 테이블 + 노트북 넷
  g.fillStyle = "rgba(0,0,0,.4)"; roundRect(336, 600, 470, 18, 9); g.fill();
  g.fillStyle = "#4A2F22"; roundRect(330, 540, 470, 66, 12); g.fill();
  g.fillStyle = "#6A4430"; roundRect(330, 528, 470, 60, 12); g.fill();
  g.fillStyle = "#8A5A3E"; g.fillRect(348, 534, 434, 3); g.fillStyle = CORAL; g.fillRect(330, 586, 470, 2);
  for (const x of [380, 500, 620, 740]) { g.fillStyle = "#121012"; g.fillRect(x - 16, 548, 32, 4); g.fillStyle = "#1B1416"; g.fillRect(x - 14, 536, 28, 13); g.fillStyle = "rgba(255,170,100,.55)"; g.fillRect(x - 11, 539, 22, 8); }
}

// ---- 사람 상태 ----
const folks = {};
function resetFolks() {
  for (const [id, c] of Object.entries(CAST)) { folks[id] = { id, name: c.name, x: c.seat[0], y: c.seat[1], tx: c.seat[0], ty: c.seat[1], face: 1, walking: false, working: false, talking: false, look: 0 }; c.working = false; }
}
resetFolks();
function walk(id, [x, y]) { const f = folks[id]; if (!f) return; f.tx = x; f.ty = y; }

let last = performance.now();
function frame(t) {
  const dt = Math.min(50, t - last) / 1000; last = t;
  for (const f of Object.values(folks)) {
    const dx = f.tx - f.x, dy = f.ty - f.y, d = Math.hypot(dx, dy);
    if (d > 2) { const s = Math.min(d, 260 * dt * speed ** 0.5); f.x += (dx / d) * s; f.y += (dy / d) * s; f.walking = true; f.face = dx < -1 ? -1 : dx > 1 ? 1 : f.face; }
    else { f.x = f.tx; f.y = f.ty; f.walking = false; }
  }
  g.clearRect(0, 0, 1080, 900);
  drawRoom(t);
  const list = Object.values(folks).sort((a, b) => a.y - b.y);
  for (const f of list) if (f.y <= 560) drawFoldy(f, t);
  drawTable();
  for (const f of list) if (f.y > 560) drawFoldy(f, t);
  drawLights(t);
  for (const b of bubbles) { const f = folks[b.id]; if (f) { b.el.style.left = f.x + "px"; b.el.style.top = f.y - 70 + "px"; } }
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);

// ---- 말풍선 ----
const bubbles = [];
function say(id, text, kind = "", ms = 2600) {
  for (const b of bubbles.filter((b) => b.id === id)) drop(b);
  const el = document.createElement("div"); el.className = "bub " + kind; el.textContent = text; $("#bubbles").append(el);
  const b = { id, el }; bubbles.push(b); if (folks[id]) folks[id].talking = kind !== "tool";
  b.timer = setTimeout(() => drop(b), ms / Math.sqrt(speed));
}
function drop(b) { clearTimeout(b.timer); b.el.remove(); bubbles.splice(bubbles.indexOf(b), 1); if (folks[b.id]) folks[b.id].talking = false; }

// ---- 오른쪽: 명단 · 회의록 ----
const status = {};
function setStatus(id, s, cls) { status[id] = [s, cls]; renderRoster(); }
function renderRoster() {
  $("#roster").innerHTML = Object.entries(CAST).map(([id, c]) => `<div class="rm"><span class="dot" style="background:${c.color}"></span>${c.name}<span class="st ${status[id]?.[1] || ""}">${status[id]?.[0] || "대기"}</span></div>`).join("");
}
function log(id, text, dim = false) {
  const c = CAST[id] || { name: id === "boss" ? "대표" : id, color: "#B7C5D6" };
  const el = document.createElement("div"); el.className = "msg" + (dim ? " dim" : "");
  el.innerHTML = dim ? `<div class="t"></div>` : `<div class="n" style="color:${c.color}">${c.name}</div><div class="t"></div>`;
  el.querySelector(".t").textContent = dim ? `${c.name} · ${text}` : text;
  $("#log").append(el); $("#log").scrollTop = 1e9;
}

// ---- 큰 화면 ----
let cards = [], sym = null, holdUntil = 0; // 보고·정리 화면은 잠시 붙잡아 둔다
const esc = (s) => String(s).replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c]);
function now(html) { $("#scNow").innerHTML = html; }
function showCards() {
  if (holdUntil === Infinity) return;
  if (performance.now() < holdUntil) return void setTimeout(showCards, holdUntil - performance.now() + 50);
  now(`<div class="now-k">방금 들어온 자료</div><div class="cards">${cards.slice(-3).map((c) => `<div class="card"><div class="who">${esc(c.who)} · ${esc(c.src)}${c.asOf ? " · " + c.asOf : ""}</div><div class="what">${esc(c.what)}</div><div class="row">${(c.row || []).map((x) => `<span>${esc(x)}</span>`).join("")}</div></div>`).join("")}</div>`);
}
async function loadChart(symbol, day) { // day: 회의한 날. 재생할 때 그 뒤의 시세는 그리지 않는다
  sym = symbol; $("#scSym").innerHTML = `${symbol}<small>1년 일봉 종가</small>`;
  try {
    const p = await (await fetch(`/prices?symbol=${symbol}`)).json();
    const keep = p.dates.map((d, i) => d <= day && p.closes[i] != null); p.dates = p.dates.filter((_, i) => keep[i]); const cl = p.closes.filter((_, i) => keep[i]);
    if (cl.length < 20) throw new Error("no prices");
    const lo = Math.min(...cl), hi = Math.max(...cl), X = (i) => (i / (cl.length - 1)) * 400, Y = (v) => 165 - ((v - lo) / (hi - lo)) * 145;
    const d = cl.map((v, i) => `${i ? "L" : "M"}${X(i).toFixed(1)},${Y(v).toFixed(1)}`).join("");
    const iHi = cl.indexOf(hi), iLo = cl.lastIndexOf(lo);
    $("#chart").innerHTML = `<defs><linearGradient id="fill" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#FF8A3D" stop-opacity=".30"/><stop offset="1" stop-color="#FF8A3D" stop-opacity="0"/></linearGradient></defs>
      ${[0.25, 0.5, 0.75].map((r) => `<line x1="0" x2="400" y1="${15 + r * 165}" y2="${15 + r * 165}" stroke="rgba(255,200,150,.12)" stroke-width="1"/>`).join("")}
      <path d="${d}L400,190L0,190Z" fill="url(#fill)"/><path id="line" d="${d}" fill="none" stroke="#FFB070" stroke-width="2" vector-effect="non-scaling-stroke"/>
      <circle cx="${X(iHi)}" cy="${Y(hi)}" r="3" fill="#F2F7FA"/><circle cx="${X(iLo)}" cy="${Y(lo)}" r="3" fill="#F07C73"/>
      <text x="${Math.min(X(iHi) + 6, 330)}" y="${Y(hi) + 4}" fill="#B7C5D6" font-size="11">고점 ${hi.toFixed(2)}</text><text x="${Math.min(X(iLo) + 6, 330)}" y="${Y(lo) + 16}" fill="#F07C73" font-size="11">저점 ${lo.toFixed(2)}</text>`;
    $("#scSrc").textContent = `${p.source} · ${p.dates[0]} ~ ${p.dates.at(-1)} · 마지막 ${cl.at(-1).toFixed(2)}`;
  } catch { $("#scSrc").textContent = "시세를 불러오지 못했어요"; }
}

// ---- 이벤트 → 회의 ----
const runs = {}, mainOut = [];
// 근거 번호 [e7]은 남긴다 — TradingAgents 답의 핵심(숫자마다 출처 기록 번호)이라 화면에서도 보여야 한다
const clean = (s) => s.replace(/[`*#]/g, "").replace(/\s+([.,])/g, "$1");
function firstLines(report, n = 3) {
  const text = clean(report).split("\n").map((l) => l.trim()).filter((l) => l && !/^[-|:]+$/.test(l) && !l.startsWith("|") && !/^(핵심 결론|결론|요약)$/.test(l));
  return text.join(" ").split(/(?<=[다요](?:\s*\[e[\de,\s]+\])*\.)\s+/).slice(0, n);
}
function who(env) { return runs[env.run] || (env.run?.split(".")[1] in CAST ? env.run.split(".")[1] : "main"); }
const reported = [];

function handle(env) {
  const e = env.event, id = who(env);
  switch (e.type) {
    case "turn.started": {
      $("#question").textContent = e.question; log("boss", e.question); say("main", "회의 시작할게요"); walk("main", [196, 452]);
      setStatus("main", "진행 중", "work");
      const m = e.question.match(/\b[A-Z]{1,5}\b/); if (m) loadChart(m[0], env.ts.slice(0, 10));
      now(`<div class="now-k">오늘의 안건</div><div class="now-h">${esc(e.question)}</div>`); break;
    }
    case "session.started": $("#scTitle").textContent = `FARFOLD 리서치 룸 · ${e.model}`; break;
    case "plan.updated":
      now(`<div class="now-k">팀장 폴디의 계획</div><ul class="plan">${e.steps.map((s) => `<li class="${s.status}">${esc(s.text)}</li>`).join("")}</ul>`);
      if (e.steps.every((s) => s.status === "pending" || s.status === "active") && !$("#log").dataset.plan) { $("#log").dataset.plan = 1; log("main", "계획을 화면에 띄웠어요.\n" + e.steps.map((s, i) => `${i + 1}. ${s.text}`).join("\n")); }
      break;
    case "agent.started": if (e.agent !== "main") { runs[env.run] = e.agent in CAST ? e.agent : "main"; const a = runs[env.run]; CAST[a].working = true; folks[a].working = true; walk(a, CAST[a].desk); setStatus(a, "조사 중", "work"); } else runs[env.run] = "main"; break;
    case "tool.called":
      if (e.name === "run_agent") { const a = e.args?.agent; if (a in CAST) { say("main", `${CAST[a].name}, 부탁해요`); log("main", `${CAST[a].name}에게 맡김 — ${clean(String(e.args?.brief || e.args?.task || e.label || "")).slice(0, 120)}`); folks[a].look = 1; setTimeout(() => say(a, "네, 볼게요"), 500 / speed); } }
      else if (id !== "main" || !["update_plan", "recall_memory"].includes(e.name)) { const t = `${TOOL_KO[e.name] || e.name} · ${e.label}`; say(id, t, "tool", 1800); log(id, t, true); }
      break;
    case "tool.completed":
      if (id !== "main" && e.preview?.rows?.length) { deskGlow[id] = performance.now(); cards.push({ who: CAST[id].name, what: e.summary, row: e.preview.rows[0], src: e.source || "계산", asOf: e.asOf }); showCards(); }
      if (e.asOf) $("#scAsof").textContent = `기준일 ${e.asOf}`;
      break;
    case "tool.failed": if (id !== "main") log(id, `다시 계산 (${e.error.message.slice(0, 50)})`, true); break;
    case "notice": if (e.code === "model_retry") { say(id, "잠깐만요… 모델이 바빠요", "tool", 1600); } break;
    case "agent.capped": if (e.report && id !== "main") log(id, "정해진 단계만큼 조사하고, 모은 자료로 보고해요.", true); // 보고서가 있으면 아래로 이어진다
    case "agent.completed": {
      if (id === "main") break;
      if (!e.report) return handle({ ...env, event: { ...e, type: "agent.failed" } });
      const lines = firstLines(e.report); CAST[id].working = folks[id].working = false; setStatus(id, "보고 완료", "done");
      reported.push([id, lines[0]]);
      walk(id, PODIUM); folks[id].face = -1;
      setTimeout(() => { say(id, "보고드릴게요", "", 2200); holdUntil = performance.now() + 5200 / speed; now(`<div class="now-k">${CAST[id].name} 보고</div><div class="now-h">${esc(lines[0] || "")}</div><div class="now-p">${lines.slice(1).map(esc).join("<br>")}</div>`); log(id, lines.join(" ")); }, 900 / speed);
      setTimeout(() => walk(id, CAST[id].seat), 3800 / speed);
      break;
    }
    case "agent.failed": {
      const why = ERR_KO[e.error?.kind] || e.cap || "멈춤";
      if (id === "main") break;
      CAST[id].working = folks[id].working = false; setStatus(id, `멈춤 · ${why}`, "fail"); say(id, `${why}에 걸렸어요`); log(id, `조사를 끝내지 못했어요 — ${why}.`); walk(id, CAST[id].seat); break;
    }
    case "model.text.delta": if (id === "main") mainOut.push(e.text); break;
    case "turn.completed": {
      const lines = clean(e.answer).split("\n").map((l) => l.trim()).filter(Boolean);
      setStatus("main", "정리 완료", "done"); walk("main", [250, 452]); say("main", "정리하면 이래요", "", 3000); holdUntil = Infinity;
      now(`<div class="now-k">회의 정리${e.sources?.length ? ` · 출처 ${e.sources.length}개` : ""}</div><div class="now-h">${esc(lines[0] || "")}</div><div class="now-p">${lines.slice(1).map(esc).join("<br>")}</div>`);
      log("main", lines.join("\n")); for (const id of ["equity", "quant", "risk", "macro"]) setTimeout(() => walk(id, [folks[id].x, 470]), 200);
      break;
    }
    case "turn.failed": {
      const why = ERR_KO[e.error.kind] || e.error.kind; setStatus("main", `멈춤 · ${why}`, "fail"); say("main", `${why} 때문에 여기서 멈춰요`, "", 3500);
      holdUntil = Infinity; now(`<div class="now-k stop">회의 중단 · ${esc(why)}</div><div class="now-h">받은 보고 ${reported.length}건까지만 공개해요</div><div class="now-p">${reported.map(([id, l]) => `<b>${CAST[id].name}</b> ${esc((l || "").slice(0, 70))}`).join("<br>")}</div>`);
      log("main", `회의가 여기서 멈췄어요 — ${why}. 받은 보고 ${reported.length}건은 그대로 남겨요.`); break;
    }
  }
}

// ---- 재생 ----
let speed = 2, timer = null;
const SKIP = new Set(["model.text.delta", "model.reasoning.delta", "model.step.completed", "usage.updated", "memory.recalled", "session.started"]);
const HOLD = { "agent.completed": 4600, "agent.capped": 4600, "agent.failed": 1800, "tool.completed": 700, "tool.called": 450, "plan.updated": 2600, "turn.started": 2400 };
function reset() {
  clearTimeout(timer); for (const b of bubbles.slice()) drop(b); resetFolks(); cards = []; holdUntil = 0; reported.length = 0; mainOut.length = 0;
  for (const k in runs) delete runs[k]; for (const k in status) delete status[k]; renderRoster(); $("#log").innerHTML = ""; delete $("#log").dataset.plan; now("");
}
async function play(name) {
  reset(); $("#scMode").textContent = "재생"; $("#scMode").classList.remove("on");
  const lines = (await (await fetch(`/replays/${encodeURIComponent(name)}`)).text()).trim().split("\n").map((l) => JSON.parse(l));
  let i = 0;
  const step = () => {
    if (i >= lines.length) return;
    const env = lines[i++]; const e = env.event;
    if (e.type === "session.started") handle(env);
    if (!SKIP.has(e.type)) handle(env);
    const next = lines[i]; if (!next) return;
    const real = Date.parse(next.ts) - Date.parse(env.ts);
    const wait = SKIP.has(e.type) ? 0 : Math.max(HOLD[e.type] || 300, Math.min(real, 1400)) / speed;
    timer = setTimeout(step, wait);
  };
  step();
}

// ---- 실시간 ----
const live = new EventSource("/live");
live.onmessage = (m) => { const env = JSON.parse(m.data); if (env.event.type === "turn.started") { reset(); $("#scMode").textContent = "LIVE"; $("#scMode").classList.add("on"); } handle(env); };
live.addEventListener("end", (m) => {
  const d = JSON.parse(m.data); $("#scMode").textContent = "끝"; $("#scMode").classList.remove("on"); loadList(d.replay);
  if (d.why) log("main", `회의를 끝내지 못했어요 — ${d.why}`);
});
$("#ask").onsubmit = async (ev) => {
  ev.preventDefault(); const q = $("#q").value.trim(); if (!q) return;
  const r = await fetch("/ask", { method: "POST", body: JSON.stringify({ question: q, model: $("#model").value }) }); const j = await r.json();
  if (!r.ok) log("main", j.error || "시작하지 못했어요"); else $("#q").value = "";
};

// ---- 조작 ----
async function loadList(select) {
  const list = await (await fetch("/replays")).json();
  $("#replay").innerHTML = list.map((f) => `<option ${f === select ? "selected" : ""}>${f}</option>`).join("");
}
for (const b of document.querySelectorAll("[data-speed]")) b.onclick = () => { speed = +b.dataset.speed; document.querySelectorAll("[data-speed]").forEach((x) => x.classList.toggle("on", x === b)); };
$("#play").onclick = () => $("#replay").value && play($("#replay").value);
async function loadModels() {
  try {
    const { models, default: def } = await (await fetch("/models")).json();
    $("#model").replaceChildren(...models.map((m) => new Option(m.name, m.id, m.id === def, m.id === def)));
  } catch { $("#model").innerHTML = '<option value="">기본 모델</option>'; } // 인터넷이 없어도 재생은 된다
}
renderRoster();
loadModels();
loadList(new URLSearchParams(location.search).get("replay")).then(() => { const q = new URLSearchParams(location.search); if (q.get("speed")) speed = +q.get("speed"); if (q.has("autoplay") && $("#replay").value) play(q.get("replay") || $("#replay").value); });
