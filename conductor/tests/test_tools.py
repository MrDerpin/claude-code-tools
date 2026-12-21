"""The scripts in tools/: each one on a small file made here (never a real one), the quotes math offline, and the wiring:
a playbook's `tools:` header lists those scripts in its Workers' brief, and `conductor tools` lists core and plugin tools.
Tests that need python-docx, python-pptx or PyMuPDF skip when the library isn't installed."""
import importlib, importlib.util, json, os, subprocess, sys, unittest, datetime
from helpers import ConductorTest, REPO, read_file

TOOLS = os.path.join(REPO, "tools")


def has(mod):
    """True only if the library imports: python-pptx can be installed while its lxml dependency isn't."""
    if importlib.util.find_spec(mod) is None: return False
    try: importlib.import_module(mod); return True
    except Exception: return False


class ToolRun(ConductorTest):
    def run_tool(self, name, *args, env=None):
        """The whole CompletedProcess, for checking exit codes and stderr."""
        path = name if name.endswith(".py") else os.path.join(TOOLS, name + ".py")
        return subprocess.run([sys.executable, path, *args], capture_output=True, text=True, timeout=60, cwd=self.tmp,
                              env={**os.environ, **(env or {})})

    def assertOneLineError(self, r, *words):
        """Exit 1 with one line on stderr (no traceback) that has these words in it."""
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertTrue(r.stderr.strip(), "nothing on stderr")
        for w in words: self.assertIn(w, r.stderr)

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
        self.assertEqual(read_file(p), "One — two — three. Keep a – b and a—b.\n")   # --check writes nothing
        self.tool("fix_dashes", p)
        self.assertEqual(read_file(p), "One—two—three. Keep a – b and a—b.\n")

    def test_md_index_lists_headings_with_lines_and_skips_its_own_output(self):
        d = self.tp("notes"); os.makedirs(d)
        self.put(os.path.join(d, "acct.md"), "# Accounting\n\ntext\n\n## Leases\n\n```\n# not a heading\n```\n#### too deep\n")
        self.put(os.path.join(d, "README.md"), "# Skip me\n")
        out = self.tool("md_index", d, "--out", os.path.join(d, "index.md"))
        self.assertIn("2 headings from 1 files", out)
        text = read_file(os.path.join(d, "index.md"))
        self.assertIn("- Accounting (acct.md:1)", text); self.assertIn("  - Leases (acct.md:5)", text)
        self.assertNotIn("not a heading", text); self.assertNotIn("too deep", text); self.assertNotIn("Skip me", text)
        self.assertNotIn("index.md:", self.tool("md_index", d))   # a second run doesn't index the first run's file


    def test_fix_dashes_leaves_code_tables_attributions_and_line_endings(self):
        p = self.tp("b.md")
        src = ("Real — one.\r\n```\ncode — x\n```\n~~~\ntilde — y\n~~~\nUse `a — b` and c — d.\r\n"
               "| A | B |\n|---|---|\n| x | — |\n— Attribution\n")
        with open(p, "w", newline="") as f: f.write(src)
        self.assertIn("2 spaced em dashes closed", self.tool("fix_dashes", p))
        self.assertEqual(read_file(p, newline=""), src.replace("Real — one", "Real—one").replace("c — d", "c—d"))

    def test_fix_dashes_non_utf8_file_gives_one_line_error(self):
        p = self.tp("old.txt")
        with open(p, "wb") as f: f.write(b"caf\xe9 \x97 done\n")
        self.assertOneLineError(self.run_tool("fix_dashes", p), "UTF-8")
        self.assertEqual(read_file(p, mode="rb"), b"caf\xe9 \x97 done\n")

    def test_proof_check_capitalization_is_fast_and_skips_sentence_starts(self):
        import time
        p = self.tp("long.md")
        line = ("The Federal Reserve met. Later the federal reserve cut rates and the federal budget grew, "
                "said Morgan Stanley Wealth Management while Goldman Sachs analysts in New York waited. ")
        self.put(p, (line * 1800) + "\n")   # ~54k words: the old per-term regex took over 10 s
        t = time.time(); hits = json.loads(self.tool("proof_check", p, "--json")); took = time.time() - t
        self.assertLess(took, 5)
        pairs = [h["text"] for h in hits if h["kind"] == "term capitalized two ways"]
        self.assertIn("Federal Reserve / federal reserve", pairs)
        self.assertFalse([x for x in pairs if x.startswith("The ")], pairs)

    def test_proof_check_list_markers_and_smileys_arent_unbalanced(self):
        p = self.tp("lists.md"); self.put(p, "Pick a) one, b) two or 3) three. Nice :) and (see note) too.\nOpen (here.\n")
        hits = [h for h in json.loads(self.tool("proof_check", p, "--json")) if h["kind"].startswith("unbalanced")]
        self.assertEqual([h["where"] for h in hits], ["line 2"])

    def test_md_index_hash_in_title_front_matter_and_tilde_fences(self):
        d = self.tp("n2"); os.makedirs(d)
        self.put(os.path.join(d, "c.md"), "---\ntitle: x\n# not a heading\n---\n# Learning C#\n## Closed ##\n~~~\n# in tilde\n~~~\n")
        out = self.tool("md_index", d)
        self.assertIn("- Learning C# (c.md:5)", out); self.assertIn("  - Closed (c.md:6)", out)
        self.assertNotIn("not a heading", out); self.assertNotIn("in tilde", out)

    def test_md_index_bad_options_give_usage(self):
        d = self.tp("n3"); os.makedirs(d)
        for args in (["--depth"], ["--depth", "x"], ["--out"]):
            self.assertOneLineError(self.run_tool("md_index", d, *args), args[0])


class MissingLibrary(ToolRun):
    """With the library blocked, each tool says how to install it in one line instead of a traceback."""
    def test_missing_libraries_name_the_pip_package(self):
        fake = self.tp("blocked")
        for mod in ("docx", "pptx", "pymupdf", "fitz"): self.put(os.path.join(fake, mod + ".py"), "raise ImportError('blocked')\n")
        env = {"PYTHONPATH": fake}
        for f in ("a.docx", "a.pptx", "a.pdf"): self.put(self.tp(f), "x")
        for name, args, pkg in (("docx_check", ["a.docx"], "python-docx"), ("fix_dashes", ["a.docx"], "python-docx"),
                                ("proof_check", ["a.docx"], "python-docx"), ("deck_check", ["a.pptx"], "python-pptx"),
                                ("deck_delete", ["a.pptx", "--slides", "1"], "python-pptx"), ("pdf_text", ["a.pdf"], "pymupdf"),
                                ("proof_check", ["a.pdf"], "pymupdf")):
            self.assertOneLineError(self.run_tool(name, *args, env=env), f"needs {pkg}: pip3 install {pkg}")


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

    def test_fix_dashes_reaches_hyperlink_runs_and_counts_a_split_dash_once(self):
        import docx
        from docx.oxml import OxmlElement
        doc = docx.Document(); p = doc.add_paragraph(); p.add_run("See ")
        link = OxmlElement("w:hyperlink"); r = OxmlElement("w:r"); t = OxmlElement("w:t")
        t.text = "the guide — part two"; r.append(t); link.append(r); p._p.append(link)
        p.add_run(" — then stop.")
        q = doc.add_paragraph(); q.add_run("a "); q.add_run("\u2014"); q.add_run(" b")
        path = self.tp("link.docx"); doc.save(path)
        self.assertIn("3 spaced em dashes found", self.tool("fix_dashes", path, "--check"))
        self.tool("fix_dashes", path)
        W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"
        texts = ["".join(t.text for t in p._p.iter(W)) for p in docx.Document(path).paragraphs]
        self.assertEqual(texts, ["See the guide\u2014part two\u2014then stop.", "a\u2014b"])

    def test_docx_check_heading_theme_font_and_bare_section(self):
        import docx
        doc = docx.Document(); doc.add_heading("Heading", 1); doc.add_paragraph("body")
        sect = doc.sections[0]._sectPr
        for c in list(sect): sect.remove(c)   # a <w:sectPr/> with no page size or margins
        path = self.tp("theme.docx"); doc.save(path)
        import re, zipfile
        with zipfile.ZipFile(path) as z:
            theme = z.read(next(n for n in z.namelist() if n.startswith("word/theme/")))
        major = re.search(rb'<a:majorFont>\s*<a:latin typeface="([^"]+)"', theme).group(1).decode()
        minor = re.search(rb'<a:minorFont>\s*<a:latin typeface="([^"]+)"', theme).group(1).decode()
        r = json.loads(self.tool("docx_check", path, "--json"))
        fonts = dict(r["fonts_by_chars"])
        self.assertEqual(fonts.get(major + " (theme)"), len("Heading"), fonts)
        self.assertEqual(fonts.get(minor + " (theme)"), len("body"), fonts)
        self.assertIsNone(r["margins_in"]["top_margin"])

    def test_broken_word_files_give_one_line_errors(self):
        import zipfile
        empty, junk, nozip = self.tp("empty.docx"), self.tp("junk.docx"), self.tp("parts.docx")
        self.put(empty, ""); self.put(junk, "not a zip")
        with zipfile.ZipFile(nozip, "w") as z: z.writestr("a.txt", "x")
        for f in (empty, junk, nozip):
            for name in ("fix_dashes", "docx_check", "proof_check"):
                self.assertOneLineError(self.run_tool(name, f), "couldn't open", os.path.basename(f))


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
        path = self.make(); before = read_file(path, mode="rb")
        self.tool("deck_delete", path, "--slides", "2-3")
        copy = self.tp("deck — edited.pptx")
        self.assertEqual([s.shapes.title.text for s in Presentation(copy).slides], ["Slide 1", "Slide 4"])
        self.assertEqual(read_file(path, mode="rb"), before)

    def test_deck_delete_refuses_bad_slide_numbers(self):
        r = subprocess.run([sys.executable, os.path.join(TOOLS, "deck_delete.py"), self.make(), "--slides", "9"],
                           capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)

    def test_deck_check_subtitle_theme_color_inherited_size_and_line_breaks(self):
        from pptx import Presentation
        from pptx.util import Inches
        from pptx.enum.dml import MSO_THEME_COLOR
        prs = Presentation()
        s = prs.slides.add_slide(prs.slide_layouts[0]); s.placeholders[1].text = "Only a subtitle"
        s2 = prs.slides.add_slide(prs.slide_layouts[5]); s2.shapes.title.text = "Colors"
        r = s2.shapes.add_textbox(Inches(1), Inches(2), Inches(4), Inches(1)).text_frame.paragraphs[0].add_run()
        r.text = "accent text"; r.font.color.theme_color = MSO_THEME_COLOR.ACCENT_1
        s2.shapes.add_textbox(Inches(1), Inches(4), Inches(6), Inches(0.5)).text_frame.text = "a\vb\vc\vd\ve\vf"
        path = self.tp("look.pptx"); prs.save(path)
        r = json.loads(self.tool("deck_check", path, "--json"))
        issues = {x["slide"]: x["issues"] for x in r["per_slide"]}
        self.assertIn("no title", issues[1])                                   # a subtitle isn't a title
        self.assertEqual(dict(r["colors_by_chars"]).get("ACCENT_1"), len("accent text"))
        sizes = dict(r["sizes_by_chars"])
        self.assertEqual(sizes.get("44pt"), len("Colors"))                     # the title size comes from the master
        self.assertEqual(sizes.get("32pt"), len("Only a subtitle"))
        self.assertTrue(any("TextBox" in i and "overflows" in i for i in issues.get(2, [])), issues)

    def test_deck_delete_rejects_bad_ranges_and_writes_nothing(self):
        path = self.make()
        for spec in ("a", "-2", "3-", "2-1"):
            r = self.run_tool("deck_delete", path, "--slides", spec)
            self.assertEqual(r.returncode, 1, spec); self.assertNotIn("Traceback", r.stderr)
        self.assertFalse(os.path.exists(self.tp("deck — edited.pptx")))

    def test_deck_delete_never_overwrites_an_earlier_copy(self):
        from pptx import Presentation
        path = self.make()
        self.tool("deck_delete", path, "--slides", "1"); self.tool("deck_delete", path, "--slides", "2")
        self.assertEqual(len(Presentation(self.tp("deck — edited.pptx")).slides), 3)
        self.assertEqual([s.shapes.title.text for s in Presentation(self.tp("deck — edited (2).pptx")).slides],
                         ["Slide 1", "Slide 3", "Slide 4"])

    def test_deck_delete_takes_deleted_slides_out_of_sections_and_custom_shows(self):
        """2026-12-19 audit: a section or custom show still listing a deleted slide makes PowerPoint ask to repair."""
        import zipfile
        from lxml import etree
        from pptx import Presentation
        path = self.make()
        prs = Presentation(path); pres = prs.part._element
        ids = [s.get("id") for s in prs.slides._sldIdLst]; rids = [s.rId for s in prs.slides._sldIdLst]
        p14, p, r = ("http://schemas.microsoft.com/office/powerpoint/2010/main", "http://schemas.openxmlformats.org/presentationml/2006/main",
                     "http://schemas.openxmlformats.org/officeDocument/2006/relationships")
        ext = etree.SubElement(pres, f"{{{p}}}extLst")
        e = etree.SubElement(ext, f"{{{p}}}ext", uri="{521415D9-36F7-43E2-AB2F-B90AF26B5E84}")
        sl = etree.SubElement(e, f"{{{p14}}}sectionLst")
        for name, members in (("Intro", ids[:2]), ("Body", ids[2:])):
            sec = etree.SubElement(sl, f"{{{p14}}}section", name=name, id="{00000000-0000-0000-0000-00000000000%d}" % len(name))
            lst = etree.SubElement(sec, f"{{{p14}}}sldIdLst")
            for i in members: etree.SubElement(lst, f"{{{p14}}}sldId", id=i)
        shows = etree.Element(f"{{{p}}}custShowLst")
        show = etree.SubElement(shows, f"{{{p}}}custShow", name="Short", id="0")
        sld_lst = etree.SubElement(show, f"{{{p}}}sldLst")
        for rid in rids: etree.SubElement(sld_lst, f"{{{p}}}sld", {f"{{{r}}}id": rid})
        pres.insert(list(pres).index(pres.find(f"{{{p}}}notesSz")) + 1, shows)
        prs.save(path)
        self.tool("deck_delete", path, "--slides", "2-3")
        with zipfile.ZipFile(self.tp("deck — edited.pptx")) as z: xml = etree.fromstring(z.read("ppt/presentation.xml"))
        left = {x.get("id") for x in xml.iter(f"{{{p}}}sldId")}
        in_sections = [x.get("id") for x in xml.iter(f"{{{p14}}}sldId")]
        self.assertEqual(sorted(in_sections), sorted(left)); self.assertEqual(len(left), 2)
        self.assertEqual([x.get(f"{{{r}}}id") for x in xml.iter(f"{{{p}}}sld")], [rids[0], rids[3]])
        self.assertEqual(len(Presentation(self.tp("deck — edited.pptx")).slides), 2)

    def test_out_never_replaces_a_file_or_the_original_in_other_case(self):
        path = self.make(); other = self.tp("other.pptx"); self.put(other, "mine")
        self.assertOneLineError(self.run_tool("deck_delete", path, "--slides", "1", "--out", other), "already exists")
        self.assertEqual(read_file(other), "mine")
        before = read_file(path, mode="rb")
        self.assertOneLineError(self.run_tool("deck_delete", path, "--slides", "1", "--out", self.tp("DECK.pptx")), "different file")
        self.assertEqual(read_file(path, mode="rb"), before)

    def test_broken_decks_give_one_line_errors(self):
        empty, junk = self.tp("empty.pptx"), self.tp("junk.pptx")
        self.put(empty, ""); self.put(junk, "not a zip")
        for f in (empty, junk):
            self.assertOneLineError(self.run_tool("deck_check", f), "couldn't open", os.path.basename(f))
            self.assertOneLineError(self.run_tool("deck_delete", f, "--slides", "1"), "couldn't open")

    def test_extract_pptx_follows_absolute_relationship_targets(self):
        import re, zipfile
        src = self.make(n=1); dst = self.tp("abs.pptx")
        from pptx import Presentation
        prs = Presentation(src); prs.slides[0].notes_slide.notes_text_frame.text = "speaker notes"; prs.save(src)
        with zipfile.ZipFile(src) as zi, zipfile.ZipFile(dst, "w") as zo:
            for n in zi.namelist():
                d = zi.read(n)
                if n == "ppt/_rels/presentation.xml.rels": d = d.replace(b'Target="slides/', b'Target="/ppt/slides/')
                if n.startswith("ppt/slides/_rels/"): d = re.sub(rb'Target="\.\./notesSlides/', b'Target="/ppt/notesSlides/', d)
                zo.writestr(n, d)
        r = self.run_tool(os.path.join(REPO, "app", "checkers", "extract_pptx.py"), dst)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Slide 1", r.stdout); self.assertIn("speaker notes", r.stdout)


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

    def test_bad_options_give_usage(self):
        p = self.make()
        self.assertOneLineError(self.run_tool("pdf_text", p, "--find"), "--find")
        self.assertOneLineError(self.run_tool("pdf_text", p, "--pages"), "--pages")
        for spec in ("x", "3-", "-2"):
            self.assertOneLineError(self.run_tool("pdf_text", p, "--pages", spec), "--pages")

    def test_broken_and_encrypted_pdfs_give_one_line_errors(self):
        try: import pymupdf as fitz
        except ImportError: import fitz
        empty, junk, locked = self.tp("empty.pdf"), self.tp("junk.pdf"), self.tp("locked.pdf")
        self.put(empty, ""); self.put(junk, "not a pdf")
        doc = fitz.open(); doc.new_page().insert_text((72, 72), "secret")
        doc.save(locked, encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw="o", user_pw="u"); doc.close()
        for f in (empty, junk, locked):
            for name in ("pdf_text", "proof_check"):
                self.assertOneLineError(self.run_tool(name, f), "couldn't open", os.path.basename(f))
        self.assertIn("password", self.run_tool("pdf_text", locked).stderr)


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

    def test_null_sections_dont_crash(self):
        chart = {"chart": {"result": [{"meta": {"regularMarketPrice": 10.0, "currency": "USD"}}]}}
        qs = {"quoteSummary": {"result": [{"financialData": None, "defaultKeyStatistics": None, "earningsTrend": None}]}}
        r = self.q.summarize("ACME", chart, qs, self.today)
        self.assertEqual(r["price"], 10.0); self.assertIsNone(r["fwd_pe"]); self.assertNotIn("None", r["note"])

    def test_empty_result_is_no_data(self):
        for chart, qs in (({"chart": {"result": []}}, {"quoteSummary": {"result": []}}),
                          ({"chart": {"result": None, "error": {"code": "Not Found"}}}, {"quoteSummary": None})):
            r = self.q.summarize("NOPE", chart, qs, self.today)
            self.assertTrue(r.get("no_data")); self.assertNotIn("currency", r)


class Wiring(ConductorTest):
    def spawn(self, playbook):
        n = len(self.calls("claude"))
        self.cli("spawn", playbook, "job", env={"FAKE_CLAUDE_SLEEP": "20"})
        call = self.wait_for(lambda: self.calls("claude")[n:])[0]
        return call["argv"][call["argv"].index("-p") + 2]   # -p, then -- (end of options), then the message

    def test_playbook_tools_header_lists_those_scripts_only(self):
        prompt = self.spawn("proofread")
        self.assertIn("Scripts for this job", prompt)
        self.assertIn(os.path.join(self.home, "tools", "proof_check.py"), prompt)
        self.assertIn(os.path.join(self.home, "tools", "fix_dashes.py"), prompt)
        self.assertNotIn("deck_check.py", prompt)

    def test_playbook_without_tools_gets_no_list(self):
        self.put(os.path.join(self.home, "playbooks", "no-tools", "PLAYBOOK.md"),
                 "---\nrole: Plain Helper\nmodel: haiku\nskills: none\nuse_when: a test.\n---\n# Plain Helper\n")
        self.assertNotIn("Scripts for this job", self.spawn("no-tools"))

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
            m = re.search(r"^tools: (.*)$", read_file(path).split("\n---\n")[0], re.M)
            for name in [x.strip() for x in (m.group(1).split(",") if m else []) if x.strip()]:
                self.assertTrue(os.path.isfile(os.path.join(TOOLS, name + ".py")), f"{pb['id']} names missing tool {name}")


if __name__ == "__main__":
    unittest.main()
