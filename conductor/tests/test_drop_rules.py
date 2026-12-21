"""No-model routing for dashboard drops (2026-12-18): a drop that clearly asks for one small check goes straight to a
suggestions-only Worker (no files in scope, Edit/Write off, parent None); everything else goes to Bob as before."""
import json, os
from helpers import ConductorTest


class DropRules(ConductorTest):
    def setUp(self):
        super().setUp()
        self.env["FAKE_CLAUDE_SLEEP"] = "20"   # Workers stay "running" for the cap tests; tearDown stops them
        self.docx = os.path.join(self.tmp, "memo.docx"); self.put(self.docx, "x")
        self.pptx = os.path.join(self.tmp, "deck.pptx"); self.put(self.pptx, "x")
        self.xlsx = os.path.join(self.tmp, "model.xlsx"); self.put(self.xlsx, "x")

    def drop(self, *args, env=None):
        return self.cli("drop", *args, env=env)

    def worker_call(self):
        return next((c for c in self.calls("claude") if "-p" in c["argv"]), None)

    def assert_went_to_bob(self, tid="t1"):
        t = self.read("inbox", tid)
        self.assertIn(t["to"], ("main", "s-main"))
        self.assertEqual(self.read_dir("workers"), [])
        self.assertIsNone(self.worker_call())

    def test_proofread_docx_goes_to_a_suggestions_only_worker(self):
        self.start_session("s-main", role="main", pid=os.getpid())   # Bob open and idle: he must not be typed into
        r = self.drop("--note", "Can you proofread this?", self.docx)
        w = self.read("workers", "w1")
        self.assertEqual((w["playbook"], w["parent"], w["parent_name"], w["files"], w["task_id"]),
                         ("proofread", None, "Inbox", [], "t1"))
        self.assertTrue(w["suggest_only"])
        self.assertIn("haiku", w["model"])
        argv = self.wait_for(self.worker_call)["argv"]
        self.assertEqual(argv[argv.index("--disallowedTools") + 1], "Edit,Write,MultiEdit,NotebookEdit")
        prompt = argv[argv.index("-p") + 2]   # -p, then -- (end of options), then the message
        self.assertIn("Suggestions only: don't edit, create or move any file except your report.", prompt)
        self.assertIn("concise, brief suggestions", prompt)
        self.assertNotIn("Files in scope", prompt)
        self.assertIn(self.docx, prompt)   # it's told which file to read
        self.assertEqual(self.calls("osascript"), [])   # Bob not typed into, no window opened
        self.assertFalse(os.path.exists(self.path("run", "main.sh")))
        t = self.read("inbox", "t1")
        self.assertEqual((t["to"], t["delivered"], t["route"]["playbook"], t["route"]["worker"]), ("worker", True, "proofread", "w1"))
        self.assertIn("Sent to the Proofreader (suggestions only). Its edit tools are off and your file is backed up", r.stdout)

    def test_history_records_the_routed_drop(self):
        self.drop("--note", "proofread", self.docx)
        events = [json.loads(l) for l in self.text(self.path("task_events.jsonl")).splitlines()]
        self.assertTrue(any(e["task"] == "t1" and "suggestions only" in e["text"] and "drop rule" in e["text"] for e in events))
        row = next(r for r in self.cli_json("history", "--json")["rows"] if r["id"] == "t1")
        self.assertEqual((row["owner"], row["kind"]), ("Proofreader", "drop"))
        self.assertFalse(row["in_progress"] and not row["workers"])
        self.assertEqual([w["id"] for w in row["workers"]], ["w1"])

    def test_deck_and_model_rules(self):
        self.drop("--note", "look over the slides", self.pptx)
        self.drop("--note", "check the colors", self.xlsx)
        ws = {w["id"]: w for w in self.read_dir("workers")}
        self.assertEqual((ws["w1"]["playbook"], ws["w2"]["playbook"]), ("deck-polish", "model-formatting"))
        self.assertIn("sonnet", ws["w1"]["model"])
        self.assertIn("haiku", ws["w2"]["model"])   # the Model Formatter runs xlsx_colors.py and reports (2026-12-18)

    def test_model_never_above_sonnet(self):
        self.write_config(drop_rules=[{"name": "proofread", "model": "opus"}])
        self.drop("--note", "proofread", self.docx)
        self.assertIn("sonnet", self.read("workers", "w1")["model"])

    def test_ambiguous_or_change_requests_go_to_bob(self):
        for i, note in enumerate(["what do you think of this?", "proofread it and fix the typos",
                                  "polish this", "proofread then summarize"], 1):
            self.drop("--note", note, self.docx)
            self.assert_went_to_bob(f"t{i}")

    def test_typed_task_goes_to_bob(self):
        self.drop("--note", "proofread my essay")
        self.assert_went_to_bob()

    def test_mixed_file_types_go_to_bob(self):
        self.drop("--note", "proofread these", self.docx, self.xlsx)
        self.assert_went_to_bob()

    def test_rules_disabled_goes_to_bob(self):
        self.write_config(drop_rules_enabled=False)
        self.drop("--note", "proofread", self.docx)
        self.assert_went_to_bob()

    def test_rule_turned_off_in_config_goes_to_bob(self):
        self.write_config(drop_rules=[{"name": "proofread", "off": True}])
        self.drop("--note", "proofread", self.docx)
        self.assert_went_to_bob()

    def test_full_cap_goes_to_bob(self):
        self.write_config(max_workers=1)
        self.cli("spawn", "proofread", "another job")
        self.drop("--note", "proofread", self.docx)
        self.assertEqual(len(self.read_dir("workers")), 1)
        self.assertIn(self.read("inbox", "t1")["to"], ("main", "s-main"))

    def test_to_bob_forces_bob(self):
        self.drop("--note", "proofread", "--to-bob", self.docx)
        self.assert_went_to_bob()

    def test_summarize_only_when_the_reading_plugin_is_added(self):
        pdf = os.path.join(self.tmp, "paper.pdf"); self.put(pdf, "x")
        self.write_config(plugins_added=["writing"])
        self.drop("--note", "summarize this", pdf)
        self.assert_went_to_bob()
        self.cli("plugins", "add", "reading")
        self.drop("--note", "summarize this", pdf)
        w = self.read("workers", "w1")
        self.assertEqual(w["playbook"], "reading-summarizer")
        prompt = self.text(self.path("run", "w1.prompt.md"))
        self.assertIn("Put the summary in your report", prompt)
        self.assertNotIn("no rewrites", prompt)

    def test_spawn_suggest_only_flag(self):
        f = os.path.join(self.tmp, "a.md"); self.put(f, "x")
        self.cli("spawn", "proofread", "check it", "--files", f, "--suggest-only")
        w = self.read("workers", "w1")
        self.assertEqual((w["files"], w["suggest_only"]), ([], True))
        argv = self.wait_for(self.worker_call)["argv"]
        self.assertIn("Edit,Write,MultiEdit,NotebookEdit", argv)
