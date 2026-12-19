"""tools/xlsx_colors.py on small workbooks made here with openpyxl (never a real model): which cells turn green, blue or
black, what's left alone, that only the font color changes, and that a workbook openpyxl would damage is refused."""
import json, os, unittest
from helpers import read_file
from test_tools import ToolRun, has


@unittest.skipUnless(has("openpyxl"), "openpyxl not installed")
class XlsxColors(ToolRun):
    def make(self, name="model.xlsx", chart=False):
        import openpyxl
        from openpyxl.styles import Font, PatternFill
        from openpyxl.workbook.defined_name import DefinedName
        from openpyxl.worksheet.formula import ArrayFormula
        wb = openpyxl.Workbook()
        m = wb.active; m.title = "Model"
        inc, bob = wb.create_sheet("Income Statement"), wb.create_sheet("Bob's Sheet")
        inc["C5"] = 100; bob["A1"] = 3
        m["B2"], m["C2"], m["D2"], m["E2"] = "Year", 2022, 2023, 2024           # year header row: left alone
        m["C4"] = "='Income Statement'!C5"                                      # another tab -> green
        m["C5"] = "=SUM('Income Statement'!C3:C9)+C4"                           # another tab plus math -> green
        m["C6"] = "='Bob''s Sheet'!A1*2"                                        # apostrophe in the name -> green
        m["C7"] = 1200                                                          # typed number -> blue
        m["C8"] = "=1+2"                                                        # no references -> blue
        m["C9"] = "=C7*(1+C10)"                                                 # same tab -> black
        m["C10"] = 0.05; m["C10"].number_format = "0.0%"; m["C10"].font = Font(bold=True, size=14, name="Arial")
        m["C10"].fill = PatternFill("solid", fgColor="FFF2CC")
        m["C11"] = '="Revenue!"&C7'                                             # "!" inside a string -> same tab, black
        m["C12"] = "='Model'!C7"                                                # its own name -> black
        m["C13"] = "=Income_Total*2"                                            # name on another tab -> green
        m["C14"] = "=TaxRate*1"                                                 # name holding a constant -> blue
        m["C15"] = "=INDIRECT(\"C\"&7)"                                         # can't tell -> black, listed
        m["C16"] = "=SUM(Model:'Bob''s Sheet'!A1)"                              # 3D ref -> green
        m["C17"] = ArrayFormula("C17:C17", "=SUM(C7:C8*2)")                     # array formula, same tab -> black
        m["C18"] = 7; m["C18"].font = Font(color="FFFF0000")                    # red flag -> left alone
        m["C19"] = '="FF0000"'                                                  # text-only formula -> left alone
        m["C20"] = "Label"; m["C21"] = True
        m["C22"] = 500; m["C22"].font = Font(color="FF000000", italic=True)     # black typed number: disagreement
        wb.defined_names["Income_Total"] = DefinedName("Income_Total", attr_text="'Income Statement'!$C$5")
        wb.defined_names["TaxRate"] = DefinedName("TaxRate", attr_text="0.21")
        if chart:
            from openpyxl.chart import BarChart, Reference
            ch = BarChart(); ch.add_data(Reference(inc, min_col=3, min_row=5, max_row=5)); inc.add_chart(ch, "E2")
        path = self.tp(name); wb.save(path); return path

    def colors(self, path, sheet="Model"):
        import openpyxl
        ws = openpyxl.load_workbook(path)[sheet]
        def rgb(c):
            col = ws[c].font.color
            return col.rgb[-6:] if col is not None and col.type == "rgb" else None
        return rgb

    def test_colors_by_what_each_cell_is(self):
        path = self.make(); self.tool("xlsx_colors", path)
        c = self.colors(self.tp("model — formatted.xlsx"))
        for cell in ("C4", "C5", "C6", "C13", "C16"): self.assertEqual(c(cell), "008000", cell)
        for cell in ("C7", "C8", "C10", "C14", "C22"): self.assertEqual(c(cell), "0000FF", cell)
        for cell in ("C9", "C11", "C12", "C15", "C17"): self.assertIn(c(cell), (None, "000000"), cell)
        for cell in ("C2", "D2", "E2", "C19", "C20", "C21"): self.assertIsNone(c(cell), cell)   # year headers, text, booleans
        self.assertEqual(c("C18"), "FF0000")                                                   # red flag kept

    def test_only_the_color_changes_and_the_original_is_untouched(self):
        import openpyxl
        path = self.make(); before = read_file(path, mode="rb")
        self.tool("xlsx_colors", path)
        self.assertEqual(read_file(path, mode="rb"), before)
        ws = openpyxl.load_workbook(self.tp("model — formatted.xlsx"))["Model"]
        f = ws["C10"].font
        self.assertTrue(f.b); self.assertEqual(f.sz, 14); self.assertEqual(f.name, "Arial")
        self.assertEqual(ws["C10"].fill.fgColor.rgb[-6:], "FFF2CC"); self.assertEqual(ws["C10"].number_format, "0.0%")
        self.assertTrue(ws["C22"].font.i)
        self.assertEqual(ws["C5"].value, "=SUM('Income Statement'!C3:C9)+C4")

    def test_check_changes_nothing_and_lists_disagreements(self):
        path = self.make(); before = read_file(path, mode="rb")
        out = self.tool("xlsx_colors", path, "--check")
        self.assertIn("Model!C22 is black but is a typed number", out)
        self.assertIn("Model!C15: uses INDIRECT", out)
        self.assertEqual(read_file(path, mode="rb"), before)
        self.assertFalse(os.path.exists(self.tp("model — formatted.xlsx")))
        r = json.loads(self.tool("xlsx_colors", path, "--json"))
        model = next(s for s in r["sheets"] if s["sheet"] == "Model")
        self.assertEqual((model["green"], model["year_headers"]), (5, 3))
        self.assertEqual(r["kept"]["red"], 1)

    def test_chart_workbook_is_refused_without_force(self):
        path = self.make("charted.xlsx", chart=True)
        self.assertOneLineError(self.run_tool("xlsx_colors", path), "charts", "--force")
        self.assertFalse(os.path.exists(self.tp("charted — formatted.xlsx")))
        self.assertIn("Writing would lose: charts", self.tool("xlsx_colors", path, "--check"))
        self.tool("xlsx_colors", path, "--force")
        self.assertTrue(os.path.exists(self.tp("charted — formatted.xlsx")))

    def test_never_overwrites_an_earlier_copy_or_the_original(self):
        path = self.make()
        self.tool("xlsx_colors", path); self.tool("xlsx_colors", path)
        self.assertTrue(os.path.exists(self.tp("model — formatted (2).xlsx")))
        self.assertOneLineError(self.run_tool("xlsx_colors", path, "--out", path), "different file")
        self.assertOneLineError(self.run_tool("xlsx_colors", path, "--sheets", "Nope"), "No sheet named Nope")

    def test_out_never_replaces_a_file_or_the_original_in_other_case(self):
        path = self.make(); other = self.tp("other.xlsx"); self.put(other, "mine")
        self.assertOneLineError(self.run_tool("xlsx_colors", path, "--out", other), "already exists")
        self.assertEqual(read_file(other), "mine")
        before = read_file(path, mode="rb")
        self.assertOneLineError(self.run_tool("xlsx_colors", path, "--out", self.tp("MODEL.xlsx")), "different file")
        self.assertEqual(read_file(path, mode="rb"), before)

    def test_sparklines_and_newer_validation_are_refused_without_force(self):
        """2026-12-19 audit: openpyxl drops each sheet's extLst (sparklines, x14 formats and drop-downs) on save."""
        import zipfile, shutil
        path = self.make(); marked = self.tp("sparks.xlsx")
        with zipfile.ZipFile(path) as zin, zipfile.ZipFile(marked, "w") as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == "xl/worksheets/sheet1.xml":
                    data = data.replace(b"</worksheet>", b'<extLst><ext uri="{05C60535-1F16-4fd2-B633-F4F36F0B64E0}" '
                                        b'xmlns:x14="http://schemas.microsoft.com/office/spreadsheetml/2009/9/main">'
                                        b'<x14:sparklineGroups/></ext></extLst></worksheet>')
                zout.writestr(item, data)
        r = self.run_tool("xlsx_colors", marked)
        self.assertOneLineError(r, "sparklines")
        self.assertFalse(os.path.exists(self.tp("sparks — formatted.xlsx")))

    def test_sheets_option_limits_the_pass(self):
        path = self.make()
        r = json.loads(self.tool("xlsx_colors", path, "--json", "--sheets", "Income Statement"))
        self.assertEqual([s["sheet"] for s in r["sheets"]], ["Income Statement"])
        self.assertEqual(r["sheets"][0]["blue"], 1)

    def test_broken_files_give_one_line_errors(self):
        empty, junk = self.tp("empty.xlsx"), self.tp("junk.xlsx")
        self.put(empty, ""); self.put(junk, "not a zip")
        for f in (empty, junk):
            self.assertOneLineError(self.run_tool("xlsx_colors", f, "--check"), "couldn't open", os.path.basename(f))


if __name__ == "__main__":
    unittest.main()
