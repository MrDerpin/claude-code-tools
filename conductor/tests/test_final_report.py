"""The cheap final-report summarizer (core/outcome.py, 2026-12-18): after a work turn of Bob's, `conductor _final_report`
turns his reply into one "Final report. Done: … Open: … Needs the user: …" line with one headless Haiku call, and writes
it as his status line and the turn's outcome. The stand-in claude answers with FAKE_CLAUDE_OUTPUT."""
import json, os, time
from helpers import ConductorTest

LINE = "Final report. Done: memo proofread, 12 typos fixed. Open: none. Needs the user: none."
REPLY = "I proofread the memo and fixed 12 typos; the tracked changes are in memo.docx. Nothing else is open."


class Summarizer(ConductorTest):
    def setUp(self):
        super().setUp()
        self.start_session("s-main", role="main")

    def answer(self, result=LINE, **extra):
        self.env["FAKE_CLAUDE_OUTPUT"] = json.dumps({"type": "result", "is_error": False, "result": result, **extra})

    def work_turn(self, reply=REPLY):
        self.hook("UserPromptSubmit", "s-main", prompt="Proofread memo.docx")
        self.hook("PreToolUse", "s-main", tool_name="Bash", tool_input={"command": "python3 proof.py"})
        out, _ = self.hook("Stop", "s-main", last_assistant_message=reply)
        self.assertIsNone(out)

    def job(self):
        jobs = self.read_dir("final_reports")
        return jobs[0] if jobs else None

    def finished(self):
        return self.wait_for(lambda: (self.job() or {}).get("status") in ("done", "failed"))

    def outcome(self):
        return self.read("outcomes", self.read_dir("tasks")[-1]["id"])

    def test_the_line_becomes_the_status_line_and_the_outcome(self):
        self.answer()
        self.work_turn()
        self.assertTrue(self.finished())
        self.assertEqual(self.job()["status"], "done")
        self.assertEqual(self.read("say", "s-main")["say"], LINE)
        o = self.outcome()
        self.assertEqual(o["text"], LINE)
        self.assertIn("12 typos", o["reply"])   # Bob's full reply is kept next to it
        feed = self.text(self.path("activity.jsonl"))
        self.assertIn('"kind": "say"', feed)

    def test_the_call_has_no_tools_hooks_or_saved_session_and_is_no_session_or_worker(self):
        self.answer()
        self.work_turn()
        self.finished()
        calls = self.calls()
        self.assertEqual(len(calls), 1)
        argv = calls[0]["argv"]
        for flag in ("-p", "--no-session-persistence", "--strict-mcp-config", "--disable-slash-commands"):
            self.assertIn(flag, argv)
        self.assertEqual(argv[argv.index("--tools") + 1], "")
        self.assertEqual(argv[argv.index("--setting-sources") + 1], "project")
        self.assertEqual(argv[argv.index("--model") + 1], "claude-haiku-5-5")
        self.assertEqual(argv[argv.index("--output-format") + 1], "json")
        self.assertEqual(os.listdir(calls[0]["cwd"]) if os.path.isdir(calls[0]["cwd"]) else [], [])
        self.assertNotEqual(os.path.realpath(calls[0]["cwd"]), os.path.realpath(self.tmp))
        self.assertEqual(calls[0]["env"], {"CONDUCTOR_QUIET": "1"})   # no role, worker id or home passed on
        self.assertIn("Proofread memo.docx", calls[0]["stdin"])
        self.assertIn("12 typos", calls[0]["stdin"])
        self.assertEqual([s["id"] for s in self.read_dir("sessions")], ["s-main"])
        self.assertEqual(self.read_dir("workers"), [])

    def test_a_failed_call_leaves_the_rough_outcome(self):
        self.answer(result="", is_error=True)
        self.work_turn()
        self.assertTrue(self.finished())
        self.assertEqual(self.job()["status"], "failed")
        self.assertEqual(self.outcome()["text"], REPLY)
        self.assertIsNone(self.read("say", "s-main"))

    def test_an_answer_that_isnt_a_report_is_dropped(self):
        self.answer(result="Sure! Here is a summary of what happened in the session.")
        self.work_turn()
        self.finished()
        self.assertEqual(self.job()["status"], "failed")
        self.assertEqual(self.outcome()["text"], REPLY)

    def test_a_long_answer_is_cut_to_one_line_under_240(self):
        self.answer(result="Final report. Done: " + "fixed a typo, " * 40 + "\nsecond line")
        self.work_turn()
        self.finished()
        say = self.read("say", "s-main")["say"]
        self.assertLessEqual(len(say), 240)
        self.assertNotIn("second line", say)
        self.assertTrue(say.startswith("Final report. Done:"))

    def test_a_newer_say_and_a_newer_outcome_are_not_overwritten(self):
        self.answer()
        self.hook("UserPromptSubmit", "s-main", prompt="Proofread memo.docx")
        self.hook("PreToolUse", "s-main", tool_name="Bash", tool_input={"command": "ls"})
        self.env["FAKE_CLAUDE_SLEEP"] = "1.5"
        self.hook("Stop", "s-main", last_assistant_message=REPLY)
        tid = self.read_dir("tasks")[-1]["id"]
        self.cli("say", "Looking at the next file", env=self.as_session("s-main"))
        self.write("outcomes", tid, {"text": "a later turn's answer", "t": time.time() + 1, "by": "Bob"})
        self.assertTrue(self.finished())
        self.assertEqual(self.read("say", "s-main")["say"], "Looking at the next file")
        self.assertEqual(self.read("outcomes", tid)["text"], "a later turn's answer")

    def test_a_running_summary_is_not_started_twice(self):
        self.answer()
        self.env["FAKE_CLAUDE_SLEEP"] = "1"
        self.work_turn()
        s = self.read("sessions", "s-main")
        s.pop("report_turn")   # as if the session file lost the once-per-turn mark
        self.write("sessions", "s-main", s)
        self.hook("Stop", "s-main", last_assistant_message=REPLY)
        self.finished()
        self.assertEqual(len(self.read_dir("final_reports")), 1)
        self.assertEqual(len(self.calls()), 1)

    def test_the_command_ignores_a_missing_or_finished_job(self):
        self.answer()
        self.cli("_final_report", "s-main", "123")   # no job file
        self.write("final_reports", "s-main-456", {"sid": "s-main", "status": "done", "reply": REPLY, "tasks": []})
        self.cli("_final_report", "s-main", "456")
        self.assertEqual(self.calls(), [])


class StartNotes(ConductorTest):
    """2026-12-18: a Worker's "Starting: …" note stays on the dashboard; only its end note (and questions) reach Bob."""
    def setUp(self):
        super().setUp()
        self.start_session("s-main", role="main")
        self.make_worker("w4", parent="s-main", parent_name="Bob", session_id="s-w4")

    def test_start_note_shows_on_the_dashboard_only(self):
        self.cli("progress", "w4", "Starting: proofread memo.md")
        self.assertEqual(self.read("workers", "w4")["progress"], "Starting: proofread memo.md")
        self.assertIn("Starting: proofread memo.md", self.text(self.path("activity.jsonl")))
        self.assertFalse(os.path.exists(self.path("notes", "bob.json")))

    def test_end_note_still_reaches_the_parent(self):
        self.cli("progress", "w4", "Starting: proofread memo.md")
        self.cli("done", "w4", "Fixed 12 typos")
        notes = self.jload(self.path("notes", "bob.json"))
        self.assertEqual(len(notes), 1)
        self.assertIn("[Worker end] w4", notes[0]["text"])
