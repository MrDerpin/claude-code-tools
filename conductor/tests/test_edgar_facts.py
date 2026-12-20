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
        {"start": "2025-07-01", "end": "2025-09-30", "val": 310, "fy": 2025, "fp": "Q3", "form": "10-Q", "filed": "2025-11-01", "accn": "q3"},
        {"start": "2025-01-01", "end": "2025-12-31", "val": 999, "fy": 2025, "fp": "FY", "form": "8-K", "filed": "2026-06-01", "accn": "k8"}]}},
    "NetIncomeLoss": {"label": "Net Income (Loss)", "units": {"USD": [
        {"start": "2025-01-01", "end": "2025-12-31", "val": -50, "fy": 2025, "fp": "FY", "form": "10-K", "filed": "2026-02-10", "accn": "a2"}]}}},
    "dei": {"EntityCommonStockSharesOutstanding": {"label": "Shares outstanding", "units": {"shares": [
        {"end": "2026-01-31", "val": 5000000, "fy": 2025, "fp": "FY", "form": "10-K", "filed": "2026-02-10", "accn": "a2"}]}}}}}


class EdgarBase(ToolRun):
    def setUp(self):
        super().setUp()
        self.fx = os.path.join(self.tmp, "edgar")
        self.put(os.path.join(self.fx, "search.json"), json.dumps(SEARCH))
        self.put(os.path.join(self.fx, "CIK0000001234.json"), json.dumps(FACTS))
        self.env = {"EDGAR_FIXTURE_DIR": self.fx}

    def run_e(self, *args):
        return self.run_tool("edgar_facts", *args, env=self.env)


class EdgarFacts(EdgarBase):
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

    def test_an_8k_never_wins_over_the_10k(self):   # 8-K / prospectus numbers can be recast or pro forma
        rows = json.loads(self.run_e("ACME", "--concepts", REV, "--json").stdout)["rows"]
        self.assertEqual([x["value"] for x in rows if x["end"] == "2025-12-31"], [1200])
        rows = json.loads(self.run_e("ACME", "--concepts", REV, "--forms", "8-K", "--json").stdout)["rows"]
        self.assertEqual([x["value"] for x in rows], [999])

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


SUB = {"cik": "1234", "name": "Acme Corp", "tickers": ["ACME"], "exchanges": ["NYSE"], "fiscalYearEnd": "1231", "sicDescription": "Widgets",
       "filings": {"recent": {"form": ["10-Q", "10-K", "8-K", "10-K"], "accessionNumber": ["0001-26-000003", "0001-26-000001", "0001-26-000002", "0001-19-000001"],
                              "filingDate": ["2026-05-01", "2026-02-10", "2026-03-01", "2019-02-10"], "reportDate": ["2026-03-31", "2025-12-31", "2026-03-01", "2018-12-31"],
                              "primaryDocument": ["acme-20260331.htm", "acme-20251231.htm", "x.htm", "old.htm"], "isXBRL": [1, 1, 0, 1]}}}


def instance(facts):
    ctx, els = [], []
    for i, (concept, member, start, end, val) in enumerate(facts):
        dims = member if isinstance(member, list) else ([("srt:ProductOrServiceAxis", "acme:" + member)] if member else [])
        seg = ("<xbrli:segment>" + "".join(f'<xbrldi:explicitMember dimension="{ax}">{m}</xbrldi:explicitMember>' for ax, m in dims)
               + "</xbrli:segment>") if dims else ""
        ctx.append(f'<xbrli:context id="c{i}"><xbrli:entity><xbrli:identifier scheme="http://www.sec.gov/CIK">1234</xbrli:identifier>{seg}</xbrli:entity>'
                   f'<xbrli:period><xbrli:startDate>{start}</xbrli:startDate><xbrli:endDate>{end}</xbrli:endDate></xbrli:period></xbrli:context>')
        els.append(f'<us-gaap:{concept} contextRef="c{i}" unitRef="usd" decimals="-6">{val}</us-gaap:{concept}>')
    return ('<?xml version="1.0"?><xbrli:xbrl xmlns:xbrli="http://www.xbrl.org/2003/instance" xmlns:xbrldi="http://xbrl.org/2006/xbrldi" '
            'xmlns:us-gaap="http://fasb.org/us-gaap/2025" xmlns:acme="http://acme.com/2025">' + "".join(ctx) + "".join(els) + "</xbrli:xbrl>")


LABELS = ('<?xml version="1.0"?><link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase" xmlns:xlink="http://www.w3.org/1999/xlink"><link:labelLink>'
          '<link:loc xlink:label="l1" xlink:href="acme-20260331.xsd#acme_GadgetsMember"/>'
          '<link:label xlink:label="t1" xlink:role="http://www.xbrl.org/2003/role/label">Gadgets [Member]</link:label>'
          '<link:labelArc xlink:from="l1" xlink:to="t1"/></link:labelLink></link:linkbase>')


class EdgarSegments(EdgarBase):
    def setUp(self):
        super().setUp()
        self.put(os.path.join(self.fx, "submissions-CIK0000001234.json"), json.dumps(SUB))
        self.put(os.path.join(self.fx, "0001-26-000001-acme-20251231_htm.xml"), instance([
            ("Revenues", "WidgetsMember", "2025-01-01", "2025-12-31", 800),
            ("Revenues", "GadgetsMember", "2025-01-01", "2025-12-31", 200),
            ("Revenues", "WidgetsMember", "2024-01-01", "2024-12-31", 700),
            ("Revenues", "", "2025-01-01", "2025-12-31", 1000),    # the company total, not a segment
            ("Revenues", [("us-gaap:RestatementAxis", "srt:PreviouslyReportedMember")], "2024-01-01", "2024-12-31", 650),
            ("Revenues", [("srt:ConsolidationItemsAxis", "us-gaap:IntersegmentEliminationMember")], "2025-01-01", "2025-12-31", -5),
            ("OperatingIncomeLoss", [("us-gaap:StatementBusinessSegmentsAxis", "acme:HardwareSegmentMember"),
                                     ("srt:ConsolidationItemsAxis", "srt:OperatingSegmentsMember")], "2025-01-01", "2025-12-31", 90)]))
        self.put(os.path.join(self.fx, "0001-26-000003-acme-20260331_htm.xml"), instance([
            ("Revenues", "WidgetsMember", "2026-01-01", "2026-03-31", 210),
            ("NetIncomeLoss", "WidgetsMember", "2026-01-01", "2026-03-31", 5)]))
        self.put(os.path.join(self.fx, "0001-26-000003-acme-20260331_lab.xml"), LABELS)
        self.home = os.path.join(self.tmp, "home")
        self.put(os.path.join(self.home, "config.json"), json.dumps({"sec_user_agent": "Test Person test@example.com"}))
        self.env["CONDUCTOR_HOME"] = self.home

    def test_company_details_for_the_title_cells(self):
        d = json.loads(self.run_e("ACME", "--company", "--json").stdout)
        self.assertEqual((d["company"], d["tickers"], d["exchanges"], d["fiscal_year_end"]), ("Acme Corp", ["ACME"], ["NYSE"], "December 31"))

    def test_segments_from_each_filing_with_labels(self):
        r = self.run_e("ACME", "--segments", "--since", "2021", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        d = json.loads(r.stdout)
        got = {(x["label"], x["end"], x["value"], x["form"]) for x in d["rows"]}
        self.assertEqual(got, {("Widgets", "2025-12-31", 800, "10-K"), ("Gadgets", "2025-12-31", 200, "10-K"),
                               ("Widgets", "2024-12-31", 700, "10-K"), ("Widgets", "2026-03-31", 210, "10-Q"),
                               ("Hardware", "2025-12-31", 90, "10-K")})   # 2024+ style: segment + OperatingSegmentsMember
        self.assertEqual({x["axis"] for x in d["rows"]}, {"ProductOrServiceAxis", "StatementBusinessSegmentsAxis"})
        everything = json.loads(self.run_e("ACME", "--segments", "--since", "2021", "--axes", "all", "--json").stdout)["rows"]
        self.assertEqual({x["axis"] for x in everything} - {"ProductOrServiceAxis", "StatementBusinessSegmentsAxis"},
                         {"RestatementAxis", "ConsolidationItemsAxis"})   # "previously reported" and eliminations only on request
        self.assertEqual(d["filings"], 2)   # the 8-K, the non-XBRL filing and the 2019 10-K are left out

    def test_a_filing_with_a_doctype_is_skipped(self):
        self.put(os.path.join(self.fx, "0001-26-000003-acme-20260331_htm.xml"),
                 '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]>' + instance([("Revenues", "WidgetsMember", "2026-01-01", "2026-03-31", 210)])[21:])
        rows = json.loads(self.run_e("ACME", "--segments", "--since", "2021", "--json").stdout)["rows"]
        self.assertNotIn(210, [x["value"] for x in rows])

    def test_segments_need_the_users_sec_contact(self):
        self.put(os.path.join(self.home, "config.json"), "{}")
        self.assertOneLineError(self.run_e("ACME", "--segments"), "sec_user_agent", "SEC")


class EdgarSegmentsSafety(EdgarSegments):
    """2026-12-19 harm review: names from SEC JSON never leave the cache folder, an error page is never cached as a filing,
    and a company that re-cuts its segments doesn't show the old cut next to the new one."""
    test_company_details_for_the_title_cells = test_segments_from_each_filing_with_labels = None
    test_segments_need_the_users_sec_contact = test_a_filing_with_a_doctype_is_skipped = None

    def edgar(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("edgar_facts_s", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "edgar_facts.py"))
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        m.tempfile = type("T", (), {"gettempdir": staticmethod(lambda: self.tmp)})
        m.FIXTURES = None; m.time = type("Tm", (), {"sleep": staticmethod(lambda s: None), "time": staticmethod(lambda: 0)})
        return m

    def test_odd_filing_names_are_skipped(self):
        m = self.edgar(); asked = []
        m.fetch = lambda url, name, binary=False: asked.append(url) or b"<?xml version='1.0'?><x/>"
        sub = json.loads(json.dumps(SUB)); r = sub["filings"]["recent"]
        r["primaryDocument"][0] = "a/../../../evil.htm"; r["accessionNumber"][1] = "../0001"
        rows, skipped, n = m.segments(1234, sub, {"Revenues"}, None, "2021")
        self.assertEqual(asked, []); self.assertEqual(len(skipped), 2)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "evil_htm.xml")))

    def test_an_error_page_is_not_cached_and_counts_as_skipped(self):
        m = self.edgar()
        m.fetch = lambda url, name, binary=False: b"<html>Request Rate Threshold Exceeded</html>"
        rows, skipped, n = m.segments(1234, SUB, {"Revenues"}, None, "2021")
        self.assertEqual((rows, len(skipped)), ([], 2))
        cache = os.path.join(self.tmp, "edgar-facts")
        self.assertEqual([f for f in (os.listdir(cache) if os.path.isdir(cache) else []) if f.endswith("_htm.xml")], [])

    def test_a_later_filing_replaces_the_old_segment_cut_for_a_period(self):
        self.put(os.path.join(self.fx, "0001-26-000003-acme-20260331_htm.xml"), instance([
            ("Revenues", "DevicesMember", "2025-01-01", "2025-12-31", 1000)]))   # widgets + gadgets merged into Devices
        rows = json.loads(self.run_e("ACME", "--segments", "--since", "2021", "--json").stdout)["rows"]
        fy25 = {(x["label"], x["value"]) for x in rows if x["end"] == "2025-12-31" and x["axis"] == "ProductOrServiceAxis"}
        self.assertEqual(fy25, {("Devices", 1000)})
        self.assertIn(("Widgets", 700), {(x["label"], x["value"]) for x in rows if x["end"] == "2024-12-31"})   # not re-cut: kept
