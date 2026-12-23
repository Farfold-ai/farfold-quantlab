import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import render  # noqa: E402

THREE = {
    "diversification": {"period": {"start": "2024-01-02", "end": "2024-12-31", "days": 251},
                        "rows": [{"ticker": "A", "weight": 50, "risk_share": 60},
                                 {"ticker": "B", "weight": 30, "risk_share": 30},
                                 {"ticker": "C", "weight": 20, "risk_share": 10}]},
    "forward_risk": {"period": {"start": "2024-01-02", "end": "2024-12-31"}, "var_normal": -2.0, "var_historical": -2.4},
    "historical_risk": {"period": {"start": "2021-01-04", "end": "2024-12-31"},
                        "rows": [{"ticker": "A", "peak": "2021-11-01", "trough": "2022-10-03", "max_drawdown": -40.0, "recovered": None},
                                 {"ticker": "B", "peak": "2022-01-03", "trough": "2022-06-01", "max_drawdown": -20.0, "recovered": "2023-05-01"},
                                 {"ticker": "C", "peak": "2022-02-01", "trough": "2022-03-01", "max_drawdown": -10.0, "recovered": "2022-08-01"}]},
    "volatility": {"base": {"start": "2023-12-01", "end": "2024-11-29", "std": 1.2},
                   "recent": {"start": "2024-12-02", "end": "2024-12-31", "days": 20, "std": 1.5}},
    "rebalancing": {"start": "2024-01-02", "asof": "2024-12-31",
                    "rows": [{"ticker": "A", "start_weight": 50, "weight": 55.5},
                             {"ticker": "B", "start_weight": 30, "weight": 27.0},
                             {"ticker": "C", "start_weight": 20, "weight": 17.5}]},
}


class RenderTest(unittest.TestCase):
    def test_example_numbers(self):
        doc = render.render_html(json.loads((ROOT / "example-results.json").read_text(encoding="utf-8")))
        for s in ("65.4%", "37.3%", "35.08%", "−3.05%", "−30.5만", "1,133 days", "+279%"):
            self.assertIn(s, doc)

    def test_three_tickers(self):
        doc = render.render_html(THREE)
        self.assertEqual(doc.count("<canvas"), 5)
        cards = json.loads(doc.split('type="application/json">')[1].split("</script>")[0])
        self.assertEqual(cards[0]["top"]["label"], "B + A")
        self.assertEqual(cards[2]["rows"][0]["rec"], "not recovered")
        self.assertFalse(cards[1]["krw"])

    def test_partial_sections(self):
        doc = render.render_html({"diversification": THREE["diversification"], "volatility": THREE["volatility"]})
        self.assertEqual(doc.count("<canvas"), 2)
        cards = json.loads(doc.split('type="application/json">')[1].split("</script>")[0])
        self.assertEqual([c["type"] for c in cards], [1, 4])

    def test_no_section(self):
        with self.assertRaises(ValueError):
            render.render_html({"note": "x"})

    def test_script_escape(self):
        bad = json.loads(json.dumps(THREE))
        bad["note"] = "</script><img src=x>"
        self.assertNotIn("</script><img", render.render_html(bad))


if __name__ == "__main__":
    unittest.main()
