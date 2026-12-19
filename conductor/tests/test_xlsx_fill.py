"""tools/xlsx_fill.py (2026-12-19): the Model Builder's hands. Fills given cells of a copy of the user's model with a
source each, never a formula. A plain workbook goes the quick way (openpyxl, sources as cell comments); one with
charts, pictures or pivot tables goes the careful way (only the filled cells change inside the file, every other part
stays byte for byte). Workbooks are made here with openpyxl, never a real model."""
import json, os, unittest, zipfile
from helpers import read_file
from test_tools import ToolRun, has


@unittest.skipUnless(has("openpyxl") and has("lxml"), "openpyxl and lxml not installed")
class XlsxFill(ToolRun):
    def make(self, name="template.xlsx", chart=False):
        import openpyxl
        wb = openpyxl.Workbook()
        m = wb.active; m.title = "Model"
        m["A4"], m["B4"], m["C4"] = "", "FY2024", "FY2025"
        m["A5"], m["A6"], m["A7"] = "Revenue", "COGS", "Gross profit"
        m["B7"], m["C7"] = "=B5-B6", "=C5-C6"
        m["A9"], m["B9"] = "Tax rate", 0.21
        notes = wb.create_sheet("Read Me"); notes["A1"] = "Inputs in blue."
        if chart:
            from openpyxl.chart import BarChart, Reference
            ch = BarChart(); ch.add_data(Reference(m, min_col=2, min_row=7, max_col=3, max_row=7)); m.add_chart(ch, "E2")
        path = self.tp(name); wb.save(path); return path

    def fills(self, rows, name="fills.json"):
        path = self.tp(name); self.put(path, json.dumps(rows)); return path

    FILLS = [{"cell": "Model!B5", "value": 1000, "source": "10-K FY2024, p. 45"},
             {"cell": "Model!B6", "value": 400.5, "source": "10-K FY2024, p. 45"},
             {"cell": "Model!C5", "value": 1100, "source": "10-K FY2025, p. 41"},
             {"cell": "'Read Me'!B3", "value": "Filled from filings", "source": "the Model Builder"},
             {"cell": "Model!B20", "value": 7, "source": "a row that had nothing in it"}]

    def cells(self, path, sheet="Model"):
        import openpyxl
        return openpyxl.load_workbook(path)[sheet]

    def check_filled(self, out):
        ws = self.cells(out)
        self.assertEqual((ws["B5"].value, ws["B6"].value, ws["C5"].value, ws["B20"].value), (1000, 400.5, 1100, 7))
        self.assertEqual((ws["B7"].value, ws["C7"].value, ws["B9"].value), ("=B5-B6", "=C5-C6", 0.21))   # formulas kept
        self.assertEqual(self.cells(out, "Read Me")["B3"].value, "Filled from filings")
        md = read_file(os.path.splitext(out)[0] + " — sources.md")
        self.assertIn("| Model!B5 | 1000 | 10-K FY2024, p. 45 |", md)
        self.assertEqual(md.count("\n| "), 1 + len(self.FILLS))   # header + one row per cell

    def test_plain_workbook_goes_the_quick_way_with_comments(self):
        path = self.make(); before = read_file(path, mode="rb")
        out = self.tool("xlsx_fill", path, "--fills", self.fills(self.FILLS))
        self.assertIn("quick way", out)
        dst = self.tp("template — filled.xlsx")
        self.check_filled(dst)
        self.assertIn("10-K FY2024, p. 45", self.cells(dst)["B5"].comment.text)
        self.assertEqual(read_file(path, mode="rb"), before)   # the template never changes

    def test_workbook_with_a_chart_goes_the_careful_way_and_keeps_it_exactly(self):
        path = self.make(chart=True)
        r = json.loads(self.tool("xlsx_fill", path, "--fills", self.fills(self.FILLS), "--json"))
        self.assertEqual(r["way"], "careful")
        dst = self.tp("template — filled.xlsx"); self.assertEqual(r["out"], dst)
        self.check_filled(dst)
        with zipfile.ZipFile(path) as a, zipfile.ZipFile(dst) as b:
            self.assertEqual(a.namelist(), b.namelist())
            changed = [n for n in a.namelist() if a.read(n) != b.read(n)]
            self.assertTrue(any(n.startswith("xl/charts/") for n in a.namelist()))
            self.assertEqual(sorted(changed), ["xl/workbook.xml", "xl/worksheets/sheet1.xml", "xl/worksheets/sheet2.xml"])
            self.assertIn(b'fullCalcOnLoad="1"', b.read("xl/workbook.xml"))   # Excel recalculates on open
        self.assertIsNone(self.cells(dst)["B5"].comment)   # no comments this way: the sources list has them

    def test_xlsm_always_goes_the_careful_way(self):
        import shutil
        path = self.make(); xlsm = self.tp("macro.xlsm"); shutil.copy(path, xlsm)
        r = json.loads(self.tool("xlsx_fill", xlsm, "--fills", self.fills(self.FILLS[:1]), "--json"))
        self.assertEqual((r["way"], os.path.splitext(r["out"])[1]), ("careful", ".xlsm"))

    def test_formula_cells_merged_cells_and_bad_refs_are_refused(self):
        import openpyxl
        path = self.make()
        wb = openpyxl.load_workbook(path); wb["Model"].merge_cells("D10:E10"); wb.save(path)
        for bad, why in (({"cell": "Model!B7", "value": 1, "source": "x"}, "formula"),
                         ({"cell": "Nope!B5", "value": 1, "source": "x"}, "No sheet"),
                         ({"cell": "Model!5B", "value": 1, "source": "x"}, "cell"),
                         ({"cell": "Model!E10", "value": 1, "source": "x"}, "merged"),
                         ({"cell": "Model!B5", "value": 1}, "source"),
                         ({"cell": "Model!B5", "value": [1], "source": "x"}, "number or text"),
                         ({"cell": "Model!A12", "value": "=B5*2", "source": "x"}, "would be a formula")):
            with self.subTest(why=why):
                self.assertOneLineError(self.run_tool("xlsx_fill", path, "--fills", self.fills([bad])), why)
        self.assertOneLineError(self.run_tool("xlsx_fill", path, "--fills", self.fills([self.FILLS[0], self.FILLS[0]])), "twice")
        self.assertFalse(os.path.exists(self.tp("template — filled.xlsx")))

    def test_a_number_into_a_date_cell_is_kept(self):
        import datetime, openpyxl
        path = self.make()
        wb = openpyxl.load_workbook(path); wb["Model"]["F1"] = datetime.date(2025, 12, 31); wb["Model"]["F1"].number_format = "yyyy-mm-dd"; wb.save(path)
        r = self.run_tool("xlsx_fill", path, "--fills", self.fills([{"cell": "Model!F1", "value": 46022, "source": "period end"}]))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.cells(self.tp("template — filled.xlsx"))["F1"].value.date(), datetime.date(2025, 12, 31))

    def test_replaced_values_are_reported_and_out_never_replaces_a_file(self):
        path = self.make()
        out = self.tool("xlsx_fill", path, "--fills", self.fills([{"cell": "Model!B9", "value": 0.25, "source": "10-K note 12"}]))
        self.assertIn("Model!B9: 0.21 -> 0.25", out)
        self.put(self.tp("mine.xlsx"), "mine")
        self.assertOneLineError(self.run_tool("xlsx_fill", path, "--fills", self.fills(self.FILLS[:1]), "--out", self.tp("mine.xlsx")),
                                "already exists")
        self.assertEqual(read_file(self.tp("mine.xlsx")), "mine")
        self.tool("xlsx_fill", path, "--fills", self.fills(self.FILLS[:1]))
        self.assertTrue(os.path.exists(self.tp("template — filled (2).xlsx")))


if __name__ == "__main__":
    unittest.main()
