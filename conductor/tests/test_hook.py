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


class FinalReportNudge(ConductorTest):
    """The hook asks the main agent once per turn for a final report. 2026-12-18: 46 of 624 outcomes were Bob spending an
    Opus turn to say "no final report yet" during tutoring, and History saved that line instead of his real answer."""
    def setUp(self):
        super().setUp()
        self.start_session("s-main", role="main")

    def turn(self, *tools, reply="Here's the answer."):
        self.hook("UserPromptSubmit", "s-main", prompt="check my Ch 4 answers")
        for t in tools:
            self.hook("PreToolUse", "s-main", tool_name=t, tool_input={"file_path": "/tmp/x", "command": "ls"})
        out, _ = self.hook("Stop", "s-main", last_assistant_message=reply)
        return out

    def outcome(self):
        tasks = self.read_dir("tasks")
        return self.read("outcomes", tasks[-1]["id"]) if tasks else None

    def test_a_turn_that_did_work_is_asked_for_a_final_report_once(self):
        out = self.turn("Edit")
        self.assertEqual(out["decision"], "block")
        self.assertIn("Final report", out["reason"])
        out2, _ = self.hook("Stop", "s-main", stop_hook_active=True, last_assistant_message="still going")
        self.assertIsNone(out2)

    def test_a_turn_that_only_read_files_is_not_nudged(self):
        self.assertIsNone(self.turn("Read", "Grep", "Glob", "Skill"))

    def test_a_turn_ending_on_a_question_to_the_user_is_not_nudged(self):
        self.assertIsNone(self.turn("Edit", reply="Part 1 is right. What do you get for part 2?"))

    def test_the_real_answer_is_the_outcome_not_the_reply_to_the_nudge(self):
        self.turn("Bash", reply="Here's how to do parts 2 and 3: allocate on machine hours.")
        self.hook("Stop", "s-main", stop_hook_active=True,
                  last_assistant_message="I'm waiting for the user's answers, so I'm not sending a final report.")
        self.assertIn("allocate on machine hours", self.outcome()["text"])

    def test_a_final_report_after_the_nudge_still_becomes_the_outcome(self):
        self.turn("Edit", reply="Edited the guide.")
        self.hook("Stop", "s-main", stop_hook_active=True,
                  last_assistant_message="Final report. Done: guide edited. Open: none. Needs the user: none.")
        self.assertIn("Final report", self.outcome()["text"])
