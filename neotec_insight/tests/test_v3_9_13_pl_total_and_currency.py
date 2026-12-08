"""v3.9.13 — reported on a P&L combo export: no Profit / Loss line at the bottom
(one "Total" added income and expenses together), and a currency choice wanted
on every report."""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE))
import _fakefrappe as ff  # noqa: E402

APP = HERE.parents[0] / "neotec_insight"
FRONT = HERE.parents[1] / "reportManager" / "src"


class Rates(unittest.TestCase):
    def setUp(self):
        self.site = ff.install()
        import frappe
        self.frappe = frappe
        self.site.table("Company")["DSC"] = {"name": "DSC", "default_currency": "SAR"}
        cx = self.site.table("Currency Exchange")
        # newest first: the test double does not sort (the real query orders by date desc)
        cx["2"] = {"name": "2", "from_currency": "SAR", "to_currency": "USD", "date": "2026-06-30", "exchange_rate": 0.2666}
        cx["1"] = {"name": "1", "from_currency": "SAR", "to_currency": "USD", "date": "2026-01-31", "exchange_rate": 0.2667}
        cx["3"] = {"name": "3", "from_currency": "EUR", "to_currency": "SAR", "date": "2026-01-01", "exchange_rate": 4.0}
        cx["4"] = {"name": "4", "from_currency": "SAR", "to_currency": "AED", "date": "2026-01-01", "exchange_rate": 1.0}
        from neotec_insight.neotec_insight.utils import presentation as p
        self.p = p

    def tearDown(self):
        ff.uninstall()

    def test_latest_rate_on_or_before_the_date_inverse_and_missing(self):
        self.assertEqual(self.p.lookup_rate("SAR", "USD", "2026-07-15"), 0.2666)
        seen = []
        real = self.frappe.get_all
        self.frappe.get_all = lambda dt, **k: seen.append(k) or real(dt, **k)
        self.p.lookup_rate("SAR", "USD", "2026-02-15")
        self.frappe.get_all = real
        self.assertEqual(seen[0]["filters"]["date"], ["<=", "2026-02-15"])     # latest on or before
        self.assertEqual((seen[0]["order_by"], seen[0]["limit_page_length"]), ("date desc", 1))
        self.assertIsNone(self.p.lookup_rate("SAR", "USD", "2025-12-31"))           # nothing on or before
        self.assertEqual(self.p.lookup_rate("SAR", "EUR", "2026-03-01"), 0.25)        # inverse of EUR→SAR 4.0
        self.assertIsNone(self.p.lookup_rate("SAR", "GBP", "2026-03-01"))
        self.assertEqual(self.p.lookup_rate("SAR", "SAR", "2026-03-01"), 1.0)

    def test_parity_is_a_rate_and_a_missing_rate_leaves_figures_alone(self):
        info = self.p.presentation("DSC", "AED", "2026-03-01")
        self.assertEqual((info["conversion_rate"], info["rate_missing"]), (1.0, False))
        res = {"rows": [{"amount": 100.0}], "currency": "SAR"}
        self.p.apply(res, "DSC", "GBP", "2026-03-01", {"amount"})
        self.assertEqual(res["rows"][0]["amount"], 100.0)
        self.assertTrue(res["presentation"]["rate_missing"])
        self.assertEqual(res["currency"], "SAR")

    def test_converts_money_fields_only_at_any_depth(self):
        res = {"currency": "SAR", "accounts": [{"debit": 100.0, "credit": 50.0, "age": 30,
                                               "sub_total": {"debit": 100.0, "credit": 50.0},
                                               "buckets": [10.0, None, 30.0], "count": 2,
                                               "debit_in_account_currency": 999.0}],
               "report_total": {"debit": 100.0, "credit": 50.0, "balance_raw": 50.0}}
        self.p.apply(res, "DSC", "USD", "2026-07-01", {"debit", "credit", "balance_raw", "buckets"})
        a = res["accounts"][0]
        self.assertAlmostEqual(a["debit"], 26.66)
        self.assertAlmostEqual(a["sub_total"]["credit"], 13.33)
        self.assertEqual([round(x, 3) if x is not None else None for x in a["buckets"]], [2.666, None, 7.998])
        self.assertEqual((a["age"], a["count"], a["debit_in_account_currency"]), (30, 2, 999.0))
        self.assertAlmostEqual(res["report_total"]["balance_raw"], 13.33)
        self.assertEqual(res["currency"], "USD")
        self.assertEqual(res["presentation"]["conversion_rate"], 0.2666)


class ReportFormulasConvertBeforeEvaluating(unittest.TestCase):
    def setUp(self):
        self.site = ff.install()
        from neotec_insight.neotec_insight.utils import execution as ex
        self.ex = ex
        amounts = {"rev": 1000.0, "cost": 600.0}
        ex._fetch_monthly_for_accounts = lambda **k: {m: amounts[k["accounts"][0]] for m in k["months"]}

    def tearDown(self):
        ff.uninstall()

    def test_amounts_scale_and_ratios_do_not(self):
        rows = [{"key": "rev", "kind": "source", "flag": "R"}, {"key": "cost", "kind": "source", "flag": "C"},
                {"key": "profit", "kind": "formula", "formula": "rev - cost"},
                {"key": "margin", "kind": "formula", "formula": "profit / rev * 100"}]
        out = self.ex.execute_report(report_def={"rows": rows}, fiscal_year=2026, month_from=0, month_to=0,
                                     company="DSC", flag_to_accounts={"R": ["rev"], "C": ["cost"]},
                                     conversion_rate=0.25)
        r = {x["key"]: x["monthly"][0] for x in out["rows"]}
        self.assertEqual((r["rev"], r["cost"], r["profit"]), (250.0, 150.0, 100.0))
        self.assertAlmostEqual(r["margin"], 40.0)                          # a percentage is not converted


class EveryReportOffersACurrency(unittest.TestCase):
    def test_server_reports_accept_presentation_currency(self):
        for f, fn in (("report.py", "def general_ledger("), ("report.py", "def run_report("),
                      ("ageing.py", "def ar_ap_ageing("), ("ageing.py", "def billwise("),
                      ("cashflow.py", "def cash_flow(")):
            src = (APP / "api" / f).read_text()
            i = src.index(fn)
            self.assertIn("presentation_currency", src[i:i + 2500], fn)

    def test_screens_offer_the_choice(self):
        for f in ("gl/GeneralLedger.tsx", "run/RunTab.tsx", "ageing/AgeingTab.tsx", "cashflow/CashFlowTab.tsx",
                  "statement/StatementApp.tsx"):
            self.assertIn("<CurrencySelect", (FRONT / "features" / f).read_text(), f)
        for f in ("trialbalance/TrialBalanceView.tsx", "balancesheet/BalanceSheetView.tsx",
                  "profitloss/ProfitLossStatementView.tsx"):
            self.assertIn("setPresentationCurrency", (FRONT / "features" / f).read_text(), f)

    def test_statements_no_longer_treat_parity_as_missing(self):
        src = (APP / "utils" / "balance_execution.py").read_text()
        self.assertNotIn("if conversion_rate == 1.0:", src)
        self.assertEqual(src.count("lookup_rate(company_currency, presentation_currency"), 9)

    def test_pl_pivot_exports_end_with_net_profit(self):
        pl = (FRONT / "features" / "profitloss" / "ProfitLossStatementView.tsx").read_text()
        self.assertEqual(pl.count("decimals, 'pnl')"), 4)              # Excel and Print, dimension and combo


if __name__ == "__main__":
    unittest.main()
