"""aihf 2.7.2를 Yahoo Finance 데이터로 실행합니다 (FARFOLD 교육용 판).

    python aihf_yahoo.py --set-key
    python aihf_yahoo.py --check
    python aihf_yahoo.py backtest earnings-drift.yaml --universe AAPL,MSFT,NVDA
    python aihf_yahoo.py --model gemini-3.8-flash backtest <mandate.yaml> --universe NVDA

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

from datetime import timedelta

import pandas as pd
import yfinance as yf

import hedge_fund.run as run
from hedge_fund.data.cached import DEFAULT_CACHE_DIR
from hedge_fund.data.client import CallMeter
from hedge_fund.data.models import CompanyFacts, EarningsData, EarningsRecord, FinancialMetrics, Price
from hedge_fund.llm import env_var_for, load_api_models, provider_for
from hedge_fund.tui.keys import apply_credentials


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


# aihf가 데이터 클라이언트를 만드는 자리를 Yahoo로 바꿉니다. 캐시도 따로 둡니다.
run.FDClient = YahooClient
_cached = run.CachedDataClient
run.CachedDataClient = lambda client, **kw: _cached(client, cache_dir=DEFAULT_CACHE_DIR.parent / "yahoo", **kw)

# 실행 결과를 받아 두었다가 끝에 한국어 요약을 출력합니다.
_results, _backtest_fund, _tick = [], run.backtest_fund, run.tick
run.backtest_fund = lambda *a, **k: _results.append(_backtest_fund(*a, **k)) or _results[-1]
run.tick = lambda *a, **k: _results.append(_tick(*a, **k)) or _results[-1]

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
    problem = check_model(sys.argv[1:])
    if problem:
        sys.exit(f"[중단] {problem}")
    run.main()
    for result in _results:
        if hasattr(result, "metrics"):
            summarize_backtest(result)
        else:  # paper tick 한 번
            say(f"\n[요약] 모의투자 {result.session} · 순자산 ${result.nav:,.2f} · 데이터 Yahoo Finance · 교육용 모의 결과")
            print_opinions(opinions([result]))
            explain_errors(opinions([result]))
