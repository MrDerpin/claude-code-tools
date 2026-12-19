"""The Recruiting plugin's pipeline script (plugins/recruiting/pipeline.py): reads sample Applications.md and
Networking/Outreach Log.md made in a temp folder and checks the JSON the Recruiting window reads."""
import datetime, importlib.util, json, os, subprocess, sys

from helpers import REPO, ConductorTest

SCRIPT = os.path.join(REPO, "plugins", "recruiting", "pipeline.py")
_spec = importlib.util.spec_from_file_location("recruiting_pipeline", SCRIPT)
pipeline = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(pipeline)

APPS_HEAD = "## Summer 2027\n| Firm | Program | Status | Expected open | Opened | Applied | Careers page | Notes |\n|---|---|---|---|---|---|---|---|\n"
OUT_HEAD = "## Contacts\n| Name | Firm | Role | Status | Last emailed | Replied |\n|---|---|---|---|---|---|\n"


class RecruitingPipeline(ConductorTest):
    def setUp(self):
        super().setUp()
        self.folder = os.path.join(self.tmp, "Recruiting")
        os.makedirs(self.folder)

    def apps(self, rows, head=APPS_HEAD, raw=None):
        p = os.path.join(self.folder, "Applications.md")
        if raw is not None:
            with open(p, "wb") as f: f.write(raw)
        else: self.put(p, head + "".join(r + "\n" for r in rows))

    def outreach(self, rows):
        self.put(os.path.join(self.folder, "Networking", "Outreach Log.md"), OUT_HEAD + "".join(r + "\n" for r in rows))

    def run_script(self):
        r = subprocess.run([sys.executable, "-I", SCRIPT, self.folder], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def card(self, data, firm):
        cards = [c for g in data["groups"] for c in g["rows"]] + [c for m in data["not_open"] for c in m["firms"]] + data["coop"]
        return next(c for c in cards if c["firm"] == firm)

    def placed(self, data):
        return sum(len(g["rows"]) for g in data["groups"]) + sum(len(m["firms"]) for m in data["not_open"])

    # 1. bad cells and encodings
    def test_an_impossible_date_is_skipped_not_fatal(self):
        self.apps(["| Example Capital | SA | Open | | | | | |"])
        self.outreach(["| Alex | Example Capital | VP | Reached out | Feb 30, 2026 | |",
                       "| Sam | Example Capital | VP | Reached out | Sep 31 | |"])
        data = self.run_script()
        self.assertTrue(data["ok"])
        self.assertFalse([a for a in data["attention"] if a["tag"] == "Follow up"])
        self.assertEqual(self.card(data, "Example Capital")["contacts"][0]["last_emailed"], "Feb 30, 2026")

    def test_a_latin1_file_is_read(self):
        self.apps(None, raw="## Summer\n| Firm | Status |\n|---|---|\n| Soci\u00e9t\u00e9 Exemple | Open |\n".encode("latin-1"))
        data = self.run_script()
        self.assertTrue(data["ok"])
        self.assertEqual(data["attention"][0]["title"], "Soci\u00e9t\u00e9 Exemple")

    def test_utf8_with_bom_and_crlf_lines(self):
        self.apps(None, raw="\ufeff## Summer\r\n| Firm | Status |\r\n|---|---|\r\n| Example Capital | Offer |\r\n".encode("utf-8"))
        data = self.run_script()
        self.assertEqual(self.card(data, "Example Capital")["status"], "Offer")
        self.assertEqual(data["summer_count"], 1)

    # 2. escaped pipes
    def test_escaped_pipes_stay_in_their_cell(self):
        self.apps(["| Example Capital | SA | Open | | | | [Careers](https://example.com/jobs) | a \\| b |"])
        c = self.card(self.run_script(), "Example Capital")
        self.assertEqual(c["notes"], "a | b")
        self.assertEqual(c["links"], [{"label": "Careers", "url": "https://example.com/jobs"}])

    # 3. URLs with parentheses
    def test_urls_keep_balanced_parentheses(self):
        self.assertEqual(pipeline.link("[Wiki](https://en.wikipedia.org/wiki/Carlyle_(company))")["url"],
                         "https://en.wikipedia.org/wiki/Carlyle_(company)")
        bare = pipeline.link("see https://en.wikipedia.org/wiki/Carlyle_(company).", bare="Careers page")
        self.assertEqual(bare, {"label": "Careers page", "url": "https://en.wikipedia.org/wiki/Carlyle_(company)"})
        self.assertEqual(pipeline.link("(https://example.com/a)")["url"], "https://example.com/a")
        self.assertIsNone(pipeline.link("no link here"))

    # 4. contacts by full firm name
    def test_contacts_match_the_full_firm_name(self):
        self.apps(["| The Carlyle Group | SA | Open | | | | | |", "| Bank of America | SA | Open | | | | | |",
                   "| Goldman Sachs | SA | Open | | | | | |"])
        self.outreach(["| A | The Blackstone Group | VP | Reached out | | |", "| B | Bank of Montreal | VP | Reached out | | |",
                       "| C | Carlyle | VP | Reached out | | |", "| D | Bank of America Merrill Lynch | VP | Reached out | | |",
                       "| E | Goldman Sachs & Co. | VP | Reached out | | |", "| F | Goldman Sachs Group, Inc. | VP | Reached out | | |"])
        data = self.run_script()
        names = lambda firm: [p["name"] for p in self.card(data, firm)["contacts"]]
        self.assertEqual(names("The Carlyle Group"), ["C"])
        self.assertEqual(names("Bank of America"), ["D"])
        self.assertEqual(names("Goldman Sachs"), ["E", "F"])

    def test_firm_key(self):
        self.assertEqual(pipeline.firm_key("The Carlyle Group"), "carlyle")
        self.assertEqual(pipeline.firm_key("J.P. Morgan (NYC)"), "jp morgan")
        self.assertEqual(pipeline.firm_key("Group"), "group")
        self.assertFalse(pipeline.same_firm("Example", ""))

    # 5. status case and empty status
    def test_status_ignores_case_and_every_row_lands_somewhere(self):
        self.apps(["| A | SA | not open | | | | | |", "| B | SA |  | | | | | |", "| C | SA | APPLIED | | | | | |",
                   "| D | SA | open | | | | | |", "| E | SA | Phone screen | | | | | |"])
        data = self.run_script()
        self.assertEqual(data["summer_count"], 5)
        self.assertEqual(self.placed(data), 5)
        self.assertEqual(self.card(data, "A")["status"], "Not open")
        self.assertEqual(self.card(data, "B")["status"], "Not open")
        self.assertEqual(self.card(data, "C")["status"], "Applied")
        self.assertIn(["Open, not applied", 1], data["stats"])
        self.assertEqual(data["groups"][-1]["name"], "Other")
        self.assertEqual(data["groups"][-1]["rows"][0]["status"], "Phone screen")

    def test_no_other_group_when_every_status_is_known(self):
        self.apps(["| A | SA | Offer | | | | | |"])
        self.assertEqual([g["name"] for g in self.run_script()["groups"]],
                         ["Open", "Interviewing", "Offer", "Applied", "Rejected"])

    # 6. every summer table
    def test_every_summer_table_is_read(self):
        self.apps([], head=APPS_HEAD + "| A | SA | Open | | | | | |\n\n## Summer 2027: funds\n| Firm | Status |\n|---|---|\n| B | Applied |\n"
                  "\n## Co-op\n| Firm | Status |\n|---|---|\n| C | Applied |\n")
        data = self.run_script()
        self.assertEqual(data["summer_count"], 2)
        self.assertEqual(data["summer_label"], "Summer 2027 / Summer 2027: funds")
        self.assertEqual([c["firm"] for c in data["coop"]], ["C"])

    # 7. date formats
    def test_date_formats(self):
        today = datetime.date(2026, 12, 18)
        want = datetime.date(2026, 9, 1)
        for s in ["Sep 1, 2026", "Sept 1, 2026", "Sep 1 2026", "September 1, 2026", "9/1/2026", "9/1/26", "2026-09-01",
                  "sent Sep 1st, 2026", "Sep 1"]:
            self.assertEqual(pipeline.parse_date(s, today), want, s)
        self.assertEqual(pipeline.parse_date("Dec 20", today), datetime.date(2025, 12, 20))   # not ahead of today
        for s in ["", "Feb 30, 2026", "Sep 31", "13/1/2026", "2026-02-30", "soon"]:
            self.assertIsNone(pipeline.parse_date(s, today), s)

    def test_follow_ups_are_flagged_for_every_format(self):
        old = datetime.date.today() - datetime.timedelta(days=30)
        self.apps(["| Example Capital | SA | Open | | | | | |"])
        self.outreach([f"| A | Example Capital | VP | Reached out | {old.strftime('%B')} {old.day} {old.year} | |",
                       f"| B | Example Capital | VP | reached out | {old.month}/{old.day}/{old.year} | |",
                       f"| C | Example Capital | VP | Reached out | {old.isoformat()} | |",
                       f"| D | Example Capital | VP | Reached out | {old.isoformat()} | yes |"])
        names = [a["title"] for a in self.run_script()["attention"] if a["tag"] == "Follow up"]
        self.assertEqual(sorted(names), ["A", "B", "C"])

    # 8. new users
    def test_missing_files_give_an_empty_pipeline_with_a_hint(self):
        data = self.run_script()
        self.assertTrue(data["ok"])
        self.assertEqual((data["summer_count"], data["attention"], data["coop"]), (0, [], []))
        self.assertEqual(len(data["groups"]), 5)
        self.assertIn("Applications.md", data["hint"])
        self.assertIn("Outreach Log.md", data["hint"])

    def test_only_the_missing_file_is_named(self):
        self.apps(["| Example Capital | SA | Open | | | | | |"])
        data = self.run_script()
        self.assertNotIn("Applications.md", data["hint"])
        self.assertIn("Outreach Log.md", data["hint"])
        self.outreach([])
        self.assertEqual(self.run_script()["hint"], "")

    def test_starter_templates_parse_into_a_pipeline(self):
        tpl = os.path.join(REPO, "plugins", "recruiting")
        self.put(os.path.join(self.folder, "Applications.md"), self.text(os.path.join(tpl, "applications-template.md")))
        self.put(os.path.join(self.folder, "Networking", "Outreach Log.md"), self.text(os.path.join(tpl, "outreach-log-template.md")))
        data = self.run_script()
        self.assertEqual(data["hint"], "")
        self.assertEqual(data["summer_count"], 2)
        self.assertEqual(self.placed(data), 2)
        self.assertEqual([m["month"] for m in data["not_open"]], ["Jan"])
        self.assertEqual(data["coop_label"], "Co-op")
        self.assertEqual([p["name"] for p in self.card(data, "Example Capital")["contacts"]], ["Alex Example"])

    def test_window_data_through_the_cli(self):
        self.write_config(recruiting_folder=self.folder, recruiting_track="Investment banking")
        data = self.cli_json("plugins", "--data", "recruiting")
        self.assertTrue(data["ok"])
        self.assertEqual(data["track"], "Investment banking")
        self.assertIn("hint", data)

    # 9. generic docstring
    def test_docstring_is_generic(self):
        doc = pipeline.__doc__
        for personal in ("Morning Brief", "Recruiting.app", "viewer.html"):
            self.assertNotIn(personal, doc)
