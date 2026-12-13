"""template.html에 숫자를 채워 브라우저 화면 한 장을 만듭니다.

사용:  python report-kit/fill_report.py output/p1.json output/p1.html
시험:  python report-kit/fill_report.py --test

JSON은 아래 EXAMPLE과 같은 모양입니다(회사와 숫자는 지어낸 것).
- project: 1(실적), 2(기업가치 가정), 3(주가 위험)
- unit: '백만 달러', '백만 원', '억 원' 중 하나. 금액은 모두 이 단위
- 비율은 소수로 적습니다. 8%는 0.08
- capex(설비투자)는 양수로 적습니다. 자료가 없는 값은 null
- discountYears: 해마다 몇 년치를 할인했는지. 엑셀과 똑같이
- excelValue: 엑셀 수식으로 계산한 기업가치. 이 파일의 계산과 0.1% 넘게 다르면 멈춥니다
- quantstats: QuantStats로 계산한 결과(단위 %). 이 파일의 계산과 0.1 넘게 다르면 멈춥니다
"""
import datetime as dt, json, math, pathlib, statistics, sys

COMMON = {"company": "연습 회사", "source": "지어낸 숫자", "lookupDate": "2026-01-02", "unchecked": ["이자비용이 비어 있음"]}
EXAMPLE = {
    1: {"project": 1, **COMMON, "unit": "억 원", "years": ["FY2022", "FY2023", "FY2024", "FY2025"],
        "revenue": [1000, 1100, 1210, 1331], "operatingIncome": [200, 220, 242, 266], "netIncome": [150, 165, 182, 200],
        "operatingCashFlow": [210, 230, 250, 280], "capex": [60, 70, 80, 90], "cash": [300, 320, 350, 390], "debt": [400, 380, 360, 350]},
    2: {"project": 2, **COMMON, "unit": "억 원", "years": ["FY2022", "FY2023", "FY2024", "FY2025"],
        "revenue": [1000, 1100, 1210, 1331], "operatingIncome": [200, 220, 242, 266],
        "taxRate": 0.2, "depreciationToRevenue": 0.03, "capexToRevenue": 0.04, "workingCapitalToRevenueGrowth": 0,
        "discountYears": [1, 2, 3, 4, 5], "terminalDiscountYears": 5,
        "scenarios": [
            {"name": "보수적", "growth": [0, 0, 0, 0, 0], "margin": [0.2] * 5, "discountRate": 0.10, "terminalGrowth": 0.0, "excelValue": 1996.5},
            {"name": "기본", "growth": [0.05] * 5, "margin": [0.2] * 5, "discountRate": 0.10, "terminalGrowth": 0.02, "excelValue": 3033.3},
            {"name": "낙관적", "growth": [0.08] * 5, "margin": [0.22] * 5, "discountRate": 0.09, "terminalGrowth": 0.025, "excelValue": 4641.2}],
        "practiceAssumptions": ["주식 위험 프리미엄 5%"]},
    3: {"project": 3, **COMMON, "prices": {"file": "data/company-price.xlsx", "sheet": "주가"},
        "quantstats": {"maxDrawdown": -20.0, "worstDay": -5.0, "volatility": 18.0}},
}
TO_EOK = {"백만 달러": 0.01, "백만 원": 0.01, "억 원": 1}
num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def stop(msg):
    sys.exit(f"멈춤: {msg}")


def dcf(d, s):
    """매출 → 영업이익 → 잉여현금흐름 → 오늘 가치. template.html의 dcf()와 같은 식."""
    rev, pv, f = d["revenue"][-1], 0, 0
    for g, m, t in zip(s["growth"], s["margin"], d["discountYears"]):
        prev, rev = rev, rev * (1 + g)
        f = rev * m * (1 - d["taxRate"]) + rev * (d["depreciationToRevenue"] - d["capexToRevenue"]) - (rev - prev) * d["workingCapitalToRevenueGrowth"]
        pv += f / (1 + s["discountRate"]) ** t
    r, g = s["discountRate"], s["terminalGrowth"]
    return pv + f * (1 + g) / (r - g) / (1 + r) ** d["terminalDiscountYears"]


def check(d):
    """JSON의 모양을 검사한다. 프로젝트 2는 (이름, 엑셀, 이 화면, 일치) 표를 돌려준다."""
    if d.get("project") not in EXAMPLE: stop("project는 1, 2, 3 중 하나여야 합니다")
    need = [k for k in EXAMPLE[d["project"]] if k not in d]
    if need: stop(f"JSON에 빠진 항목: {', '.join(need)}")
    if d["project"] == 3: return []
    if d["unit"] not in TO_EOK: stop(f"unit은 {', '.join(TO_EOK)} 중 하나여야 합니다")
    n, must = len(d["years"]), ["revenue", "operatingIncome"] + (["netIncome"] if d["project"] == 1 else [])
    if n < 2: stop("2개 연도 이상이 필요합니다")
    for k in must:
        if len(d[k]) != n or not all(map(num, d[k])): stop(f"{k}: 연도마다 숫자가 하나씩 있어야 합니다")
    if min(d["revenue"]) <= 0: stop("revenue: 매출이 0 이하인 해가 있습니다")
    if d["project"] == 1:
        for k in ("operatingCashFlow", "capex", "cash", "debt"):
            if len(d[k]) != n: stop(f"{k}: 연도 수와 개수가 다릅니다. 자료가 없는 해는 null로 적습니다")
        if any(num(v) and v < 0 for v in d["capex"]): stop("capex는 양수로 적습니다")
        return []
    if len(d["scenarios"]) != 3 or len(d["discountYears"]) != 5: stop("시나리오는 3개, discountYears는 5개여야 합니다")
    rows = []
    for s in d["scenarios"]:
        if len(s["growth"]) != 5 or len(s["margin"]) != 5: stop(f"{s['name']}: growth와 margin은 5개씩이어야 합니다")
        if max(map(abs, s["growth"] + s["margin"] + [s["discountRate"], s["terminalGrowth"]])) > 1: stop(f"{s['name']}: 비율은 소수로 적습니다(8%는 0.08)")
        if s["discountRate"] - s["terminalGrowth"] < 0.02: stop(f"{s['name']}: 할인율이 영구성장률보다 2%포인트 이상 높아야 합니다")
        v = dcf(d, s)
        if v <= 0: stop(f"{s['name']}: 기업가치가 0 이하입니다. 이 회사에는 이 계산이 맞지 않습니다")
        if not num(s.get("excelValue")): stop(f"{s['name']}: excelValue가 비어 있습니다. 엑셀 수식으로 계산한 기업가치를 넣어 주세요")
        rows.append((s["name"], s["excelValue"], v, abs(s["excelValue"] / v - 1) < 0.001))
    return rows


def prices(p, root):
    import openpyxl
    rows = list(openpyxl.load_workbook(root / p["file"], data_only=True)[p["sheet"]].iter_rows(values_only=True))
    day = lambda v: v.date() if isinstance(v, dt.datetime) else v if isinstance(v, dt.date) else dt.date.fromisoformat(str(v)[:10])
    def isday(v):
        try: day(v); return True
        except ValueError: return False
    first = next((i for i, r in enumerate(rows) if r and isday(r[0])), None)
    if first is None: stop(f"'{p['sheet']}' 시트 첫 열에서 날짜를 찾지 못했습니다")
    head = [str(x or "").lower() for x in rows[first - 1]] if first else []
    col = next((i for i, h in enumerate(head) if i and ("종가" in h or "close" in h)), 1)
    out = sorted((day(r[0]), float(r[col])) for r in rows[first:] if r and isday(r[0]) and num(r[col]) and r[col] > 0)
    if len(out) < 250: stop(f"가격이 {len(out)}개뿐입니다. 1년치(250개) 이상이 필요합니다")
    return out


def risk(px):
    days, p = [x[0].isoformat() for x in px], [x[1] for x in px]
    r = [b / a - 1 for a, b in zip(p, p[1:])]
    top, dd = 0, []
    for x in p: top = max(top, x); dd.append((x / top - 1) * 100)
    low = dd.index(min(dd)); peak = max(range(low + 1), key=p.__getitem__)
    rec = next((i for i in range(low, len(p)) if p[i] >= p[peak]), None)
    q = sorted(r); k = (len(q) - 1) * 0.05; i = int(k)
    var = -(q[i] + (q[i + 1] - q[i]) * (k - i)) * 100
    span = (max(r) - min(r)) * 100; step = next(s for s in (0.5, 1, 2, 5, 1000) if span / s <= 60)
    # 막대 경계를 VaR에 맞춰, 색칠한 막대가 정확히 하위 5%가 되게 한다
    a, b = math.floor((min(r) * 100 + var) / step), math.ceil((max(r) * 100 + var) / step)
    cnt = [0] * (b - a)
    for x in r: cnt[min(b - a - 1, max(0, math.ceil((x * 100 + var) / step - 1e-9) - 1 - a))] += 1
    return dict(dd=[[x, round(y, 2)] for x, y in zip(days, dd)],
                mdd=dict(low=-dd[low], peak=days[peak], trough=days[low], days=low - peak, recover=days[rec] if rec is not None else None),
                hist=[[round(-var + step * (a + j), 9), round(-var + step * (a + j + 1), 9), c] for j, c in enumerate(cnt)],
                var1=var, worst=-min(r) * 100, vol=statistics.stdev(r) * 252 ** 0.5 * 100)


def render(d, extra=None):
    """화면에 필요 없는 값(엑셀 대조값, 가격 파일 위치)은 빼고 틀에 넣는다."""
    data = {k: v for k, v in d.items() if k not in ("prices", "quantstats")}
    if "unit" in d: data.update(toEok=TO_EOK[d["unit"]], money=d["unit"].split()[1])
    if "scenarios" in d: data["scenarios"] = [{k: v for k, v in s.items() if k != "excelValue"} for s in d["scenarios"]]
    blob = json.dumps({**data, **(extra or {})}, ensure_ascii=False).replace("</", "<\\/")
    return (pathlib.Path(__file__).parent / "template.html").read_text("utf8").replace("/*DATA*/null", blob)


def test():
    d = json.loads(json.dumps(EXAMPLE[2]))
    assert abs(dcf(d, d["scenarios"][0]) - 1331 * .15 / .1) < 1e-6  # 성장이 0이면 기업가치 = 현금흐름 ÷ 할인율
    for s in d["scenarios"]: s["excelValue"] = dcf(d, s)
    assert all(r[3] for r in check(d))
    d["scenarios"][1]["excelValue"] *= 1.01
    assert not check(d)[1][3]
    assert check(EXAMPLE[1]) == [] and "연습 회사" in render(EXAMPLE[1])
    px = [(dt.date(2024, 1, 1) + dt.timedelta(i), 100 + 10 * math.sin(i / 9) + i % 7) for i in range(400)]
    r = risk(px); n = sum(h[2] for h in r["hist"]); bad = sum(h[2] for h in r["hist"] if h[1] <= -r["var1"] + 1e-6)
    assert n == 399 and abs(bad / n - .05) < .01, (n, bad)
    print("시험 통과")


def main(src, out):
    d = json.loads(pathlib.Path(src).read_text("utf-8-sig"))
    rows, extra, same = check(d), None, True
    if rows:
        print(f"시나리오 | 엑셀 | 이 화면 | 일치  (단위: {d['unit']})")
        for n, x, v, ok in rows: print(f"{n} | {x:,.0f} | {v:,.0f} | {'예' if ok else '아니요'}"); same &= ok
        if not same: stop("엑셀과 값이 다릅니다. JSON의 비율과 discountYears를 엑셀과 맞춰 주세요. excelValue를 이 화면의 값으로 바꾸면 안 됩니다")
    if d["project"] == 3:
        extra = risk(prices(d["prices"], pathlib.Path.cwd())); s = d["quantstats"]
        print("항목 | QuantStats | 이 화면 | 일치  (단위: %)")
        # VaR는 대조하지 않는다: QuantStats는 정규분포를 가정하고, 이 화면은 과거 기록을 센다
        for n, x, v in (("최대 낙폭", s["maxDrawdown"], extra["mdd"]["low"]), ("가장 나빴던 하루", s["worstDay"], extra["worst"]), ("연 변동성", s["volatility"], extra["vol"])):
            ok = num(x) and abs(abs(x) - v) < 0.1; same &= ok
            print(f"{n} | {x} | {v:.2f} | {'예' if ok else '아니요'}")
        if not same: stop("QuantStats의 결과와 값이 다릅니다. 기간과 종가 열이 같은지 확인해 주세요. quantstats를 이 화면의 값으로 바꾸면 안 됩니다")
    pathlib.Path(out).write_text(render(d, extra), "utf8", newline="\n")
    print(f"완료: {out}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["--test"]: test()
    elif len(sys.argv) == 3: main(*sys.argv[1:])
    else: sys.exit(__doc__)
