"""aihf 2.7.2를 Yahoo Finance 데이터로 실행합니다 (FARFOLD 교육용 판).

    python aihf_yahoo.py --set-key
    python aihf_yahoo.py --check
    python aihf_yahoo.py backtest earnings-drift.yaml --universe AAPL,MSFT,NVDA
    python aihf_yahoo.py --model gemini-3.8-flash backtest five-analysts.yaml --universe NVDA
    python aihf_yahoo.py analyze NVDA            (분석가 다섯 명에게 한 번씩, --date YYYY-MM-DD 선택)
    --yes                                        (무료 하루 한도 20회를 넘어도 묻지 않고 실행)

명령 인자는 원래 `aihf`와 같습니다. 바뀌는 것은 데이터 출처 하나입니다.
원본: https://github.com/virattt/ai-hedge-fund (MIT License)

근사 처리 두 가지:
- Yahoo 재무제표에는 공시일이 없습니다. 분기는 기간 말 45일 뒤, 연간은 60일 뒤에 공개된 것으로 봅니다.
- 가격은 분할·배당을 반영한 수정주가입니다.
"""
import logging
import os
import subprocess
import sys

# 한국어 Windows(cp949)는 aihf 설정 파일(UTF-8)을 읽다가 멈춥니다. UTF-8 모드로 다시 실행합니다.
if __name__ == "__main__" and os.name == "nt" and not sys.flags.utf8_mode:
    try:
        sys.exit(subprocess.call([sys.executable, "-X", "utf8", *sys.argv]))
    except KeyboardInterrupt:
        sys.exit(130)

import json
from datetime import timedelta
from pathlib import Path

import pandas as pd
import yfinance as yf

import hedge_fund.run as run
from hedge_fund.backtesting.fund import rebalance_grid
from hedge_fund.data.cached import DEFAULT_CACHE_DIR
from hedge_fund.data.client import CallMeter
from hedge_fund.data.models import CompanyFacts, EarningsData, EarningsRecord, FinancialMetrics, Price
from hedge_fund.data.sessions import completed_through, session_closes
from hedge_fund.features.snapshot import InsufficientData
from hedge_fund.fund import Fund, load_spec, normalize_universe
from hedge_fund.llm import env_var_for, load_api_models, prompt_key, provider_for
from hedge_fund.paper import Ledger, load_deployed
from hedge_fund.paths import PAPER_DIR, RESEARCH_DIR
from hedge_fund.pipeline.session import is_rebalance_session
from hedge_fund.signals import ALPHA_MODEL_REGISTRY, LLMAgent
from hedge_fund.tui.keys import apply_credentials
from hedge_fund.tui.shared import BACKTEST_DAYS


def num(df, row, cols):
    """재무제표 한 줄을 여러 기간 더한 값. 빈 칸이 하나라도 있으면 None."""
    try:
        vals = [df.at[row, c] for c in cols]
    except KeyError:
        return None
    return None if any(pd.isna(v) for v in vals) else float(sum(vals))


def div(a, b):
    return a / b if a is not None and b else None


class YahooClient:
    """aihf의 Financial Datasets 클라이언트 자리에 들어가는 Yahoo 클라이언트."""

    def __init__(self, meter=None, **_):
        self.meter = meter or CallMeter()
        self.cache = {}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def __getattr__(self, name):  # 뉴스·내부자 거래·스크리너·실시간 시세는 Yahoo판에 없습니다
        def missing(*_, **__):
            raise NotImplementedError(f"Yahoo판은 {name} 기능을 지원하지 않습니다 "
                                      "(--universe로 종목을 정하고 하루 단위 펀드로 실행하세요)")
        return missing

    def once(self, key, fetch):
        """종목마다 Yahoo에 한 번만 묻고 결과를 다시 씁니다."""
        if key not in self.cache:
            self.meter.record(f"yahoo://{key}")
            self.cache[key] = fetch()
        return self.cache[key]

    def get_prices(self, ticker, start_date, end_date, interval="day", interval_multiplier=1):
        if interval != "day":
            raise NotImplementedError("Yahoo판은 일봉만 지원합니다 (분 단위 펀드는 실행할 수 없습니다)")
        df = self.once(("prices", ticker), lambda: yf.Ticker(ticker).history(period="10y", auto_adjust=True))
        if df.empty:
            raise RuntimeError(f"Yahoo에서 {ticker} 가격을 받지 못했습니다. 인터넷 연결과 종목 코드를 확인하세요.")
        return [Price(open=r.Open, high=r.High, low=r.Low, close=r.Close, volume=int(r.Volume), time=d)
                for d, r in zip(df.index.strftime("%Y-%m-%d"), df.itertuples()) if start_date <= d <= end_date]

    def get_company_facts(self, ticker):
        info = self.once(("info", ticker), lambda: yf.Ticker(ticker).info)
        return CompanyFacts(ticker=ticker, name=info.get("longName"), sector=info.get("sector"),
                            industry=info.get("industry")) if info.get("longName") else None

    def get_earnings_history(self, ticker, limit=12):
        """실적 발표일마다 EPS 실제값과 예상값을 비교해 BEAT/MISS/MEET을 붙입니다."""
        t = yf.Ticker(ticker)
        ed = self.once(("earnings", ticker), lambda: t.get_earnings_dates(limit=40))
        quarter_months = {c.month for c in t.quarterly_income_stmt.columns}  # 예: 엔비디아 1·4·7·10월
        out = []
        for when, r in ed.sort_index(ascending=False).iterrows():
            if pd.isna(r["Reported EPS"]) or pd.isna(r["EPS Estimate"]):
                continue  # 아직 발표 전이거나 비교할 예상값이 없음
            day = when.date()
            period_end = day.replace(day=1) - timedelta(days=1)  # 발표 직전 회계 분기 말
            while period_end.month not in quarter_months:
                period_end = period_end.replace(day=1) - timedelta(days=1)
            surprise = ("BEAT" if r["Reported EPS"] > r["EPS Estimate"] else
                        "MISS" if r["Reported EPS"] < r["EPS Estimate"] else "MEET")
            out.append(EarningsRecord(ticker=ticker, report_period=str(period_end), filing_date=str(day),
                                      source_type="8-K",  # 실적 발표. pead 모델이 읽는 이름
                                      quarterly=EarningsData(eps_surprise=surprise)))
        return out[:limit]

    def get_financial_metrics(self, ticker, end_date, period="ttm", limit=10):
        rows = self.once(("metrics", ticker), lambda: self.build_metrics(ticker))
        return [m for m in rows if m.filing_date <= end_date][:limit]  # 그날까지 공개된 행만

    def build_metrics(self, ticker):
        """최근 4개 분기를 더한 12개월(TTM) 행, 그보다 오래된 기간은 연간 재무제표 행."""
        t = yf.Ticker(ticker)
        q_inc, q_bal, q_cf = t.quarterly_income_stmt, t.quarterly_balance_sheet, t.quarterly_cashflow
        periods = []  # (기간 말, 더할 열, 재무제표 3종, 공개까지 걸리는 날수)
        q_cols = sorted(q_inc.columns, reverse=True)
        for i in range(len(q_cols) - 3):
            periods.append((q_cols[i], q_cols[i:i + 4], (q_inc, q_bal, q_cf), 45))
        oldest = min(q_cols[:len(periods)], default=pd.Timestamp.max)
        for col in sorted(t.income_stmt.columns, reverse=True):
            if col < oldest:
                periods.append((col, [col], (t.income_stmt, t.balance_sheet, t.cashflow), 60))
        rows = []
        for end, cols, (inc, bal, cf), lag in periods:
            revenue, net = num(inc, "Total Revenue", cols), num(inc, "Net Income", cols)
            if revenue is None:
                continue  # Yahoo가 비워 둔 기간
            equity, shares = num(bal, "Stockholders Equity", [end]), num(bal, "Ordinary Shares Number", [end])
            closes = self.get_prices(ticker, str((end - timedelta(days=10)).date()), str(end.date()))
            mcap = closes[-1].close * shares if closes and shares else None
            rows.append(dict(
                ticker=ticker, report_period=str(end.date()), period="ttm",
                filing_date=str((end + timedelta(days=lag)).date()), market_cap=mcap,
                price_to_earnings_ratio=div(mcap, net), return_on_equity=div(net, equity),
                gross_margin=div(num(inc, "Gross Profit", cols), revenue),
                operating_margin=div(num(inc, "Operating Income", cols), revenue),
                net_margin=div(net, revenue),
                debt_to_equity=div(num(bal, "Total Debt", [end]), equity),
                current_ratio=div(num(bal, "Current Assets", [end]), num(bal, "Current Liabilities", [end])),
                earnings_per_share=num(inc, "Diluted EPS", cols),
                book_value_per_share=div(equity, shares),
                free_cash_flow_per_share=div(num(cf, "Free Cash Flow", cols), shares),
                revenue=revenue, end=end))
        for r in rows:  # 매출 성장률: 약 1년 전 행이 있을 때만
            prior = next((p for p in rows if 330 <= (r["end"] - p["end"]).days <= 400), None)
            r["revenue_growth"] = div(r["revenue"], prior["revenue"]) - 1 if prior else None
        return [FinancialMetrics(**r) for r in rows]


# ---------------------------------------------------------------------------
# 실행 전 점검과 실행 뒤 요약
# ---------------------------------------------------------------------------

def check_model(argv):
    """--model 이름과 API 키를 실행 전에 확인합니다. 문제가 있으면 한국어 안내를 돌려줍니다."""
    model = argv[argv.index("--model") + 1] if "--model" in argv[:-1] else os.environ.get("HEDGE_FUND_LLM_MODEL")
    if not model:
        return None  # LLM 없이 실행하는 경우
    provider = provider_for(model)
    if provider is None:
        gemini = ", ".join(mid for _, mid, prov in load_api_models() if prov == "Google")
        return f"모델 이름 '{model}'은 aihf 목록에 없습니다. Gemini 모델 이름: {gemini}"
    key_name = env_var_for(provider)
    if os.environ.get(key_name):
        return None
    if provider == "Google" and os.environ.get("GEMINI_API_KEY"):
        return "키 이름이 GEMINI_API_KEY로 되어 있습니다. aihf는 GOOGLE_API_KEY 이름만 읽습니다."
    return (f"{key_name}가 없습니다. python aihf_yahoo.py --set-key 로 키를 저장하세요"
            + (" (키 발급: https://aistudio.google.com/apikey)" if provider == "Google" else ""))


def opinions(records):
    """기록에 담긴 분석가 의견을 모읍니다. pead 같은 계산 모델은 빼고 LLM 분석가만."""
    rows = []
    for record in records:
        for strategy in (record.decision.strategies if record.decision else []):
            for s in strategy.signals:
                if "abstained" in s.metadata:
                    rows.append(s)
    return rows


def say(*parts):
    print(*parts, file=sys.stderr)  # 표준 출력은 aihf의 JSON 결과 자리라 요약은 stderr로


def explain_errors(signals):
    reasons = " ".join(s.metadata.get("abstain_reason", "") for s in signals)
    if "per day" in reasons or "PerDay" in reasons:
        say("  · Gemini 무료 하루 한도(모델당 하루 20회)를 다 썼습니다. 다음 날 같은 명령을 다시 실행하세요.")
    elif "429" in reasons or "RESOURCE_EXHAUSTED" in reasons:
        say("  · Gemini 분당 한도(429)에 걸렸습니다. 1분 뒤 같은 명령을 다시 실행하세요.")
    if "429" in reasons or "504" in reasons:
        say("  · 이미 받은 의견은 캐시에 남아 다시 묻지 않습니다. 기권한 의견만 다시 요청합니다.")
    if "insufficient data" in reasons:
        say("  · '자료 부족' 기권은 Yahoo 재무 이력이 4개 기간보다 짧은 날짜에서 생깁니다.")


def print_opinions(signals, latest_only=False):
    if latest_only and signals:
        last = max(s.date for s in signals)
        signals = [s for s in signals if s.date == last]
    word = {"bullish": "긍정", "neutral": "중립", "bearish": "부정"}
    for s in signals:
        if s.metadata.get("abstained"):
            say(f"  {s.date} {s.ticker} {s.model_name}: 기권 ({s.metadata.get('abstain_reason', '')[:80]})")
        else:
            say(f"  {s.date} {s.ticker} {s.model_name}: {word.get(s.metadata.get('signal'), '?')} "
                  f"{s.metadata.get('confidence', 0):.0f}점")


def summarize_backtest(result):
    m, signals = result.metrics, opinions(result.records)
    abstained = sum(1 for s in signals if s.metadata.get("abstained"))
    say(f"\n[요약] {result.start} ~ {result.end} · 데이터 Yahoo Finance · 교육용 모의 결과")
    say(f"  수익률 {m.total_return_pct:+.1%} (같은 기간 {result.benchmark} {m.benchmark_return_pct:+.1%}) · "
          f"최대 낙폭 {m.max_drawdown_pct:.1%} · 주문 {m.n_orders}건 · 비용 ${m.trading_cost:,.0f}")
    if signals:
        say(f"  LLM 분석가 의견 {len(signals)}개 중 기권 {abstained}개 · 마지막 리밸런스 의견:")
        print_opinions(signals, latest_only=True)
        explain_errors(signals)


def set_key():
    """--set-key: Gemini 키를 ~/.hedge-fund/.env에 GOOGLE_API_KEY로 저장합니다. 입력한 키는 화면에 보이지 않습니다."""
    import getpass
    from hedge_fund.paths import ENV_PATH
    prompt = "AI Studio에서 복사한 키를 붙여 넣고 Enter를 누르세요 (화면에는 보이지 않습니다): "
    key = (getpass.getpass(prompt) if sys.stdin.isatty() else sys.stdin.readline()).strip().lstrip("﻿")
    if not key:
        sys.exit("[중단] 키가 비어 있습니다.")
    ENV_PATH.parent.mkdir(parents=True, exist_ok=True)
    old = ENV_PATH.read_text(encoding="utf-8").splitlines() if ENV_PATH.exists() else []
    keep = [line for line in old if not line.startswith(("GOOGLE_API_KEY=", "GEMINI_API_KEY="))]
    ENV_PATH.write_text("\n".join(keep + [f"GOOGLE_API_KEY={key}"]) + "\n", encoding="utf-8")
    print("키를 저장했습니다:", ENV_PATH)


def self_check():
    """--check: 설치와 Yahoo 연결을 확인합니다. 투자 결과와 무관한 점검입니다."""
    from importlib.metadata import version
    print(f"Python {sys.version.split()[0]} · aihf {version('aihf')} · yfinance {version('yfinance')}")
    assert div(3, 2) == 1.5 and div(1, 0) is None and num(pd.DataFrame(), "x", ["2026-09-30"]) is None
    bars = YahooClient().get_prices("SPY", "2000-01-01", "2100-01-01")
    print(f"Yahoo 연결 정상: SPY 일봉 {len(bars)}개, 마지막 {bars[-1].time}")
    from hedge_fund.paths import ensure_mandates_dir
    # aihf는 기본 설정 파일을 첫 실행 때 만듭니다. 다음 단계에서 바로 쓰도록 여기서 미리 만들어 둡니다.
    print("기본 설정 파일:", ensure_mandates_dir() / "example.yaml")
    apply_credentials()
    print("GOOGLE_API_KEY:", "있음" if os.environ.get("GOOGLE_API_KEY") else "없음 (LLM 분석가 없이 실행 가능)")
    print("ok")


# ---------------------------------------------------------------------------
# 다섯 분석가: 한국어 근거, 호출 수 미리 보기, 한 종목 분석(analyze)
# ---------------------------------------------------------------------------

ANALYSTS_KO = {"buffett": "버핏", "munger": "멍거", "graham": "그레이엄", "lynch": "린치", "druckenmiller": "드러켄밀러"}
DIRECTION_KO = {"bullish": "긍정", "neutral": "중립", "bearish": "부정"}
FREE_DAILY_CALLS = 20  # Gemini 무료 키의 gemini-3.8-flash 하루 한도
DISCLAIMER = "분석가의 관점 차이를 보여 주는 교육용 결과이며 투자 판단이나 매매 권유가 아닙니다."

# 분석가 프롬프트 끝에 한 문단을 붙여 근거(reasoning)만 한국어로 받습니다.
# JSON 키와 signal 값은 영어 그대로라 aihf의 응답 검사(_parse)를 그대로 통과합니다.
KOREAN_REASONING = ('\n\nWrite the "reasoning" value in Korean (한국어, 합니다체, 2-3 sentences). '
                    'Keep the JSON keys and the "signal" value in English exactly as the schema shows.')
for _name in ANALYSTS_KO:
    _cls = ALPHA_MODEL_REGISTRY[_name]
    _cls.get_system_prompt = (lambda original: lambda self: original(self) + KOREAN_REASONING)(_cls.get_system_prompt)


def opinion_rows(signals):
    """의견을 결과 파일에 넣을 모양으로 바꿉니다."""
    return [{"date": s.date, "ticker": s.ticker, "analyst": s.model_name,
             "analyst_ko": ANALYSTS_KO.get(s.model_name, s.model_name),
             "direction": "기권" if s.metadata.get("abstained") else DIRECTION_KO.get(s.metadata.get("signal"), "?"),
             "confidence": s.metadata.get("confidence"),
             "reasoning": s.metadata.get("abstain_reason") if s.metadata.get("abstained") else s.reasoning}
            for s in signals]


def call_counts(signals):
    """이번 실행에서 Gemini에 보낸 요청 수: 새로 받은 의견 + 실패한 요청. 캐시에서 읽은 의견은 0회."""
    new = sum(1 for s in signals if not s.metadata.get("abstained") and not s.metadata.get("cached"))
    failed = sum(1 for s in signals if str(s.metadata.get("abstain_reason", "")).startswith(("LLM call failed", "parse failed")))
    return new + failed, failed


def estimate_calls(fund, tickers, dates, data):
    """새로 필요한 Gemini 요청 수를 셉니다. 분석가 × 종목 × 날짜마다 실제 프롬프트를 만들어 캐시에 없는 것만 셉니다."""
    missing = set()
    for _, staff in fund.strategies:
        for agent in staff:
            if not isinstance(agent, LLMAgent):
                continue
            system = agent.get_system_prompt()
            for ticker in tickers:
                for day in dates:
                    try:
                        user = agent.build_user_prompt(agent.build_snapshot(ticker, day, data))
                    except InsufficientData:
                        continue  # 자료 부족이면 요청하지 않고 기권합니다
                    key = prompt_key(agent.name, agent._llm.model, system, user)
                    hit = agent._cache.get(key)
                    if not (hit and "parsed" in hit):
                        missing.add(key)
    return len(missing)


def confirm_budget(estimate, yes, what):
    say(f"[호출 미리 보기] {what}: 새 Gemini 요청 약 {estimate}회 · 캐시에 있는 의견은 다시 묻지 않음 · 무료 하루 한도 {FREE_DAILY_CALLS}회")
    if estimate <= FREE_DAILY_CALLS or yes:
        return
    try:
        answer = input(f"무료 하루 한도 {FREE_DAILY_CALLS}회를 넘습니다. 계속할까요? (y/N) ")
    except EOFError:
        answer = ""
    if answer.strip().lower() != "y":
        sys.exit("[중단] 종목 수나 기간을 줄여서 다시 실행하세요. 계속하려면 --yes를 붙입니다.")


def latest_session(data, benchmark="SPY"):
    """장이 끝난 가장 최근 거래일."""
    end = completed_through()
    start = str(pd.Timestamp(end) - pd.Timedelta(days=14))[:10]
    return list(session_closes(data, benchmark, start, end))[-1]


def preview(argv, yes):
    """backtest·paper tick 전에 Gemini 요청 수를 미리 셉니다. LLM 분석가가 없으면 아무것도 하지 않습니다."""
    args = run._parser().parse_args(argv)
    data = run.CachedDataClient(YahooClient())
    if args.command == "backtest":
        spec = load_spec(args.mandate)
        tickers = normalize_universe(args.universe.replace(",", " ").split()) if args.universe else []
        end = args.end or completed_through()
        start = args.start or str(pd.Timestamp(end) - pd.Timedelta(days=BACKTEST_DAYS))[:10]
        days = list(session_closes(data, spec.benchmark, start, end))
        dates = sorted(set(rebalance_grid(days, spec.rebalance)) | set(days[-1:]))
        fund, what = Fund(spec, blind=True), f"백테스트 {start} ~ {end}, 의견을 묻는 날 {len(dates)}일"
    elif args.command == "paper" and args.action == "tick":
        deployed = load_deployed(PAPER_DIR / args.name)
        spec, tickers = deployed.spec, deployed.universe
        latest = Ledger(PAPER_DIR / args.name).latest()
        day = latest_session(data, spec.benchmark)
        if not is_rebalance_session(day, latest.session if latest else None, spec.rebalance):
            return
        fund, dates, what = Fund(spec), [day], f"모의투자 {day}"
    else:
        return
    if any(isinstance(a, LLMAgent) for _, staff in fund.strategies for a in staff):
        confirm_budget(estimate_calls(fund, tickers, dates, data), yes, what)


def analyze(ticker, day, yes):
    """analyze: 한 종목을 다섯 분석가에게 한 번씩 묻고 한국어 보고서를 출력합니다."""
    data = run.CachedDataClient(YahooClient())
    ticker = normalize_universe([ticker])[0]
    day = day or latest_session(data)
    agents = [ALPHA_MODEL_REGISTRY[name]() for name in ANALYSTS_KO]  # 실시간 분석이라 회사 이름을 가리지 않습니다
    fund = type("Staff", (), {"strategies": [(None, agents)]})()
    confirm_budget(estimate_calls(fund, [ticker], [day], data), yes, f"{ticker} {day} 분석")
    signals = [agent.predict(ticker, day, data) for agent in agents]
    rows = opinion_rows(signals)
    calls, failed = call_counts(signals)
    print(f"\n{ticker} · 기준일 {day} · 데이터 Yahoo Finance · 모델 {agents[0]._llm.model}\n")
    for row in rows:
        conf = f" · 확신도 {row['confidence']:.0f}점" if row["confidence"] is not None else ""
        print(f"[{row['analyst_ko']}] {row['direction']}{conf}")
        print(f"  {row['reasoning']}\n")
    count = {d: sum(r["direction"] == d for r in rows) for d in ("긍정", "중립", "부정", "기권")}
    print(" · ".join(f"{d} {n}명" for d, n in count.items() if n or d != "기권"))
    print(f"Gemini 요청 {calls}회 (실패 {failed}회)")
    explain_errors(signals)
    print(DISCLAIMER)
    RESEARCH_DIR.mkdir(parents=True, exist_ok=True)
    path = RESEARCH_DIR / f"analyze-{ticker}-{day}.json"
    path.write_text(json.dumps({"ticker": ticker, "date": day, "data": "Yahoo Finance", "model": agents[0]._llm.model,
                                "opinions": rows, "counts": count, "gemini_calls": calls, "failed_calls": failed,
                                "note": DISCLAIMER}, ensure_ascii=False, indent=2), encoding="utf-8")
    print("저장:", path)


def write_korean_summary(path, payload):
    """aihf 결과 파일 옆에 한국어 요약 JSON을 남깁니다."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({**payload, "data": "Yahoo Finance", "note": DISCLAIMER}, ensure_ascii=False, indent=2),
                    encoding="utf-8")
    say("  한국어 요약 저장:", path)


# aihf가 데이터 클라이언트를 만드는 자리를 Yahoo로 바꿉니다. 캐시도 따로 둡니다.
run.FDClient = YahooClient
_cached = run.CachedDataClient
run.CachedDataClient = lambda client, **kw: _cached(client, cache_dir=DEFAULT_CACHE_DIR.parent / "yahoo", **kw)

# 실행 결과와 저장 위치를 받아 두었다가 끝에 한국어 요약을 출력합니다.
_results, _saved, _backtest_fund, _tick, _save = [], [], run.backtest_fund, run.tick, run.save_result
run.backtest_fund = lambda *a, **k: _results.append(_backtest_fund(*a, **k)) or _results[-1]
run.tick = lambda *a, **k: _results.append(_tick(*a, **k)) or _results[-1]
run.save_result = lambda result: _saved.append(_save(result)) or _saved[-1]

if __name__ == "__main__":
    if "--set-key" in sys.argv:
        set_key()
        sys.exit(0)
    if "--check" in sys.argv:
        self_check()
        sys.exit(0)
    # 실패한 LLM 호출마다 나오는 긴 영어 오류 대신 끝의 한국어 요약에서 한 번 안내합니다.
    logging.getLogger("hedge_fund.signals.llm_agent").setLevel(logging.ERROR)
    apply_credentials()
    argv = [a for a in sys.argv[1:] if a != "--yes"]
    yes = len(argv) < len(sys.argv) - 1
    if "analyze" in argv:
        rest = argv[argv.index("analyze") + 1:]
        if not rest or rest[0].startswith("-"):
            sys.exit("[중단] 종목 코드를 적어 주세요. 예: python aihf_yahoo.py analyze NVDA")
        if "--model" not in argv and not os.environ.get("HEDGE_FUND_LLM_MODEL"):
            argv = ["--model", "gemini-3.8-flash", *argv]  # analyze의 기본 모델
    problem = check_model(argv)
    if problem:
        sys.exit(f"[중단] {problem}")
    if "--model" in argv:
        os.environ["HEDGE_FUND_LLM_MODEL"] = argv[argv.index("--model") + 1]
    if "analyze" in argv:
        analyze(rest[0], rest[rest.index("--date") + 1] if "--date" in rest[:-1] else None, yes)
        sys.exit(0)
    if os.environ.get("HEDGE_FUND_LLM_MODEL"):
        try:
            preview(argv, yes)
        except (ValueError, OSError):
            pass  # 설정 파일이나 펀드 이름이 틀렸으면 이어서 실행되는 aihf가 그 오류를 알려 줍니다
    sys.argv = [sys.argv[0], *argv]
    run.main()
    for result in _results:
        signals = opinions(result.records if hasattr(result, "metrics") else [result])
        calls, failed = call_counts(signals)
        if hasattr(result, "metrics"):
            summarize_backtest(result)
            m = result.metrics
            if _saved:
                write_korean_summary(_saved[-1].with_name(_saved[-1].stem + "-ko.json"), {
                    "kind": "backtest", "fund": result.fund, "start": result.start, "end": result.end,
                    "universe": result.universe, "return": m.total_return_pct, "benchmark": result.benchmark,
                    "benchmark_return": m.benchmark_return_pct, "max_drawdown": m.max_drawdown_pct,
                    "orders": m.n_orders, "gemini_calls": calls, "failed_calls": failed,
                    "opinions": opinion_rows(signals)})
        else:  # paper tick 한 번
            say(f"\n[요약] 모의투자 {result.session} · 순자산 ${result.nav:,.2f} · 데이터 Yahoo Finance · 교육용 모의 결과")
            print_opinions(signals)
            explain_errors(signals)
            name = argv[argv.index("tick") + 1]
            write_korean_summary(RESEARCH_DIR / f"paper-{name}-{result.session}-ko.json", {
                "kind": "paper", "fund": name, "session": result.session, "nav": result.nav,
                "gemini_calls": calls, "failed_calls": failed, "opinions": opinion_rows(signals)})
        if signals:
            say(f"  Gemini 요청 {calls}회 (실패 {failed}회)")
