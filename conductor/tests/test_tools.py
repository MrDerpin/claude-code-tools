"""The scripts in tools/: each one on a small file made here (never a real one), the quotes math offline, and the wiring:
a playbook's `tools:` header lists those scripts in its Workers' brief, and `conductor tools` lists core and plugin tools.
Tests that need python-docx, python-pptx or PyMuPDF skip when the library isn't installed."""
import importlib.util, json, os, subprocess, sys, unittest, datetime
from helpers import ConductorTest, REPO

TOOLS = os.path.join(REPO, "tools")


def has(mod): return importlib.util.find_spec(mod) is not None


class ToolRun(ConductorTest):
    def tool(self, name, *args, check=True):
        r = subprocess.run([sys.executable, os.path.join(TOOLS, name + ".py"), *args], capture_output=True, text=True,
                           timeout=60, cwd=self.tmp)
        if check and r.returncode != 0: self.fail(f"{name} exited {r.returncode}\n{r.stdout}\n{r.stderr}")
        return r.stdout

    def tp(self, name): return os.path.join(self.tmp, name)


class TextTools(ToolRun):
    def test_proof_check_finds_mechanical_slips(self):
        p = self.tp("memo.md")
        self.put(p, "The the plan  is set — mostly .\nUse 5% here and 5 percent there (see note.\n")
        kinds = {h["kind"].split(" (")[0] for h in json.loads(self.tool("proof_check", p, "--json"))}
        for k in ("doubled word", "double space", "spaced em dash", "space before punctuation", "mixed % and 'percent'"):
            self.assertIn(k, kinds)
        self.assertIn("unbalanced", kinds)

    def test_proof_check_clean_file_has_no_hits(self):
        p = self.tp("clean.md"); self.put(p, "# Notes\n\nThe plan is set—mostly. Margins rose 5%.\n")
        self.assertEqual(json.loads(self.tool("proof_check", p, "--json")), [])

    def test_fix_dashes_check_then_fix(self):
        p = self.tp("a.md"); self.put(p, "One — two — three. Keep a – b and a—b.\n")
        self.assertIn("2 spaced em dash", self.tool("fix_dashes", p, "--check"))
        self.assertEqual(open(p).read(), "One — two — three. Keep a – b and a—b.\n")   # --check writes nothing
        self.tool("fix_dashes", p)
        self.assertEqual(open(p).read(), "One—two—three. Keep a – b and a—b.\n")

    def test_md_index_lists_headings_with_lines_and_skips_its_own_output(self):
        d = self.tp("notes"); os.makedirs(d)
        self.put(os.path.join(d, "acct.md"), "# Accounting\n\ntext\n\n## Leases\n\n```\n# not a heading\n```\n#### too deep\n")
        self.put(os.path.join(d, "README.md"), "# Skip me\n")
        out = self.tool("md_index", d, "--out", os.path.join(d, "index.md"))
        self.assertIn("2 headings from 1 files", out)
        text = open(os.path.join(d, "index.md")).read()
        self.assertIn("- Accounting (acct.md:1)", text); self.assertIn("  - Leases (acct.md:5)", text)
        self.assertNotIn("not a heading", text); self.assertNotIn("too deep", text); self.assertNotIn("Skip me", text)
        self.assertNotIn("index.md:", self.tool("md_index", d))   # a second run doesn't index the first run's file


@unittest.skipUnless(has("docx"), "python-docx not installed")
class WordTools(ToolRun):
    def make(self):
        import docx
        from docx.shared import Pt
        doc = docx.Document()
        doc.add_heading("Title", 1); doc.add_heading("Jumped", 3)
        r = doc.add_paragraph().add_run("Fake Heading"); r.bold = True
        p = doc.add_paragraph(); r = p.add_run("Body text — with a dash."); r.font.size = Pt(11); r.font.name = "Arial"
        doc.add_paragraph(""); doc.add_paragraph("")
        path = self.tp("doc.docx"); doc.save(path); return path

    def test_docx_check_reports_structure(self):
        r = json.loads(self.tool("docx_check", self.make(), "--json"))
        self.assertEqual([h[1] for h in r["headings"]], [1, 3])
        self.assertEqual(len(r["skipped_heading_levels"]), 1)
        self.assertIn("Fake Heading", [t for _, t in r["fake_headings"]])
        self.assertIn("Arial", dict(r["fonts_by_chars"])); self.assertIn("11pt", dict(r["sizes_by_chars"]))
        self.assertTrue(r["blank_runs_start_at_para"])

    def test_fix_dashes_keeps_word_formatting(self):
        import docx
        path = self.make(); self.tool("fix_dashes", path)
        runs = [r for p in docx.Document(path).paragraphs for r in p.runs if "dash" in r.text]
        self.assertEqual(runs[0].text, "Body text—with a dash."); self.assertEqual(runs[0].font.name, "Arial")

    def test_fix_dashes_refuses_an_open_file(self):
        path = self.make(); self.put(self.tp("~$doc.docx"), "lock")
        r = subprocess.run([sys.executable, os.path.join(TOOLS, "fix_dashes.py"), path], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)


@unittest.skipUnless(has("pptx"), "python-pptx not installed")
class DeckTools(ToolRun):
    def make(self, n=4):
        from pptx import Presentation
        from pptx.util import Inches
        prs = Presentation()
        for i in range(n):
            s = prs.slides.add_slide(prs.slide_layouts[1]); s.shapes.title.text = f"Slide {i + 1}"
            s.placeholders[1].text = "point"
        s.shapes.add_textbox(Inches(9), Inches(1), Inches(3), Inches(1)).text_frame.text = "off the edge"
        path = self.tp("deck.pptx"); prs.save(path); return path

    def test_deck_check_flags_off_slide_shape(self):
        r = json.loads(self.tool("deck_check", self.make(), "--json"))
        self.assertEqual(r["slides"], 4)
        last = [s for s in r["per_slide"] if s["slide"] == 4]
        self.assertTrue(last and any("runs off the slide" in i for i in last[0]["issues"]), r["per_slide"])

    def test_deck_delete_saves_a_copy_and_leaves_the_original(self):
        from pptx import Presentation
        path = self.make(); before = open(path, "rb").read()
        self.tool("deck_delete", path, "--slides", "2-3")
        copy = self.tp("deck — edited.pptx")
        self.assertEqual([s.shapes.title.text for s in Presentation(copy).slides], ["Slide 1", "Slide 4"])
        self.assertEqual(open(path, "rb").read(), before)

    def test_deck_delete_refuses_bad_slide_numbers(self):
        r = subprocess.run([sys.executable, os.path.join(TOOLS, "deck_delete.py"), self.make(), "--slides", "9"],
                           capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)


@unittest.skipUnless(has("pymupdf") or has("fitz"), "PyMuPDF not installed")
class PdfTools(ToolRun):
    def make(self, toc=False):
        try: import pymupdf as fitz
        except ImportError: import fitz
        doc = fitz.open()
        for i, body in enumerate(["Cover page", "Enterprise value bridges equity value", "Accretion and dilution"], 1):
            pg = doc.new_page(); pg.insert_text((72, 60), "www.example-header.com"); pg.insert_text((72, 100), body)
        if toc: doc.set_toc([[1, "Valuation", 2], [1, "Mergers", 3]])
        path = self.tp("guide.pdf"); doc.save(path); doc.close(); return path

    def test_find_and_pages(self):
        p = self.make()
        self.assertIn("p.2", self.tool("pdf_text", p, "--find", "enterprise value"))
        out = self.tool("pdf_text", p, "--pages", "3")
        self.assertIn("Accretion", out); self.assertNotIn("Enterprise", out)

    def test_toc_or_first_lines_without_running_header(self):
        self.assertIn("Mergers .... p.3", self.tool("pdf_text", self.make(toc=True)))
        out = self.tool("pdf_text", self.make())
        self.assertIn("p.2: Enterprise value", out); self.assertNotIn("example-header", out)


class QuotesMath(unittest.TestCase):
    """quotes.summarize on canned Yahoo replies: no network."""
    def setUp(self):
        spec = importlib.util.spec_from_file_location("quotes", os.path.join(TOOLS, "quotes.py"))
        self.q = importlib.util.module_from_spec(spec); spec.loader.exec_module(self.q)
        self.today = datetime.date(2026, 12, 18)

    def reply(self, price, ccy, fin_ccy, eps, rev=1e9, ev=4e9, trend_end="2027-12-31"):
        chart = {"meta": {"regularMarketPrice": price, "currency": ccy, "regularMarketTime": 0}}
        qs = {"financialData": {"targetMeanPrice": {"raw": price * 1.5}, "numberOfAnalystOpinions": {"raw": 5},
                                "financialCurrency": fin_ccy},
              "defaultKeyStatistics": {"enterpriseValue": {"raw": ev}},
              "earningsTrend": {"trend": [{"period": "0y", "endDate": "2026-12-31", "earningsEstimate": {"avg": {"raw": 9}}},
                                          {"period": "+1y", "endDate": trend_end, "earningsEstimate": {"avg": {"raw": eps}},
                                           "revenueEstimate": {"avg": {"raw": rev}}}]}}
        return {"chart": {"result": [chart]}}, {"quoteSummary": {"result": [qs]}}

    def test_forward_year_skips_one_ending_within_90_days(self):
        r = self.q.summarize("ACME", *self.reply(40.0, "USD", "USD", 2.0), self.today)
        self.assertEqual(r["fwd_fy_end"], "2027-12-31"); self.assertEqual(r["fwd_pe"], 20.0); self.assertEqual(r["fwd_ev_rev"], 4.0)

    def test_pence_quote_against_pound_estimates(self):
        r = self.q.summarize("VOD.L", *self.reply(30.0, "GBp", "GBP", 0.03), self.today)
        self.assertEqual(r["fwd_pe"], 10.0); self.assertIn("pence", r["note"])

    def test_broken_eps_gives_no_pe_and_a_note(self):
        r = self.q.summarize("VOD.L", *self.reply(30.0, "GBp", "GBP", 0.00003), self.today)
        self.assertIsNone(r["fwd_pe"]); self.assertIn("broken", r["note"])

    def test_currency_mismatch_gives_no_ratios(self):
        r = self.q.summarize("NOK", *self.reply(8.0, "USD", "EUR", 0.5), self.today)
        self.assertIsNone(r["fwd_pe"]); self.assertIsNone(r["fwd_ev_rev"]); self.assertIn("EUR", r["note"])


class Wiring(ConductorTest):
    def spawn(self, playbook):
        n = len(self.calls("claude"))
        self.cli("spawn", playbook, "job", env={"FAKE_CLAUDE_SLEEP": "20"})
        call = self.wait_for(lambda: self.calls("claude")[n:])[0]
        return call["argv"][call["argv"].index("-p") + 1]

    def test_playbook_tools_header_lists_those_scripts_only(self):
        prompt = self.spawn("proofread")
        self.assertIn("Scripts for this job", prompt)
        self.assertIn(os.path.join(self.home, "tools", "proof_check.py"), prompt)
        self.assertIn(os.path.join(self.home, "tools", "fix_dashes.py"), prompt)
        self.assertNotIn("deck_check.py", prompt)

    def test_playbook_without_tools_gets_no_list(self):
        self.assertNotIn("Scripts for this job", self.spawn("model-formatting"))

    def test_conductor_tools_lists_core_and_plugin_tools(self):
        self.put(os.path.join(self.home, "plugins", "studying", "tools", "demo_tool.py"), '"""demo_tool.py: a demo."""\n')
        rows = json.loads(self.cli("tools", "--json").stdout)
        names = {(r["plugin"], os.path.basename(r["path"])) for r in rows}
        self.assertIn(("", "proof_check.py"), names); self.assertIn(("studying", "demo_tool.py"), names)
        self.assertNotIn(("", "_textio.py"), names)
        self.assertIn("proof_check.py", self.cli("tools").stdout)

    def test_every_tools_header_names_real_scripts(self):
        from_cli = json.loads(self.cli("json").stdout)["playbooks"]
        import re
        for pb in from_cli:
            path = next(os.path.join(r, pb["id"], "PLAYBOOK.md") for r in
                        [os.path.join(REPO, "playbooks"), *[os.path.join(REPO, "plugins", p, "playbooks") for p in os.listdir(os.path.join(REPO, "plugins"))]]
                        if os.path.isfile(os.path.join(r, pb["id"], "PLAYBOOK.md")))
            m = re.search(r"^tools: (.*)$", open(path).read().split("\n---\n")[0], re.M)
            for name in [x.strip() for x in (m.group(1).split(",") if m else []) if x.strip()]:
                self.assertTrue(os.path.isfile(os.path.join(TOOLS, name + ".py")), f"{pb['id']} names missing tool {name}")


if __name__ == "__main__":
    unittest.main()
