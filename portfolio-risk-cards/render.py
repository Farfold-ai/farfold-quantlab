"""results.json -> risk-cards.html (카드 5장). 표준 라이브러리만 씁니다.

사용법:
    python render.py results.json            # risk-cards.html 생성
    python render.py results.json -o out.html
    python render.py results.json --png      # Playwright가 있으면 risk-card-1..5.png도 저장

숫자 형식은 이 파일에서 정하고, 그리는 일은 HTML 안의 canvas 스크립트가 합니다.
"""
import argparse
import html
import json
import math
import sys
from datetime import date
from pathlib import Path

DEFAULT_NOTE = "과거 가격으로 계산한 결과 · 투자 권유 아님 · 예측 아님"
MINUS = "−"


def num(v, d):
    """소수 d자리, 음수는 유니코드 빼기 기호."""
    s = f"{abs(v):.{d}f}"
    return (MINUS + s) if v < 0 and float(s) != 0 else s


def pct(v, d):
    return num(v, d) + "%"


def signed(v, d, unit="%"):
    s = f"{abs(v):.{d}f}"
    if float(s) == 0:
        return s + unit
    return ("+" if v > 0 else MINUS) + s + unit


def times(v):
    """2.2197 -> '2.2', 5.0 -> '5'."""
    return f"{v:.1f}".rstrip("0").rstrip(".")


def scale_max(values):
    """막대 100% 자리. 최댓값보다 5% 넉넉하게 위로 반올림."""
    m = max([abs(v) for v in values] + [0.0001]) * 1.05
    step = 5 if m > 10 else 2.5 if m > 2 else 0.5
    return math.ceil(m / step) * step


def days_between(a, b):
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def need(d, key, where):
    if key not in d or d[key] is None:
        raise ValueError(f"results.json: '{where}.{key}' 값이 없습니다 (results.schema.md 참고)")
    return d[key]


def weight_desc(rows, key):
    ws = {r[key] for r in rows}
    return (f"{rows[0][key]:g}%", True) if len(ws) == 1 else ("custom", False)


def period_text(p):
    s = f"{need(p, 'start', 'period')} → {need(p, 'end', 'period')}"
    return s + (f" · {p['days']} days" if p.get("days") else "")


def card1(sec, note, names):
    given = need(sec, "rows", "diversification")
    rows = sorted(given, key=lambda r: r["risk_share"])
    if len(rows) < 2:
        raise ValueError("results.json: diversification.rows에는 종목이 2개 이상 있어야 합니다")
    top = rows[-2:]
    sc = scale_max([r["risk_share"] for r in rows])
    w, equal = weight_desc(rows, "weight")
    cap = sum(r["weight"] for r in top)
    risk = sum(r["risk_share"] for r in top)
    total = sum(r["risk_share"] for r in rows)
    return {
        "type": 1, "tint": "#D9468F", "en": "SKILL 01", "k": "위험이 몰린 곳", "note": note,
        "pill": f"위험 {pct(risk, 1)}", "pcol": "ORG",
        "stL": "prices.csv · " + " ".join(r["ticker"] for r in given) + (f" · {w} each" if equal else " · custom weights"),
        "stR": "skill 01 / 05",
        "prompt": ["/diversification", "prices.csv로 종목별 위험 기여도를 표로 정리해 주세요"],
        "logs": [["Using skill: diversification", ""], ["daily returns " + period_text(need(sec, "period", "diversification")), ""],
                 [f"risk contribution · {len(rows)} tickers · sorted ascending", ""],
                 [f"sum of risk share = {total:.1f}%", "ok"]],
        "rows": [{"t": r["ticker"], "w": f"{r['weight']:g}%", "v": pct(r["risk_share"], 1),
                  "p": r["risk_share"] / sc, "hot": any(r is t for t in top)} for r in rows],
        "top": {"label": " + ".join(r["ticker"] for r in top), "cap": pct(cap, 1), "capP": cap / 100, "risk": pct(risk, 1)},
        "summary": f"종목별 위험 기여도. 위 두 종목 {' + '.join(names.get(r['ticker'], r['ticker']) for r in top)}: 투자 비중 {pct(cap, 1)}, 위험 기여도 {pct(risk, 1)}",
    }


def card2(sec, note, acct, wlabel):
    conf = sec.get("confidence", 95)
    vals = [("normal", need(sec, "var_normal", "forward_risk")), ("historical", need(sec, "var_historical", "forward_risk"))]
    rows = [{"k": f"VaR{conf} · {m}", "a": abs(v), "hot": False, "v": v} for m, v in vals]
    big = sec.get("big_day")
    if big:
        rows.append({"k": f"{need(big, 'date', 'forward_risk.big_day')} actual", "a": abs(big["change"]), "hot": True, "v": big["change"]})
    sc = scale_max([r["a"] for r in rows])
    for r in rows:
        r["p"] = r["a"] / sc
        r["pv"] = pct(-abs(r["v"]), 2)
        r["krw"] = (num(-abs(r["v"]) * acct / 100 / 10000, 1) + "만") if acct else ""
        del r["a"], r["v"]
    ratio = abs(big["change"]) / abs(vals[0][1]) if big else None
    return {
        "type": 2, "tint": "#3B6FD8", "en": "SKILL 02", "k": "하루 손실 기준선", "note": note,
        "pill": f"기준선의 {times(ratio)}배" if big else f"VaR{conf} {pct(-abs(vals[0][1]), 2)}", "pcol": "YEL",
        "stL": f"prices.csv · {wlabel} · FX excluded", "stR": "skill 02 / 05",
        "prompt": ["/forward-risk", "계좌의 하루 손실 기준선을 표로 정리해 주세요"],
        "logs": [["Using skill: forward-risk", ""], ["daily returns " + period_text(need(sec, "period", "forward_risk")), ""],
                 [f"VaR {conf}% · 1 day · normal / historical", ""], ["2 methods computed", "ok"]],
        "rows": rows, "krw": bool(acct),
        "ratio": [f"{abs(big['change']):.2f} / {abs(vals[0][1]):.2f}", "×" + f"{ratio:.1f}"] if big else None,
        "label": (big or {}).get("label", ""),
        "summary": "하루 VaR " + ", ".join(f"{r['k']} {r['pv']}" for r in rows),
    }


def card3(sec, note):
    rows = sorted(need(sec, "rows", "historical_risk"), key=lambda r: r["max_drawdown"])
    if not rows:
        raise ValueError("results.json: historical_risk.rows가 비어 있습니다")
    p = need(sec, "period", "historical_risk")
    w = rows[0]
    dd = -abs(w["max_drawdown"])
    rec = w.get("recovered")
    sc = scale_max([r["max_drawdown"] for r in rows])
    tick = " ".join(r["ticker"] for r in rows)
    ask = f"{w['ticker']}의" if len(rows) == 1 else "종목별"
    return {
        "type": 3, "tint": "#C0843A", "en": "SKILL 03", "k": "가장 크게 빠진 폭", "note": note,
        "pill": f"최대 낙폭 {pct(dd, 1)}", "pcol": "YEL",
        "stL": f"{tick} · adj close · {p['start']} → {p['end']}", "stR": "skill 03 / 05",
        "prompt": ["/historical-risk", f"{ask} 최대 낙폭과 회복 날짜를 표로 정리해 주세요"],
        "logs": [["Using skill: historical-risk", ""], [f"{tick} adj close · {p['start']} → {p['end']}", ""],
                 ["max drawdown found", "ok"]],
        "kpi": [["MAX DD" + ("" if len(rows) == 1 else f" · {w['ticker']}"), pct(dd, 1)],
                ["TO BREAKEVEN", f"+{(1 / (1 + dd / 100) - 1) * 100:.0f}%"],
                ["TROUGH → RECOVERED", f"{days_between(w['trough'], rec):,} days" if rec else "not yet"],
                ["PEAK → RECOVERED", f"{days_between(w['peak'], rec):,} days" if rec else "not yet"]],
        "rows": [{"t": r["ticker"], "peak": r["peak"], "trough": r["trough"], "v": pct(-abs(r["max_drawdown"]), 1),
                  "p": abs(r["max_drawdown"]) / sc, "rec": r.get("recovered") or "not recovered", "hot": r is w} for r in rows],
        "summary": "종목별 최대 낙폭: " + ", ".join(f"{r['ticker']} {pct(-abs(r['max_drawdown']), 1)}" for r in rows),
    }


def card4(sec, note, wlabel):
    base, rec = need(sec, "base", "volatility"), need(sec, "recent", "volatility")
    sc = scale_max([base["std"], rec["std"]])
    ratio = rec["std"] / base["std"]
    rows = [{"k": f"{b['start']} ~ {b['end']}", "n": str(b.get("days", "")), "v": pct(b["std"], 2), "p": b["std"] / sc, "hot": i == 1}
            for i, b in enumerate((base, rec))]
    return {
        "type": 4, "tint": "#8B5CF6", "en": "SKILL 04", "k": "요즘 출렁임", "note": note,
        "pill": f"평소의 약 {times(ratio)}배", "pcol": "YEL",
        "stL": f"prices.csv · {wlabel} · daily std", "stR": "skill 04 / 05",
        "prompt": ["/volatility-modeling", "계좌의 하루 등락 표준편차를 평소와 비교해 주세요"],
        "logs": [["Using skill: volatility-modeling", ""], [f"account daily returns · {wlabel}", ""],
                 ["window A " + period_text(base), ""], ["window B " + period_text(rec), ""], ["std compared", "ok"]],
        "rows": rows, "ratio": [f"{rec['std']:.2f} / {base['std']:.2f}", "×" + f"{ratio:.1f}"],
        "notes": list(sec.get("notes", []))[:2],
        "summary": f"하루 등락 표준편차: 평소 {pct(base['std'], 2)}, 최근 {pct(rec['std'], 2)}",
    }


def card5(sec, note, names):
    rows = need(sec, "rows", "rebalancing")
    start, asof = need(sec, "start", "rebalancing"), need(sec, "asof", "rebalancing")
    sw, equal = weight_desc(rows, "start_weight")
    sc = scale_max([r["weight"] for r in rows] + [r["start_weight"] for r in rows])
    hot = max(rows, key=lambda r: abs(r["weight"] - r["start_weight"]))
    total = sum(r["weight"] for r in rows)
    return {
        "type": 5, "tint": "#F5A524", "en": "SKILL 05", "k": "달라진 비중", "note": note,
        "pill": f"{names.get(hot['ticker'], hot['ticker'])} {pct(hot['weight'], 2)}", "pcol": "YEL",
        "stL": f"start {start} · " + (f"{sw} each" if equal else "custom weights") + " · no trades", "stR": "skill 05 / 05",
        "prompt": ["/rebalancing", (f"{sw}씩" if equal else "처음 비중으로") + " 넣고 그대로 둔 계좌의 비중 변화를 표로 정리해 주세요"],
        "logs": [["Using skill: rebalancing", ""], [f"start {start} close · " + (f"{sw} each" if equal else "custom weights") + " · no trades", ""],
                 [f"as of {asof} · drift vs " + (f"target {sw}" if equal else "start weights"), ""],
                 [f"weights sum {total:.2f}%", "ok"]],
        "dates": [start, asof],
        "rows": [{"t": r["ticker"], "s": f"{r['start_weight']:g}%", "sp": r["start_weight"] / sc, "v": pct(r["weight"], 2),
                  "p": r["weight"] / sc, "d": signed(r["weight"] - r["start_weight"], 2, "%p"), "hot": r is hot} for r in rows],
        "foot": f"dashed line = start {sw}" if equal else "dashed line = start weight",
        "summary": "처음 대비 지금 비중: " + ", ".join(f"{r['ticker']} {pct(r['weight'], 2)}" for r in rows),
    }


def build_cards(data):
    # 표를 받은 스킬만 카드로 그린다(스킬 하나씩 진행하며 다시 그리는 용도)
    note = data.get("note") or DEFAULT_NOTE
    names = data.get("names", {})
    acct = data.get("account_krw")
    n = lambda s: s.get("note") or note
    # 비중 표시는 스킬 1의 비중, 없으면 스킬 5의 처음 비중을 쓴다
    src = [(data[k]["rows"], f) for k, f in (("diversification", "weight"), ("rebalancing", "start_weight")) if data.get(k)]
    wlabel = "custom weights"
    if src:
        w, equal = weight_desc(*src[0])
        wlabel = f"equal weight {w}" if equal else wlabel
    makers = [("diversification", lambda d: card1(d, n(d), names)),
              ("forward_risk", lambda d: card2(d, n(d), acct, wlabel)),
              ("historical_risk", lambda d: card3(d, n(d))),
              ("volatility", lambda d: card4(d, n(d), wlabel)),
              ("rebalancing", lambda d: card5(d, n(d), names))]
    cards = [make(data[key]) for key, make in makers if data.get(key)]
    if not cards:
        raise ValueError("results.json: 카드로 그릴 표가 하나도 없습니다 (results.schema.md 참고)")
    return cards


def render_html(data):
    cards = build_cards(data)
    # </script> 탈출 방지: '<'를 모두 이스케이프
    payload = json.dumps(cards, ensure_ascii=False).replace("<", "\\u003c")
    canvases = "\n".join(
        f'<canvas id="card{i + 1}" width="1200" height="820" role="img" aria-label="{html.escape(c["k"] + ". " + c["summary"])}"></canvas>'
        for i, c in enumerate(cards))
    return TEMPLATE.replace("{{CANVASES}}", canvases).replace("{{DATA}}", payload)


def save_png(html_path):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("PNG 저장은 건너뜁니다. Playwright가 없습니다. 필요하면 아래 두 줄을 실행한 뒤 다시 --png를 붙이세요.\n"
              "  pip install playwright\n  python -m playwright install chromium")
        return []
    out = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1240, "height": 900})
        page.goto(html_path.resolve().as_uri())
        page.wait_for_function("window.__ready === true", timeout=15000)
        for i in range(1, 6):
            f = html_path.with_name(f"risk-card-{i}.png")
            page.locator(f"#card{i}").screenshot(path=str(f))
            out.append(f)
        b.close()
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="results.json을 카드 5장 HTML로 그립니다")
    ap.add_argument("results", help="results.json 경로")
    ap.add_argument("-o", "--out", default="risk-cards.html", help="출력 HTML (기본 risk-cards.html)")
    ap.add_argument("--png", action="store_true", help="Playwright가 있으면 PNG 5장도 저장")
    a = ap.parse_args(argv)
    try:
        data = json.loads(Path(a.results).read_text(encoding="utf-8"))
        doc = render_html(data)
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"오류: {e}", file=sys.stderr)
        return 1
    out = Path(a.out)
    out.write_text(doc, encoding="utf-8")
    print(f"저장했습니다: {out} (브라우저로 여세요)")
    if a.png:
        for f in save_png(out):
            print(f"저장했습니다: {f}")
    return 0


TEMPLATE = r"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Risk cards</title>
<!-- 폰트: Pretendard(OFL-1.1, jsDelivr), JetBrains Mono · Press Start 2P(OFL-1.1, Google Fonts). 못 불러오면 시스템 폰트 -->
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400..800&family=Press+Start+2P&display=swap">
<style>*{margin:0}body{background:#E2E8F0;padding:20px;display:flex;flex-direction:column;align-items:center;gap:20px}
canvas{display:block;max-width:100%;height:auto;box-shadow:0 1px 3px rgba(15,23,42,.2)}</style></head><body>
{{CANVASES}}
<script id="data" type="application/json">{{DATA}}</script>
<script>
const CARDS=JSON.parse(document.getElementById('data').textContent);
const CW=1200,CH=820;
const PRE="'Pretendard Variable',Pretendard,'Apple SD Gothic Neo','Malgun Gothic',sans-serif";
const PIX="'Press Start 2P',ui-monospace,Consolas,monospace",MONO="'JetBrains Mono',ui-monospace,Consolas,monospace";
const C={TXT:'#E6EAF0',MU:'#8A93A3',DIM:'#4A5262',GRY:'#7C8594',YEL:'#F5C542',GRN:'#3DDC97',ORG:'#FF9F43',BLU:'#5AA9FF'};
const {TXT,MU,DIM,GRY,YEL,GRN,ORG,BLU}=C;
let x;
function rr(a,b,w,h,r){x.beginPath();x.roundRect(a,b,w,h,r)}
function tx(s,a,b,sz,col=TXT,wt=500,al='left',fam=MONO){x.font=`${wt} ${sz}px ${fam}`;x.fillStyle=col;x.textAlign=al;x.textBaseline='middle';x.fillText(s,a,b);return x.measureText(s).width}
const ko=(s,a,b,sz,col=TXT,wt=700,al='left')=>tx(s,a,b,sz,col,wt,al,PRE);
const px=(s,a,b,sz,col=TXT,al='left')=>tx(String(s).replace(/−/g,'-'),a,b,sz,col,400,al,PIX);// 픽셀 폰트에 U+2212가 없어 하이픈으로
function hair(a,b,c,d,al=.08,col='255,255,255',dash=null){x.save();x.strokeStyle=`rgba(${col},${al})`;x.lineWidth=1;if(dash)x.setLineDash(dash);x.beginPath();x.moveTo(a,b);x.lineTo(c,d);x.stroke();x.restore()}
function pill(rx,cy,s,col){x.save();x.font=`800 20px ${PRE}`;const w=x.measureText(s).width+50,l=rx-w;rr(l,cy-18,w,36,18);x.fillStyle=col+'22';x.fill();x.strokeStyle=col;x.lineWidth=1.5;x.stroke();
 x.beginPath();x.arc(l+19,cy,5,0,7);x.fillStyle=col;x.fill();ko(s,l+31,cy+1,20,col,800);x.restore()}
function pbar(a,b,w,h,p,col,cell=12){const n=Math.floor(w/cell),k=n*Math.max(0,Math.min(1,p));for(let i=0;i<n;i++){x.fillStyle=i<Math.floor(k)?col:(i<k?col+'88':'rgba(255,255,255,.05)');x.fillRect(a+i*cell,b,cell-3,h)}}
function stage(c){const g=x.createLinearGradient(0,0,0,CH);g.addColorStop(0,'#F8FAFC');g.addColorStop(1,'#EAF0F6');x.fillStyle=g;x.fillRect(0,0,CW,CH);
 const r=x.createRadialGradient(CW,0,0,CW,0,760);r.addColorStop(0,c.tint+'40');r.addColorStop(1,c.tint+'00');x.fillStyle=r;x.fillRect(0,0,CW,CH);
 x.fillStyle=c.tint;x.fillRect(40,34,14,14);const w=tx(c.en,64,42,22,'#0B1220',400,'left',PIX);ko(c.k,64+w+16,43,20,'#64748B',700);
 ko(c.note,CW/2,CH-22,15,'#64748B',600,'center')}
const WX=40,WY=72,WW=1120,WH=700;
function win(c,tabs){x.save();x.shadowColor='rgba(15,23,42,.30)';x.shadowBlur=50;x.shadowOffsetY=20;rr(WX,WY,WW,WH,16);x.fillStyle='#0E1116';x.fill();x.restore();
 x.save();rr(WX,WY,WW,WH,16);x.clip();x.fillStyle=c.tint+'0C';x.fillRect(WX,WY,WW,WH);x.fillStyle='#1C2028';x.fillRect(WX,WY,WW,50);
 ['#FF5F57','#FEBC2E','#28C840'].forEach((k,i)=>{x.beginPath();x.arc(WX+26+i*22,WY+25,6.5,0,7);x.fillStyle=k;x.fill()});tx('claude — ~/risk',WX+100,WY+26,16,'#8B93A1',500);
 let X=WX+18;tabs.forEach((s,i)=>{x.font=`500 15px ${MONO}`;const w=x.measureText(s).width+32;x.fillStyle=i===0?'#171C26':'transparent';x.fillRect(X,WY+50,w,36);tx(s,X+16,WY+69,15,i===0?TXT:MU,500);if(i===0){x.fillStyle=ORG;x.fillRect(X,WY+83,w,3)}X+=w});hair(WX,WY+86,WX+WW,WY+86,.1);
 x.fillStyle='#14181F';x.fillRect(WX,WY+WH-40,WW,40);x.fillStyle=GRN;x.fillRect(WX+20,WY+WH-25,9,9);tx(c.stL,WX+40,WY+WH-20,14,MU,500);tx(c.stR,WX+WW-22,WY+WH-20,14,MU,500,'right');x.restore();
 rr(WX,WY,WW,WH,16);x.strokeStyle='rgba(255,255,255,.10)';x.lineWidth=1;x.stroke();pill(WX+WW-18,WY+25,c.pill,C[c.pcol]);return{X:WX+30,Y:WY+104,R:WX+WW-30,B:WY+WH-56}}
function run(B,c){rr(B.X,B.Y,B.R-B.X,52,10);x.strokeStyle=ORG+'88';x.lineWidth=1.5;x.stroke();tx('>',B.X+18,B.Y+27,20,ORG,700);
 const w=tx(c.prompt[0],B.X+44,B.Y+27,18,ORG,600);ko(c.prompt[1],B.X+44+w+10,B.Y+28,19,'#fff',600);
 c.logs.forEach(([s,ok],i)=>{const Y=B.Y+82+i*27;if(i===0){x.beginPath();x.arc(B.X+8,Y,5,0,7);x.fillStyle=GRN;x.fill();tx(s,B.X+22,Y,16,'#fff',600)}else tx((ok?'✓ ':'  ')+s,B.X+8,Y,15,ok?GRN:MU,500)});
 const y=B.Y+82+c.logs.length*27+4;hair(B.X,y,B.R,y,.1);return y+20}
function head(B,y,cols){cols.forEach(([s,X,al])=>tx(s,B.X+X,y,13,MU,600,al||'left'))}
// 행 높이: 종목이 많으면 줄여서 창 안에 맞춘다
function fit(avail,n,max){return Math.min(max,avail/Math.max(n,1))}
function hl(B,Y,h,rgb){rr(B.X-10,Y-h/2,B.R-B.X+20,h,6);x.fillStyle=`rgba(${rgb},.10)`;x.fill()}

const FIG={
1(c){stage(c);const B=win(c,['terminal','prices.csv']);let y=run(B,c);
 head(B,y,[['TICKER',0],['WEIGHT',150],['RISK SHARE',300]]);y+=16;hair(B.X,y,B.R,y,.08);
 const h=fit(B.B-y-60,c.rows.length,44),f=Math.min(20,h-8);
 c.rows.forEach((r,i)=>{const Y=y+h/2+8+i*h;if(r.hot)hl(B,Y,h-6,'255,159,67');
  tx(r.t,B.X,Y,f,'#fff',700);px(r.w,B.X+150,Y,Math.min(14,f),MU);pbar(B.X+300,Y-Math.min(10,f/2),560,Math.min(20,f),r.p,r.hot?ORG:BLU,12);px(r.v,B.R,Y,Math.min(15,f),r.hot?ORG:TXT,'right')});
 const yb=y+h/2+8+c.rows.length*h+4;hair(B.X,yb,B.R,yb,.1);tx(c.top.label,B.X,yb+26,15,TXT,700);tx('CAPITAL',B.X+(c.top.label.length>11?250:150),yb+26,13,MU,600);
 pbar(B.X+300,yb+18,240,16,c.top.capP,GRY,12);px(c.top.cap,B.X+560,yb+26,14,TXT);tx('RISK SHARE',B.X+680,yb+26,13,MU,600);px(c.top.risk,B.R,yb+26,22,ORG,'right')},
2(c){stage(c);const B=win(c,['terminal','prices.csv']);let y=run(B,c);
 const cols=[['METHOD',0],['DAY LOSS',380],['% OF ACCOUNT',B.R-B.X-(c.krw?150:0),'right']];if(c.krw)cols.push(['KRW',B.R-B.X,'right']);head(B,y,cols);y+=16;hair(B.X,y,B.R,y,.08);
 c.rows.forEach((r,i)=>{const Y=y+40+i*62;if(r.hot)hl(B,Y,50,'245,197,66');
  tx(r.k,B.X,Y,18,r.hot?'#fff':TXT,700);pbar(B.X+380,Y-11,420,22,r.p,r.hot?YEL:BLU,12);px(r.pv,B.R-(c.krw?150:0),Y,15,r.hot?YEL:TXT,'right');if(c.krw)ko(r.krw,B.R,Y+1,19,r.hot?YEL:TXT,800,'right')});
 if(c.ratio){const yb=y+40+c.rows.length*62;hair(B.X,yb,B.R,yb,.1);tx(c.ratio[0],B.X,yb+40,15,MU,600);px(c.ratio[1],B.X+190,yb+40,26,YEL);tx(c.label,B.R,yb+40,14,MU,500,'right')}},
3(c){stage(c);const B=win(c,['terminal','prices.csv']);let y=run(B,c);const kw=(B.R-B.X)/4;
 c.kpi.forEach(([k,v],i)=>{tx(k,B.X+i*kw,y,12,MU,600);px(v,B.X+i*kw,y+30,i?17:22,i?TXT:YEL)});y+=70;
 head(B,y,[['TICKER',0],['PEAK',150],['TROUGH',310],['MAX DD',470],['RECOVERED',B.R-B.X,'right']]);y+=16;hair(B.X,y,B.R,y,.08);
 const h=fit(B.B-y-10,c.rows.length,52),f=Math.min(20,h-8);
 c.rows.forEach((r,i)=>{const Y=y+h/2+8+i*h;if(r.hot)hl(B,Y,h-6,'245,197,66');
  tx(r.t,B.X,Y,f,'#fff',700);px(r.peak,B.X+150,Y,Math.min(12,f),MU);px(r.trough,B.X+310,Y,Math.min(12,f),MU);
  pbar(B.X+470,Y-Math.min(10,f/2),300,Math.min(20,f),r.p,r.hot?YEL:GRY,12);px(r.v,B.X+880,Y,Math.min(15,f),r.hot?YEL:TXT,'right');px(r.rec,B.R,Y,Math.min(12,f),r.rec[0]==='n'?DIM:BLU,'right')})},
4(c){stage(c);const B=win(c,['terminal','prices.csv']);let y=run(B,c);
 head(B,y,[['WINDOW',0],['DAYS',290],['DAILY STD',400]]);y+=16;hair(B.X,y,B.R,y,.08);
 c.rows.forEach((r,i)=>{const Y=y+44+i*70;if(r.hot)hl(B,Y,56,'245,197,66');
  tx(r.k,B.X,Y,17,r.hot?'#fff':TXT,700);px(r.n,B.X+290,Y,15,MU);pbar(B.X+400,Y-13,450,26,r.p,r.hot?YEL:BLU,12);px(r.v,B.R,Y,17,r.hot?YEL:TXT,'right')});
 const yb=y+44+2*70;hair(B.X,yb,B.R,yb,.1);tx(c.ratio[0],B.X,yb+40,15,MU,600);px(c.ratio[1],B.X+190,yb+40,26,YEL);
 c.notes.forEach((s,i)=>tx(s,B.R,yb+40+i*28,14,i?DIM:MU,500,'right'))},
5(c){stage(c);const B=win(c,['terminal','prices.csv']);let y=run(B,c);const bx=B.X+330,bw=480;
 head(B,y,[['TICKER',0],[c.dates[0],130],[c.dates[1],bx-B.X],['DRIFT',B.R-B.X,'right']]);y+=16;hair(B.X,y,B.R,y,.08);
 const h=fit(B.B-y-30,c.rows.length,46),f=Math.min(20,h-8);
 c.rows.forEach((r,i)=>{const Y=y+h/2+7+i*h;if(r.hot)hl(B,Y,h-6,'245,197,66');
  tx(r.t,B.X,Y,f,'#fff',700);px(r.s,B.X+130,Y,Math.min(14,f),MU);pbar(bx,Y-Math.min(10,f/2),bw,Math.min(20,f),r.p,r.hot?YEL:GRY,12);
  const lx=bx+Math.min(1,r.sp)*bw;hair(lx,Y-h/2+7,lx,Y+h/2-7,.5,'255,255,255',[3,3]);
  px(r.v,bx+bw+110,Y,Math.min(14,f),r.hot?YEL:TXT,'right');px(r.d,B.R,Y,Math.min(14,f),r.hot?YEL:MU,'right')});
 tx(c.foot,bx+bw/2,y+7+c.rows.length*h+16,12,DIM,500,'center')}
};
function drawAll(){CARDS.forEach((c,i)=>{x=document.getElementById('card'+(i+1)).getContext('2d');x.clearRect(0,0,CW,CH);FIG[c.type](c)});window.__ready=true}
// 폰트를 기다리되 3초 넘으면 시스템 폰트로 그린다
const wait=Promise.all([`400 20px 'Press Start 2P'`,`500 20px 'JetBrains Mono'`,`700 20px 'Pretendard Variable'`].map(f=>document.fonts.load(f,'A가').catch(()=>null)));
Promise.race([wait,new Promise(r=>setTimeout(r,3000))]).then(drawAll);
</script></body></html>
"""

if __name__ == "__main__":
    sys.exit(main())
