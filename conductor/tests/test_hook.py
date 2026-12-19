"""The session hook: session records, the lock ladder, and notices handed to the main agent (Bob) or Steve."""
import json, os, time
from helpers import ConductorTest, dead_pid


class HookBasics(ConductorTest):
    def test_bad_input_never_breaks_a_session(self):
        for raw in ("", "not json", "{}", json.dumps({"hook_event_name": "PreToolUse"})):
            import subprocess, sys
            from helpers import HOOK
            r = subprocess.run([sys.executable, "-I", HOOK], input=raw, capture_output=True, text=True, env=self.env)
            self.assertEqual(r.returncode, 0)
            self.assertEqual(r.stdout.strip(), "")

    def test_session_start_records_role_rank_and_name(self):
        s = self.start_session("s-main", role="main")
        self.assertEqual((s["role"], s["rank"], s["status"]), ("main", 0, "idle"))
        self.assertEqual(s["name"], "Bob")   # the main agent's default name
        self.assertEqual(s["pid"], os.getpid())
        solo = self.start_session("s-solo")
        self.assertEqual((solo["role"], solo["rank"], solo["name"]), ("solo", 1, "session"))
        dev = self.start_session("s-dev", role="dev")
        self.assertEqual((dev["role"], dev["rank"], dev["name"]), ("dev", 0, "Steve"))

    def test_main_name_comes_from_config(self):
        self.write_config(main_name="Ada")
        self.assertEqual(self.start_session("s-a", role="main")["name"], "Ada")

    def test_old_conductor_role_is_recorded_as_main(self):
        # a shell or script from before 2026-12-18 still sets CONDUCTOR_ROLE=conductor
        s = self.start_session("s-old", role="main")
        self.assertEqual((s["role"], s["rank"], s["name"]), ("main", 0, "Bob"))

    def test_worker_session_links_itself_to_its_worker_record(self):
        self.make_worker("w5", status="starting")
        self.start_session("s-w5", role="worker", rank=2, worker="w5")
        w = self.read("workers", "w5")
        self.assertEqual((w["session_id"], w["status"], w["pid"]), ("s-w5", "working", os.getpid()))

    def test_tool_use_sets_activity_and_stop_sets_idle(self):
        self.start_session("s1")
        self.hook("PreToolUse", "s1", tool_name="Read", tool_input={"file_path": "/x/report.md"})
        s = self.read("sessions", "s1")
        self.assertEqual((s["status"], s["activity"]), ("working", "Reading report.md"))
        self.hook("Stop", "s1")
        s = self.read("sessions", "s1")
        self.assertEqual(s["status"], "idle")
        self.assertTrue(s["activity"].startswith("Idle — "))

    def test_permission_notification_means_waiting(self):
        self.start_session("s1")
        self.hook("Notification", "s1", message="Claude needs your permission to use Bash")
        self.assertEqual(self.read("sessions", "s1")["status"], "waiting")
        self.hook("Notification", "s1", message="Claude is waiting for your input")
        self.assertEqual(self.read("sessions", "s1")["status"], "idle")

    def test_waiting_clears_once_the_approved_tool_runs(self):
        # 2026-12-18: "Needs you" stayed on a row after the user answered the permission prompt, until the next tool
        # call or the end of the turn. The tool finishing (or failing, or being denied) means he has answered.
        for ev in ("PostToolUse", "PostToolUseFailure"):
            self.start_session("s-" + ev)
            self.hook("PreToolUse", "s-" + ev, tool_name="Bash", tool_input={"command": "make test"})
            self.hook("Notification", "s-" + ev, message="Claude needs your permission to use Bash")
            self.assertEqual(self.read("sessions", "s-" + ev)["status"], "waiting")
            self.hook(ev, "s-" + ev, tool_name="Bash", tool_input={"command": "make test"})
            s = self.read("sessions", "s-" + ev)
            self.assertEqual(s["status"], "working", ev)
            self.assertFalse(s["activity"].startswith("Needs you"), ev)

    def test_tool_finishing_leaves_a_working_session_alone(self):
        self.start_session("s1")
        self.hook("PreToolUse", "s1", tool_name="Read", tool_input={"file_path": "/x/report.md"})
        before = self.read("sessions", "s1")
        self.hook("PostToolUse", "s1", tool_name="Read", tool_input={"file_path": "/x/report.md"})
        after = self.read("sessions", "s1")
        self.assertEqual((after["status"], after["activity"]), ("working", "Reading report.md"))
        self.assertEqual(after.get("last_seen"), before.get("last_seen"))   # no write at all: this fires on every tool


class LockLadder(ConductorTest):
    def edit(self, sid, path):
        out, _ = self.hook("PreToolUse", sid, tool_name="Edit", tool_input={"file_path": path})
        return out

    def test_lower_rank_is_kept_out_of_a_file_a_higher_rank_holds(self):
        f = os.path.join(self.tmp, "memo.md")
        self.start_session("s-main", role="main")
        self.start_session("s-w", role="worker", rank=2)
        self.assertIsNone(self.edit("s-main", f))           # takes the lock
        out = self.edit("s-w", f)
        d = out["hookSpecificOutput"]
        self.assertEqual(d["permissionDecision"], "deny")
        self.assertIn("memo.md", d["permissionDecisionReason"])
        self.assertIn("outranks you", d["permissionDecisionReason"])

    def test_higher_rank_may_edit_a_file_a_lower_rank_holds(self):
        f = os.path.join(self.tmp, "memo.md")
        self.start_session("s-main", role="main")
        self.start_session("s-w", role="worker", rank=2)
        self.assertIsNone(self.edit("s-w", f))
        self.assertIsNone(self.edit("s-main", f))

    def test_lock_of_a_dead_session_is_ignored(self):
        f = os.path.join(self.tmp, "memo.md")
        self.start_session("s-main", role="main", pid=dead_pid())
        self.start_session("s-w", role="worker", rank=2)
        self.assertIsNone(self.edit("s-main", f))
        self.assertIsNone(self.edit("s-w", f))

    def test_session_end_releases_its_locks(self):
        f = os.path.join(self.tmp, "memo.md")
        self.start_session("s-main", role="main")
        self.start_session("s-w", role="worker", rank=2)
        self.edit("s-main", f)
        self.assertEqual(len(os.listdir(self.path("locks"))), 1)
        self.hook("SessionEnd", "s-main")
        self.assertEqual(os.listdir(self.path("locks")), [])
        self.assertEqual(self.read("sessions", "s-main")["status"], "ended")
        self.assertIsNone(self.edit("s-w", f))

    def test_read_tools_never_take_locks(self):
        self.start_session("s1")
        self.hook("PreToolUse", "s1", tool_name="Read", tool_input={"file_path": os.path.join(self.tmp, "a.md")})
        self.assertFalse(os.path.isdir(self.path("locks")) and os.listdir(self.path("locks")))


class Notices(ConductorTest):
    def test_controller_prompt_is_recorded_as_a_task(self):
        self.start_session("s-main", role="main")
        self.hook("UserPromptSubmit", "s-main", prompt="Format my LBO model")
        tasks = self.read_dir("tasks")
        self.assertEqual(len(tasks), 1)
        self.assertEqual((tasks[0]["prompt"], tasks[0]["owner"], tasks[0]["kind"]), ("Format my LBO model", "s-main", "prompt"))
        self.assertEqual(self.read("current", "s-main")["task"], tasks[0]["id"])

    def test_worker_question_reaches_its_parent_once(self):
        self.start_session("s-main", role="main")
        self.make_worker("w3", parent="s-main", status="needs_you", question="Which tab?", ask_notified=False)
        out, _ = self.hook("PreToolUse", "s-main", tool_name="Read", tool_input={"file_path": "/x"})
        ctx = out["hookSpecificOutput"]["additionalContext"]
        self.assertIn("[Worker question] w3", ctx)
        self.assertIn("Which tab?", ctx)
        out2, _ = self.hook("PreToolUse", "s-main", tool_name="Read", tool_input={"file_path": "/x"})
        self.assertIsNone(out2)

    def test_notes_are_delivered_by_name_then_filed_away(self):
        self.start_session("s-main", role="main")   # named Bob
        self.write("notes", "bob", [{"text": "w2 finished", "t": time.time(), "from": "w2 (Proofreader)"}])
        out, _ = self.hook("UserPromptSubmit", "s-main", prompt="hi")
        self.assertIn("[Note for Bob from w2 (Proofreader)", out["hookSpecificOutput"]["additionalContext"])
        self.assertFalse(os.path.exists(self.path("notes", "bob.json")))
        self.assertEqual(len(os.listdir(self.path("notes", "delivered"))), 1)

    def test_dashboard_task_reaches_the_main_agent_once(self):
        self.start_session("s-main", role="main")
        self.write("inbox", "t1", {"id": "t1", "files": [], "note": "Summarize the 10-K", "created": time.time(),
                                   "status": "assigned", "to": "s-main", "delivered": False})
        out, _ = self.hook("UserPromptSubmit", "s-main", prompt="hi")
        ctx = out["hookSpecificOutput"]["additionalContext"]
        self.assertIn("[Dashboard task t1]", ctx)
        self.assertIn("Summarize the 10-K", ctx)
        self.assertNotIn("Orchestrator", ctx)
        self.assertTrue(self.read("inbox", "t1")["delivered"])
        out2, _ = self.hook("PreToolUse", "s-main", tool_name="Read", tool_input={"file_path": "/x"})
        self.assertIsNone(out2)

    def test_stop_is_blocked_while_a_notice_is_waiting(self):
        self.start_session("s-main", role="main")
        self.make_worker("w3", parent="s-main", status="needs_you", question="Which tab?", ask_notified=False)
        out, _ = self.hook("Stop", "s-main")
        self.assertEqual(out["decision"], "block")
        self.assertIn("w3", out["reason"])

    def test_solo_sessions_get_no_notices(self):
        self.start_session("s-solo")
        self.make_worker("w3", parent="s-solo", status="needs_you", question="?", ask_notified=False)
        out, _ = self.hook("PreToolUse", "s-solo", tool_name="Read", tool_input={"file_path": "/x"})
        self.assertIsNone(out)


class FinalReportHook(ConductorTest):
    """2026-12-18: the hook no longer blocks Bob for a final report (each nudge cost a main-agent turn, and 46 of 624
    outcomes were him saying "no final report yet" in tutoring). His reply is the outcome, and after a work turn a cheap
    summarizer is started in the background (tests/test_final_report.py covers what it writes)."""
    REPLY = "Edited the guide: fixed the three broken links and the stale date. Nothing else is open."

    def setUp(self):
        super().setUp()
        self.env["FAKE_CLAUDE_OUTPUT"] = json.dumps({"result": "Final report. Done: guide links and date fixed. Open: none. Needs the user: none."})
        self.start_session("s-main", role="main")

    def turn(self, *tools, reply=REPLY, **stop):
        self.hook("UserPromptSubmit", "s-main", prompt="check my Ch 4 answers")
        for t in tools:
            self.hook("PreToolUse", "s-main", tool_name=t, tool_input={"file_path": "/tmp/x", "command": "ls"})
        out, _ = self.hook("Stop", "s-main", last_assistant_message=reply, **stop)
        return out

    def outcome(self):
        tasks = self.read_dir("tasks")
        return self.read("outcomes", tasks[-1]["id"]) if tasks else None

    def jobs(self):
        return self.read_dir("final_reports")

    def wait_done(self):
        return self.wait_for(lambda: all(j.get("status") != "running" for j in self.jobs()) and self.jobs())

    def test_a_work_turn_is_not_blocked_and_starts_one_summary(self):
        self.assertIsNone(self.turn("Edit"))
        self.assertEqual(len(self.jobs()), 1)
        self.assertTrue(self.wait_done())
        self.hook("Stop", "s-main", stop_hook_active=True, last_assistant_message=self.REPLY + " Again.")   # same turn
        self.assertEqual(len(self.jobs()), 1)
        self.assertEqual(len(self.calls()), 1)

    def test_a_turn_that_only_read_files_gets_no_summary(self):
        self.assertIsNone(self.turn("Read", "Grep", "Glob", "Skill"))
        self.assertEqual(self.jobs(), [])
        self.assertIn("broken links", self.outcome()["text"])

    def test_a_turn_ending_on_a_question_to_the_user_gets_no_summary(self):
        self.assertIsNone(self.turn("Edit", reply="Part 1 is right, and part 2 needs the overhead rate. What do you get for part 2?"))
        self.assertEqual(self.jobs(), [])
        self.assertIn("What do you get", self.outcome()["text"])

    def test_a_short_reply_gets_no_summary(self):
        self.assertIsNone(self.turn("Bash", reply="Done."))
        self.assertEqual(self.jobs(), [])

    def test_bobs_own_final_report_is_kept(self):
        self.hook("UserPromptSubmit", "s-main", prompt="fix the guide")
        self.hook("PreToolUse", "s-main", tool_name="Edit", tool_input={"file_path": "/tmp/x"})
        self.cli("say", "Final report. Done: guide fixed. Open: none. Needs the user: none.", env=self.as_session("s-main"))
        self.assertIsNone(self.hook("Stop", "s-main", last_assistant_message=self.REPLY)[0])
        self.assertEqual(self.jobs(), [])
        self.assertIn("guide fixed", self.read("say", "s-main")["say"])
        self.assertIn("broken links", self.outcome()["text"])

    def test_a_notice_still_blocks_and_the_summary_comes_on_the_next_stop(self):
        self.hook("UserPromptSubmit", "s-main", prompt="fix the guide")
        self.hook("PreToolUse", "s-main", tool_name="Edit", tool_input={"file_path": "/tmp/x"})
        self.make_worker("w3", parent="s-main", status="needs_you", question="Which tab?", ask_notified=False)
        out, _ = self.hook("Stop", "s-main", last_assistant_message=self.REPLY)
        self.assertEqual(out["decision"], "block")
        self.assertEqual(self.jobs(), [])
        self.assertIsNone(self.hook("Stop", "s-main", stop_hook_active=True, last_assistant_message=self.REPLY)[0])
        self.assertEqual(len(self.jobs()), 1)
        self.wait_done()

    def test_workers_and_steve_get_no_summary(self):
        self.start_session("s-dev", role="dev")
        self.hook("UserPromptSubmit", "s-dev", prompt="fix the hook")
        self.hook("PreToolUse", "s-dev", tool_name="Edit", tool_input={"file_path": "/tmp/y"})
        self.assertIsNone(self.hook("Stop", "s-dev", last_assistant_message=self.REPLY)[0])
        self.assertEqual(self.jobs(), [])

    def test_conductors_own_model_calls_are_not_sessions(self):
        self.hook("SessionStart", "s-quiet", env={"CONDUCTOR_QUIET": "1"})
        self.hook("UserPromptSubmit", "s-quiet", env={"CONDUCTOR_QUIET": "1"}, prompt="summarize")
        self.assertIsNone(self.read("sessions", "s-quiet"))
