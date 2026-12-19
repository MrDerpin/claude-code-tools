"""tools/xlsx_map.py (2026-12-19): a model's layout for Learn and the Model Builder (period header, label column, which
rows are typed, empty or formulas) without a model reading every cell. Workbooks are made here, never a real model."""
import json, unittest
from test_tools import ToolRun, has


@unittest.skipUnless(has("openpyxl"), "openpyxl not installed")
class XlsxMap(ToolRun):
    def make(self):
        import openpyxl
        wb = openpyxl.Workbook(); m = wb.active; m.title = "IS"
        m["B1"] = "Company (Ticker)"; m["B7"] = "Period"
        for i, q in enumerate(["1Q25", "2Q25", "3Q25", "4Q25E"]): m.cell(7, 3 + i, q)
        m["H7"], m["I7"] = 2025, "2026E"
        m["B9"] = "INCOME STATEMENT"
        m["B11"], m["C11"], m["D11"] = "Revenue", 100, 110
        m["H11"] = "=SUM(C11:F11)"
        m["B12"] = "Gross margin"
        for c in "CDEF": m[f"{c}12"] = f"={c}11*0.4"
        m["H12"] = "=SUM(C12:F12)"; m["I12"] = "=H12"
        h = wb.create_sheet("Helper"); h["A1"] = 1; h.sheet_state = "hidden"
        path = self.tp("model.xlsx"); wb.save(path); return path

    def test_finds_periods_labels_and_where_inputs_go(self):
        r = self.run_tool("xlsx_map", self.make())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("1 hidden: Helper", r.stdout)
        self.assertIn("labels in column B, periods in row 7: C:F quarters 1Q25–4Q25E (4); H:I years 2025–2026E (2); estimates from F (4Q25E)", r.stdout)
        self.assertIn("r11 Revenue: typed C:D · empty E:F, I · formula H", r.stdout)
        self.assertIn("r9 INCOME STATEMENT: empty", r.stdout)
        self.assertNotIn("Gross margin", r.stdout); self.assertIn("+ 1 rows of formulas only", r.stdout)
        self.assertIn("r12 Gross margin: formula C:F, H:I", self.run_tool("xlsx_map", self.make(), "--all").stdout)

    def test_json_and_sheet_choice(self):
        d = json.loads(self.run_tool("xlsx_map", self.make(), "--sheets", "Helper,IS", "--json").stdout)
        self.assertEqual(set(d["sheets"]), {"Helper", "IS"})
        self.assertEqual(d["sheets"]["IS"]["header_row"], 7)
        self.assertOneLineError(self.run_tool("xlsx_map", self.make(), "--sheets", "Nope"), "No tab named Nope")
