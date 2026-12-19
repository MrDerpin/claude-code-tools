"""tools/edgar_facts.py (2026-12-19): a company's reported numbers from SEC EDGAR's free XBRL data, for the Model
Builder. Runs on saved stand-in answers (EDGAR_FIXTURE_DIR), never the network."""
import json, os
from test_tools import ToolRun

SEARCH = {"hits": {"hits": [{"_id": "999", "_source": {"entity": "Acme Widgets Inc. (ACMEW)", "tickers": "ACMEW"}},
                            {"_id": "1234", "_source": {"entity": "Acme Corp (ACME, ACME-P)", "tickers": "ACME, ACME-P"}}]}}
REV = "RevenueFromContractWithCustomerExcludingAssessedTax"
FACTS = {"cik": 1234, "entityName": "Acme Corp", "facts": {"us-gaap": {
    REV: {"label": "Revenue from Contract with Customer", "units": {"USD": [
        {"start": "2024-01-01", "end": "2024-12-31", "val": 1000, "fy": 2024, "fp": "FY", "form": "10-K", "filed": "2025-02-10", "accn": "a1"},
        {"start": "2024-01-01", "end": "2024-12-31", "val": 1010, "fy": 2025, "fp": "FY", "form": "10-K", "filed": "2026-02-10", "accn": "a2"},
        {"start": "2025-01-01", "end": "2025-12-31", "val": 1200, "fy": 2025, "fp": "FY", "form": "10-K", "filed": "2026-02-10", "accn": "a2"},
        {"start": "2025-07-01", "end": "2025-09-30", "val": 310, "fy": 2025, "fp": "Q3", "form": "10-Q", "filed": "2025-11-01", "accn": "q3"}]}},
    "NetIncomeLoss": {"label": "Net Income (Loss)", "units": {"USD": [
        {"start": "2025-01-01", "end": "2025-12-31", "val": -50, "fy": 2025, "fp": "FY", "form": "10-K", "filed": "2026-02-10", "accn": "a2"}]}}},
    "dei": {"EntityCommonStockSharesOutstanding": {"label": "Shares outstanding", "units": {"shares": [
        {"end": "2026-01-31", "val": 5000000, "fy": 2025, "fp": "FY", "form": "10-K", "filed": "2026-02-10", "accn": "a2"}]}}}}}


class EdgarFacts(ToolRun):
    def setUp(self):
        super().setUp()
        self.fx = os.path.join(self.tmp, "edgar")
        self.put(os.path.join(self.fx, "search.json"), json.dumps(SEARCH))
        self.put(os.path.join(self.fx, "CIK0000001234.json"), json.dumps(FACTS))
        self.env = {"EDGAR_FIXTURE_DIR": self.fx}

    def run_e(self, *args):
        return self.run_tool("edgar_facts", *args, env=self.env)

    def test_ticker_resolves_to_the_exact_company_and_list_finds_concepts(self):
        r = self.run_e("acme", "--list", "revenue")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Acme Corp (CIK 1234)", r.stdout)
        self.assertIn(REV, r.stdout); self.assertNotIn("NetIncomeLoss", r.stdout)

    def test_values_keep_the_latest_filing_and_say_the_period_length(self):
        rows = json.loads(self.run_e("ACME", "--concepts", f"{REV},NetIncomeLoss", "--json").stdout)["rows"]
        fy24 = [x for x in rows if x["concept"] == REV and x["end"] == "2024-12-31"]
        self.assertEqual([(x["value"], x["filed"], x["restated_from"]) for x in fy24], [(1010, "2026-02-10", 1000)])
        q3 = next(x for x in rows if x["end"] == "2025-09-30")
        self.assertEqual((q3["days"], q3["form"]), (92, "10-Q"))
        self.assertIn({"concept": "NetIncomeLoss", "value": -50}, [{"concept": x["concept"], "value": x["value"]} for x in rows])

    def test_forms_and_since_filter(self):
        rows = json.loads(self.run_e("1234", "--concepts", REV, "--forms", "10-Q", "--json").stdout)["rows"]
        self.assertEqual([x["value"] for x in rows], [310])
        rows = json.loads(self.run_e("1234", "--concepts", REV, "--since", "2025", "--json").stdout)["rows"]
        self.assertEqual(sorted(x["value"] for x in rows), [310, 1200])

    def test_unknown_ticker_and_concept_give_one_line_errors(self):
        self.assertOneLineError(self.run_e("ZZZZ", "--list"), "No SEC company")
        self.assertOneLineError(self.run_e("ACME", "--concepts", "Nope"), "Nope")
        self.assertIn("needs a list", self.run_e("ACME", "--concepts").stderr)

    def test_a_broken_cache_file_is_fetched_again(self):
        import importlib.util, sys, tempfile
        spec = importlib.util.spec_from_file_location("edgar_facts_t", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "edgar_facts.py"))
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        m.tempfile = type("T", (), {"gettempdir": staticmethod(lambda: self.tmp)})
        m.FIXTURES = None
        cache = os.path.join(self.tmp, "edgar-facts", "CIK0000001234.json")
        self.put(cache, '{"cik": 12')   # cut off mid-write
        m.get_json = lambda url, fixture: FACTS
        self.assertEqual(m.facts(1234)["entityName"], "Acme Corp")
        with open(cache, encoding="utf-8") as f: self.assertEqual(json.load(f)["cik"], 1234)
