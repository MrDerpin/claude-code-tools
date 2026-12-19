"""tools/style_extract.py and tools/style_apply.py (2026-12-18): the house style measured from samples with no model
(dominance threshold, every file an equal say, titles vs body), applied to a copy (original unchanged, --check writes
nothing, footnote sizes kept, lock files refused), style.json never overwritten once edited by hand, and the
`conductor learn` hook that writes style.json first. Small files are built here; skips without the Office libraries."""
import importlib.util, json, os, subprocess, sys, unittest
from helpers import ConductorTest, REPO, read_file

TOOLS = os.path.join(REPO, "tools")
OFFICE = all(importlib.util.find_spec(m) for m in ("docx", "pptx", "openpyxl"))


class StyleRun(ConductorTest):
    def run_tool(self, name, *args):
        return subprocess.run([sys.executable, os.path.join(TOOLS, name + ".py"), *args], capture_output=True, text=True,
                              timeout=60, cwd=self.tmp)

    def ok(self, name, *args):
        r = self.run_tool(name, *args)
        if r.returncode != 0: self.fail(f"{name} exited {r.returncode}\n{r.stdout}\n{r.stderr}")
        return r.stdout

    def fails(self, r, *words):
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        for w in words: self.assertIn(w, r.stderr)

    def tp(self, *parts):
        p = os.path.join(self.tmp, *parts)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        return p

    def extract(self, *paths):
        return json.loads(self.ok("style_extract", *paths, "--json"))

    # ---- sample builders ----
    def docx(self, name, body_font="Garamond", body_pt=12, paras=4, title=("Annual Review", 24), heading=("Results", 16),
             heading_style=True, extra=()):
        import docx
        from docx.shared import Pt
        d = docx.Document()
        def para(text, font, pt, style=None, bold=False):
            p = d.add_paragraph(style=style); r = p.add_run(text)
            r.font.name, r.font.size, r.bold = font, Pt(pt), bold
            return p
        if title: para(title[0], body_font, title[1], "Title" if heading_style else None, bold=not heading_style)
        if heading: para(heading[0], body_font, heading[1], "Heading 1" if heading_style else None)
        for i in range(paras): para(f"Body paragraph {i} explains the quarter in plain words, with numbers.", body_font, body_pt)
        for text, font, pt in extra: para(text, font, pt)
        path = self.tp(name); d.save(path); return path


@unittest.skipUnless(OFFICE, "python-docx, python-pptx and openpyxl needed")
class Extract(StyleRun):
    def test_word_body_title_and_heading_by_style_name(self):
        a, b = self.docx("s/a.docx"), self.docx("s/b.docx")
        st = self.extract(a, b)["docx"]
        self.assertEqual(st["body"], {"font": "Garamond", "size": 12})
        self.assertEqual(st["title"], {"font": "Garamond", "size": 24})
        self.assertEqual(st["heading1"], {"font": "Garamond", "size": 16})
        self.assertEqual(st["margins_in"], {"top": 1.0, "bottom": 1.0, "left": 1.25, "right": 1.25})   # python-docx's blank page

    def test_larger_short_lines_are_titles_and_headings_without_heading_styles(self):
        p = self.docx("s/plain.docx", heading_style=False, extra=[("A 24pt sentence that is long enough to be body text, really.", "Garamond", 24)])
        st = self.extract(p)["docx"]
        self.assertEqual(st["title"]["size"], 24)        # first short line, the largest
        self.assertEqual(st["heading1"]["size"], 16)     # the next larger short line
        self.assertEqual(st["body"]["size"], 12)         # the long 24pt sentence stays body, but is outvoted

    def test_a_value_below_70_percent_is_left_out_and_listed(self):
        p = self.docx("s/mixed.docx", paras=3, title=None, heading=None,
                      extra=[(f"Arial paragraph {i} goes on about margins and the outlook for next year.", "Arial", 12) for i in range(2)])
        st = self.extract(p)["docx"]
        self.assertNotIn("font", st["body"])             # Garamond ~60%, Arial ~40%
        self.assertEqual(st["body"]["size"], 12)
        out = self.ok("style_extract", p)
        self.assertIn("Left out", out); self.assertIn("docx body font: Garamond 59%, Arial 41%", out)

    def test_every_file_has_an_equal_say(self):
        big = self.docx("s/big.docx", body_font="Arial", paras=60)
        smalls = [self.docx(f"s/small{i}.docx", paras=1) for i in range(3)]
        self.assertEqual(self.extract(big, *smalls)["docx"]["body"]["font"], "Garamond")   # 3 of 4 files, not most characters

    def test_deck_title_placeholder_and_largest_text_fallback(self):
        from pptx import Presentation
        from pptx.util import Pt, Inches
        prs = Presentation()
        for i in range(3):
            s = prs.slides.add_slide(prs.slide_layouts[1])
            s.shapes.title.text_frame.text = f"Slide {i}"
            body = s.placeholders[1].text_frame; body.text = "A point about the market that runs a while."
            for r in [*s.shapes.title.text_frame.paragraphs[0].runs, *body.paragraphs[0].runs]:
                r.font.name = "Garamond"
            s.shapes.title.text_frame.paragraphs[0].runs[0].font.size = Pt(36)
            body.paragraphs[0].runs[0].font.size = Pt(16)
        path = self.tp("d/deck.pptx"); prs.save(path)
        st = self.extract(path)["pptx"]
        self.assertEqual(st["title"], {"font": "Garamond", "size": 36})
        self.assertEqual(st["body"], {"font": "Garamond", "size": 16})
        prs = Presentation()   # no title placeholders at all: the largest short text on each slide is its title
        for i in range(2):
            s = prs.slides.add_slide(prs.slide_layouts[6])
            for text, pt, top in ((f"Heading {i}", 30, 0.5), ("Body text in a box that says something useful here.", 14, 2)):
                r = s.shapes.add_textbox(Inches(1), Inches(top), Inches(8), Inches(1)).text_frame.paragraphs[0].add_run()
                r.text, r.font.size, r.font.name = text, Pt(pt), "Arial"
        path = self.tp("d2/boxes.pptx"); prs.save(path)
        st = self.extract(path)["pptx"]
        self.assertEqual(st["title"]["size"], 30); self.assertEqual(st["body"]["size"], 14)
        prs = Presentation()   # a dense one-pager: 11pt section labels over 6pt text are not slide titles
        s = prs.slides.add_slide(prs.slide_layouts[6])
        for text, pt, top in (("Thesis", 11, 0.5), ("Small dense text that fills the page with detail and numbers.", 6, 1),
                              ("More small dense text with another long line of detail here.", 6, 2)):
            r = s.shapes.add_textbox(Inches(1), Inches(top), Inches(8), Inches(1)).text_frame.paragraphs[0].add_run()
            r.text, r.font.size, r.font.name = text, Pt(pt), "Garamond"
        path = self.tp("d3/onepager.pptx"); prs.save(path)
        self.assertNotIn("title", self.extract(path)["pptx"])

    def test_spreadsheet_body_and_bold_text_header(self):
        import openpyxl
        from openpyxl.styles import Font
        wb = openpyxl.Workbook(); ws = wb.active
        for c, h in enumerate(("Revenue", "Margin", "Growth"), 1):
            ws.cell(1, c, h).font = Font(name="Arial", size=12, bold=True)
            for r in range(2, 12): ws.cell(r, c, r * c).font = Font(name="Calibri", size=10)
        path = self.tp("x/model.xlsx"); wb.save(path)
        st = self.extract(path)["xlsx"]
        self.assertEqual(st["body"], {"font": "Calibri", "size": 10})
        self.assertEqual(st["header"], {"font": "Arial", "size": 12})

    def test_write_marks_the_file_and_never_overwrites_a_hand_edit(self):
        folder = os.path.dirname(self.docx("bucket/a.docx"))
        self.assertIn("style.json saved", self.ok("style_extract", folder, "--write"))
        sj = os.path.join(folder, "style.json")
        data = json.loads(read_file(sj))
        self.assertEqual(data["made_by"], "style_extract"); self.assertEqual(data["from"], ["a.docx"])
        self.assertIn("style.json unchanged", self.ok("style_extract", folder, "--write"))
        data["docx"]["body"]["size"] = 11   # the user changes a value, marker still there
        self.put(sj, json.dumps(data))
        self.fails(self.run_tool("style_extract", folder, "--write"), "Kept", "--force")
        self.assertEqual(json.loads(read_file(sj))["docx"]["body"]["size"], 11)
        self.put(sj, '{"docx": {"body": {"font": "Times New Roman"}}}')   # written by hand: no marker
        self.fails(self.run_tool("style_extract", folder, "--write"), "Kept")
        self.assertIn("saved", self.ok("style_extract", folder, "--write", "--force"))
        self.assertEqual(json.loads(read_file(sj))["docx"]["body"]["font"], "Garamond")

    def test_no_samples_and_bad_arguments_give_one_line(self):
        empty = self.tp("none", "notes.md"); self.put(empty, "x")
        self.fails(self.run_tool("style_extract", os.path.dirname(empty)), "No .docx")
        self.fails(self.run_tool("style_extract", self.docx("q/a.docx"), "--write"), "--write needs one folder")
        junk = self.tp("j/junk.docx"); self.put(junk, "not a zip")
        self.fails(self.run_tool("style_extract", junk), "couldn't open")


@unittest.skipUnless(OFFICE, "python-docx, python-pptx and openpyxl needed")
class Apply(StyleRun):
    def style(self, **sections):
        p = self.tp("style.json"); self.put(p, json.dumps(sections)); return p

    def test_word_copy_gets_the_style_and_keeps_formatting_and_footnote_sizes(self):
        import docx
        from docx.shared import RGBColor
        src = self.docx("w/memo.docx", body_font="Arial", body_pt=11, title=("Memo", 20), heading=("Results", 14),
                        extra=[("Source: company filings", "Arial", 8)])
        d = docx.Document(src); r = d.paragraphs[2].runs[0]; r.bold = True; r.italic = True; r.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)
        d.save(src)
        before = read_file(src, mode="rb")
        sj = self.style(docx={"body": {"font": "Garamond", "size": 12}, "title": {"font": "Garamond", "size": 24},
                              "heading1": {"font": "Garamond", "size": 16}})
        out = self.ok("style_apply", src, "--style", sj)
        self.assertIn("kept body text at 8pt", out)
        self.assertEqual(read_file(src, mode="rb"), before)                    # original unchanged
        copy = self.tp("w/memo \u2014 styled.docx")
        d = docx.Document(copy)
        rows = [(p.text, p.runs[0].font.name, p.runs[0].font.size.pt) for p in d.paragraphs]
        self.assertEqual(rows[0][1:], ("Garamond", 24)); self.assertEqual(rows[1][1:], ("Garamond", 16))
        self.assertEqual(rows[2][1:], ("Garamond", 12)); self.assertEqual(rows[-1][1:], ("Garamond", 8))   # source line keeps 8pt
        r = d.paragraphs[2].runs[0]
        self.assertTrue(r.bold and r.italic); self.assertEqual(str(r.font.color.rgb), "1F3A5F")
        self.assertEqual(d.styles["Normal"].font.name, "Garamond"); self.assertEqual(d.styles["Heading 1"].font.size.pt, 16)
        self.ok("style_apply", src, "--style", sj)
        self.assertTrue(os.path.exists(self.tp("w/memo \u2014 styled (2).docx")))   # never overwrites an earlier copy

    def test_check_writes_nothing_and_json_lists_changes(self):
        src = self.docx("c/memo.docx", body_font="Arial")
        sj = self.style(docx={"body": {"font": "Garamond"}})
        out = self.ok("style_apply", src, "--style", sj, "--check")
        self.assertIn("would change", out); self.assertIn("Arial -> Garamond", out)
        r = json.loads(self.ok("style_apply", src, "--style", sj, "--check", "--json"))
        self.assertIsNone(r["out"])
        self.assertIn({"part": "body", "what": "font", "from": "Arial", "to": "Garamond", "count": 4, "unit": "runs"}, r["changes"])
        self.assertEqual(sorted(os.listdir(os.path.dirname(src))), ["memo.docx"])

    def test_open_file_missing_section_and_same_out_are_refused(self):
        src = self.docx("l/memo.docx")
        sj = self.style(pptx={"body": {"font": "Garamond"}})
        self.fails(self.run_tool("style_apply", src, "--style", sj), "no docx style")
        sj = self.style(docx={"body": {"font": "Garamond"}})
        self.fails(self.run_tool("style_apply", src, "--style", sj, "--out", src), "never changes the original")
        self.fails(self.run_tool("style_apply", src, "--style", sj, "--out", src.replace("memo", "MEMO")), "never changes the original")
        self.put(self.tp("l/taken.docx"), "mine")
        self.fails(self.run_tool("style_apply", src, "--style", sj, "--out", self.tp("l/taken.docx")), "already exists")
        self.assertEqual(self.text(self.tp("l/taken.docx")), "mine"); os.remove(self.tp("l/taken.docx"))
        self.put(self.tp("l/~$memo.docx"), "lock")
        self.fails(self.run_tool("style_apply", src, "--style", sj), "open in Office")
        self.assertEqual(sorted(os.listdir(os.path.dirname(src))), ["memo.docx", "~$memo.docx"])

    def test_deck_titles_and_body_change_but_colors_and_tables_dont(self):
        from pptx import Presentation
        from pptx.util import Pt, Inches
        from pptx.dml.color import RGBColor
        prs = Presentation(); s = prs.slides.add_slide(prs.slide_layouts[5])
        s.shapes.title.text_frame.text = "Market update"
        t = s.shapes.title.text_frame.paragraphs[0].runs[0]; t.font.size = Pt(44); t.font.name = "Arial"
        for top, text in ((2, "Revenue grew in every region this year."), (3, "Costs fell for the second year running.")):
            r = s.shapes.add_textbox(Inches(1), Inches(top), Inches(8), Inches(1)).text_frame.paragraphs[0].add_run()
            r.text, r.font.size, r.font.name = text, Pt(18), "Arial"
            r.font.color.rgb = RGBColor(0x3F, 0x53, 0x6A)
        tbl = s.shapes.add_table(2, 2, Inches(1), Inches(4.5), Inches(4), Inches(1)).table
        tbl.cell(0, 0).text = "12.5"; tr = tbl.cell(0, 0).text_frame.paragraphs[0].runs[0]; tr.font.size = Pt(11); tr.font.name = "Arial"
        src = self.tp("p/deck.pptx"); prs.save(src)
        sj = self.style(pptx={"title": {"font": "Garamond", "size": 36}, "body": {"font": "Garamond", "size": 16}})
        self.ok("style_apply", src, "--style", sj)
        s = Presentation(self.tp("p/deck \u2014 styled.pptx")).slides[0]
        t = s.shapes.title.text_frame.paragraphs[0].runs[0]
        self.assertEqual((t.font.name, t.font.size.pt), ("Garamond", 36))
        boxes = [sh for sh in s.shapes if sh.has_text_frame and not sh.is_placeholder]
        for b in boxes:
            r = b.text_frame.paragraphs[0].runs[0]
            self.assertEqual((r.font.name, r.font.size.pt, str(r.font.color.rgb)), ("Garamond", 16, "3F536A"))
        tr = next(sh for sh in s.shapes if sh.has_table).table.cell(0, 0).text_frame.paragraphs[0].runs[0]
        self.assertEqual((tr.font.name, tr.font.size.pt), ("Arial", 11))

    def test_workbook_fonts_change_and_colors_fills_formulas_and_note_sizes_stay(self):
        import openpyxl
        from openpyxl.styles import Font, PatternFill
        wb = openpyxl.Workbook(); ws = wb.active
        for r in range(1, 11): ws.cell(r, 1, r).font = Font(name="Calibri", size=10)
        ws["B1"] = 5; ws["B1"].font = Font(name="Calibri", size=10, color="FF0000FF")
        ws["B1"].fill = PatternFill("solid", fgColor="FFFFFF00")
        ws["B2"] = "=SUM(A1:A10)"; ws["B2"].font = Font(name="Calibri", size=10, color="FF008000")
        ws["C1"] = "note"; ws["C1"].font = Font(name="Calibri", size=8)
        src = self.tp("x/model.xlsx"); wb.save(src); before = read_file(src, mode="rb")
        sj = self.style(xlsx={"body": {"font": "Garamond", "size": 11}})
        self.assertNotIn("Saved", self.ok("style_apply", src, "--style", sj, "--check"))
        self.ok("style_apply", src, "--style", sj)
        self.assertEqual(read_file(src, mode="rb"), before)
        ws = openpyxl.load_workbook(self.tp("x/model \u2014 styled.xlsx")).active
        self.assertEqual((ws["A1"].font.name, ws["A1"].font.sz), ("Garamond", 11))
        self.assertEqual((ws["B1"].font.name, ws["B1"].font.color.rgb, ws["B1"].fill.fgColor.rgb), ("Garamond", "FF0000FF", "FFFFFF00"))
        self.assertEqual(ws["B2"].value, "=SUM(A1:A10)"); self.assertEqual(ws["B2"].font.color.rgb, "FF008000")
        self.assertEqual((ws["C1"].font.name, ws["C1"].font.sz), ("Garamond", 8))


@unittest.skipUnless(OFFICE, "python-docx, python-pptx and openpyxl needed")
class LearnHook(StyleRun):
    def setUp(self):
        super().setUp()
        self.cli("examples")
        self.bucket = os.path.join(self.home, "context", "writing")

    def learn_tasks(self):
        return [w["task"] for w in self.read_dir("workers") if w.get("playbook") == "learn-style"]

    def test_learn_writes_style_json_first_and_tells_the_worker(self):
        import shutil
        shutil.copy(self.docx("src/essay.docx"), os.path.join(self.bucket, "essay.docx"))
        out = self.cli("learn", "writing", "--force").stdout
        self.assertIn("writing: style.json saved (1 sample): docx body Garamond 12pt", out)
        data = json.loads(read_file(os.path.join(self.bucket, "style.json")))
        self.assertEqual(data["made_by"], "style_extract")
        self.assertIn("style.json there already holds", self.learn_tasks()[0])
        rows = {e["kind"]: e for e in self.cli_json("json")["examples"]}
        self.assertEqual(rows["writing"]["files"], 1)   # style.json isn't counted as a sample

    def test_folders_without_office_samples_are_skipped_silently(self):
        self.put(os.path.join(self.bucket, "essay.md"), "An essay.\n")
        out = self.cli("learn", "writing", "--force").stdout
        self.assertNotIn("style.json", out)
        self.assertFalse(os.path.exists(os.path.join(self.bucket, "style.json")))
        self.assertNotIn("style.json", self.learn_tasks()[0])

    def test_a_hand_edited_style_json_is_kept_and_learning_goes_on(self):
        import shutil
        shutil.copy(self.docx("src/essay.docx"), os.path.join(self.bucket, "essay.docx"))
        self.put(os.path.join(self.bucket, "style.json"), '{"docx": {"body": {"font": "Times New Roman"}}}')
        out = self.cli("learn", "writing", "--force").stdout
        self.assertIn("writing: Kept writing/style.json", out)
        self.assertIn("Times New Roman", read_file(os.path.join(self.bucket, "style.json")))
        self.assertEqual(len(self.learn_tasks()), 1)


if __name__ == "__main__":
    unittest.main()
